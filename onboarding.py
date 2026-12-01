import json, secrets, hashlib, hmac, base64, binascii, re
from datetime import date, datetime, timezone
CATEGORIES={'Driver':'Vehicle types and driving experience','Babysitter':'Childcare experience and references','Electrician':'Technical skills and safety training','Cook':'Cooking expertise and hygiene training','Plumber':'Technical specialties','Cleaner':'Equipment handling and cleaning experience','Caregiver':'Caregiving experience and training'}
FIELDS='name birth gender phone email present permanent emergency category specialty skills experience education previous training rate rate_type portfolio nid reference licence_expiry area days hours employment emergency_service payment holder account'.split()
REQUIRED='name birth phone present permanent emergency category specialty skills experience rate rate_type nid area days hours employment payment holder account'.split()
DOCS={'photo','nid_front','nid_back','selfie','certificate','licence','police','portfolio'}
CHECKS=['Identity','Documents','Experience','References','Availability','Payment details']
def now(): return datetime.now(timezone.utc).isoformat()
def init(c):
    c.execute('CREATE TABLE IF NOT EXISTS applications (id TEXT PRIMARY KEY, secret TEXT NOT NULL, payload TEXT NOT NULL)')
    c.execute('CREATE TABLE IF NOT EXISTS application_docs (id TEXT, kind TEXT, mime TEXT, data BLOB, PRIMARY KEY(id,kind))')
def load(c,id):
    row=c.execute('SELECT payload FROM applications WHERE id=?',(id,)).fetchone()
    if not row: raise ValueError('Application not found')
    return json.loads(row[0])
def save(c,a): c.execute('UPDATE applications SET payload=? WHERE id=?',(json.dumps(a),a['id']))
def authenticate(c,id,key):
    row=c.execute('SELECT secret FROM applications WHERE id=?',(id,)).fetchone()
    if not row or not isinstance(key,str) or not hmac.compare_digest(row[0],hashlib.sha256(key.encode()).hexdigest()): raise ValueError('Invalid application ID or access key')
    return load(c,id)
def documents(c,id): return [r[0] for r in c.execute('SELECT kind FROM application_docs WHERE id=? ORDER BY kind',(id,))]
def validate(body):
    f=body.get('fields',{}); files=body.get('documents',{})
    if not isinstance(f,dict) or not isinstance(files,dict): raise ValueError('Invalid form')
    f={k:str(f.get(k,'')).strip() for k in FIELDS}
    if any(len(v)>2000 for v in f.values()) or any(not f[k] for k in REQUIRED): raise ValueError('Complete all required fields (maximum 2000 characters each)')
    if f['category'] not in CATEGORIES: raise ValueError('Invalid category')
    try:
        dob=date.fromisoformat(f['birth']); today=date.today(); age=today.year-dob.year-((today.month,today.day)<(dob.month,dob.day))
        if not 18<=age<=100 or not 0<=int(f['experience'])<=80 or not 0<float(f['rate'])<=1000000: raise ValueError()
        if f['category']=='Driver' and date.fromisoformat(f['licence_expiry'])<today: raise ValueError()
    except (ValueError,OverflowError): raise ValueError('Check age (18+), experience, rate and driving licence expiry')
    if not re.fullmatch(r'[0-9+ ()-]{7,22}',f['phone']) or not re.fullmatch(r'\d{10}|\d{13}|\d{17}',f['nid']): raise ValueError('Invalid phone or NID number')
    if f['email'] and not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',f['email']): raise ValueError('Invalid email')
    if f['payment'] not in ['Bank','bKash','Nagad'] or f['rate_type'] not in ['Hourly','Daily']: raise ValueError('Invalid payment or rate type')
    if body.get('consent') is not True: raise ValueError('Consent is required')
    parsed={}
    for k,v in files.items():
        if k not in DOCS or not isinstance(v,str): raise ValueError('Invalid document')
        try: raw=base64.b64decode(v,validate=True)
        except (ValueError,binascii.Error): raise ValueError('Invalid file encoding')
        if not 0<len(raw)<=2*1024*1024: raise ValueError('Each file must be under 2 MB')
        mime='image/png' if raw.startswith(b'\x89PNG\r\n\x1a\n') else 'image/jpeg' if raw.startswith(b'\xff\xd8\xff') else 'application/pdf' if raw.startswith(b'%PDF-') else None
        if not mime or (k in {'photo','selfie'} and mime=='application/pdf'): raise ValueError('Use JPG, PNG or PDF (photos must be images)')
        parsed[k]=(mime,raw)
    return f,parsed
def submit(c,body):
    f,files=validate(body); id=body.get('id'); key=body.get('key'); existing=set()
    if id:
        a=authenticate(c,id,key)
        if a['status']!='Correction requested': raise ValueError('Only returned applications can be edited')
        existing=set(documents(c,id))
    else:
        id='P-'+secrets.token_hex(8).upper(); key=secrets.token_urlsafe(32); a={'id':id,'history':[],'notes':[],'interview':'','created':now()}
    needed={'photo','nid_front','nid_back','selfie'} | ({'licence'} if f['category']=='Driver' else set())
    if not needed <= existing|set(files): raise ValueError('Missing required identity documents or driving licence')
    a.update(fields=f,status='Pending',checks=[],updated=now()); a['history'].append({'time':now(),'action':'Submitted','reason':'Application submitted'})
    if not body.get('id'): c.execute('INSERT INTO applications VALUES (?,?,?)',(id,hashlib.sha256(key.encode()).hexdigest(),json.dumps(a)))
    else: save(c,a)
    for kind,(mime,raw) in files.items(): c.execute('INSERT OR REPLACE INTO application_docs VALUES (?,?,?,?)',(id,kind,mime,raw))
    p={'id':id,'name':f['name'],'detail':f"{f['category']} · Tk {f['rate']}/{f['rate_type'].lower()}",'docs':', '.join(documents(c,id)),'status':'Pending'}
    c.execute('INSERT OR REPLACE INTO records VALUES (?,?,?)',('providers',id,json.dumps(p)))
    return {'id':id,'key':key,'status':'Pending'}
def view(c,a,admin=False):
    out={k:v for k,v in a.items() if admin or k!='notes'}; out['documents']=documents(c,a['id']); return out
def review(c,body,actor):
    a=load(c,body.get('id')); action=body.get('action'); reason=str(body.get('reason','')).strip()
    if not 1<=len(reason)<=500: raise ValueError('Reason required (1–500 characters)')
    status=a['status']; checks=body.get('checks',[])
    if action=='Save checklist':
        if status!='Pending' or not isinstance(checks,list) or any(x not in CHECKS for x in checks): raise ValueError('Invalid checklist')
        a['checks']=list(dict.fromkeys(checks))
    elif action=='Add note': a['notes'].append({'time':now(),'text':reason})
    elif action=='Schedule interview':
        if status!='Pending': raise ValueError('Application must be pending')
        t=datetime.fromisoformat(body.get('interview','')); a['interview']=t.isoformat()
    else:
        transitions={'Pending':['Approved','Rejected','Correction requested'],'Approved':['Suspended'],'Suspended':['Approved']}
        if action not in transitions.get(status,[]): raise ValueError('Invalid status transition')
        if action=='Approved' and status=='Pending' and set(a['checks'])!=set(CHECKS): raise ValueError('Complete all verification checks first')
        a['status']=action
        row=c.execute("SELECT payload FROM records WHERE category='providers' AND id=?",(a['id'],)).fetchone(); p=json.loads(row[0]); p['status']=action; c.execute("UPDATE records SET payload=? WHERE category='providers' AND id=?",(json.dumps(p),a['id']))
    a['updated']=now(); a['history'].append({'time':now(),'action':action,'reason': 'Internal note recorded' if action=='Add note' else reason}); save(c,a)
    c.execute('INSERT INTO audit(time,actor,id,action,reason) VALUES (?,?,?,?,?)',(now(),actor,a['id'],action,'Internal note recorded' if action=='Add note' else reason))
    return view(c,a,True)
