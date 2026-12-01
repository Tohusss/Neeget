import secrets, hashlib, hmac, json
from datetime import date, datetime, timezone
import onboarding

def init(c):
    c.execute('CREATE TABLE IF NOT EXISTS customers (id TEXT PRIMARY KEY, email TEXT UNIQUE, name TEXT, salt TEXT, password TEXT)')

def digest(password,salt): return hashlib.pbkdf2_hmac('sha256',password.encode(),bytes.fromhex(salt),300000).hex()
def rows(c,group): return [json.loads(r[0]) for r in c.execute('SELECT payload FROM records WHERE category=?',(group,))]
def put(c,g,r): c.execute('INSERT OR REPLACE INTO records VALUES (?,?,?)',(g,r['id'],json.dumps(r)))
def get(c,g,id):
    r=c.execute('SELECT payload FROM records WHERE category=? AND id=?',(g,id)).fetchone()
    if not r: raise ValueError('Record not found')
    return json.loads(r[0])
def process(c,b,identity=None):
    action=b.get('action'); role=b.get('role'); email=str(b.get('email','')).strip().lower(); password=str(b.get('password','')); name=str(b.get('name','')).strip()
    if action=='register' and identity is None:
        if '@' not in email or not 1<=len(name)<=100 or not 12<=len(password)<=128 or len(email)>254: raise ValueError('Enter name, email and password (12–128 characters)')
        if c.execute('SELECT 1 FROM customers WHERE email=?',(email,)).fetchone(): raise ValueError('Email already registered')
        id='U-'+secrets.token_hex(8); salt=secrets.token_hex(16); c.execute('INSERT INTO customers VALUES (?,?,?,?,?)',(id,email,name,salt,digest(password,salt))); put(c,'users',{'id':id,'name':name,'detail':'Registered customer','status':'Active'}); return {'message':'Account created. Sign in below.'}
    if identity:
        role=identity['role']; id=identity['id']
        if role=='customer':
            r=c.execute('SELECT * FROM customers WHERE id=?',(id,)).fetchone()
            if not r or get(c,'users',id)['status']!='Active': raise ValueError('Account blocked')
            name=r['name']
        else:
            a=onboarding.load(c,id); name=a['fields']['name']
            if a['status']!='Approved': raise ValueError('Provider must be approved')
    elif role=='customer':
        r=c.execute('SELECT * FROM customers WHERE email=?',(email,)).fetchone()
        if not r or not hmac.compare_digest(r['password'],digest(password,r['salt'])): raise ValueError('Invalid credentials')
        id=r['id']; name=r['name']
        if get(c,'users',id)['status']!='Active': raise ValueError('Account blocked')
    elif role=='provider':
        a=onboarding.authenticate(c,b.get('id'),b.get('key')); id=a['id']; name=a['fields']['name']
        if a['status']!='Approved': raise ValueError('Provider must be approved')
    else: raise ValueError('Invalid role')
    if action=='book' and role=='customer':
        worker=onboarding.load(c,b.get('worker')); f=worker['fields']; day=date.fromisoformat(str(b.get('date','')))
        if worker['status']!='Approved' or day<date.today(): raise ValueError('Choose an approved worker and a future date')
        units=int(b.get('units',0)); service=str(b.get('service','')).strip()
        if not 1<=units<=24 or not 1<=len(service)<=200: raise ValueError('Enter service and units (1–24)')
        bid='NG-'+secrets.token_hex(6).upper(); put(c,'bookings',{'id':bid,'name':service,'detail':name+' / '+f['name']+' · '+day.isoformat(),'customer_id':id,'worker_id':worker['id'],'worker_name':f['name'],'date':day.isoformat(),'amount':round(float(f['rate'])*units,2),'status':'Pending'}); put(c,'payments',{'id':bid,'name':'Manual payment (unsettled)','amount':round(float(f['rate'])*units,2),'status':'Unpaid'})
    elif action in ('accept','decline','start','complete','cancel','rate','message'):
        job=get(c,'bookings',b.get('booking')); owner=job.get('customer_id' if role=='customer' else 'worker_id')
        if owner!=id: raise ValueError('Access denied')
        if action=='message':
            msg=str(b.get('message','')).strip()
            if not 1<=len(msg)<=500: raise ValueError('Message required')
            job.setdefault('messages',[]).append({'sender':name,'sender_id':id,'text':msg,'time':datetime.now(timezone.utc).isoformat()})
        elif action=='rate' and role=='customer' and job['status']=='Completed':
            rating=int(b.get('rating',0))
            if not 1<=rating<=5 or job.get('customer_rating'): raise ValueError('Invalid or duplicate rating')
            job.update(rating=rating,customer_rating=True)
        else:
            transition={('provider','accept','Pending'):'Confirmed',('provider','decline','Pending'):'Cancelled',('provider','start','Confirmed'):'In progress',('provider','complete','In progress'):'Completed',('customer','cancel','Pending'):'Cancelled',('customer','cancel','Confirmed'):'Cancelled'}.get((role,action,job['status']))
            if not transition: raise ValueError('Invalid job action')
            job['status']=transition
            if transition=='Completed': job['completed_date']=date.today().isoformat()
        put(c,'bookings',job)
    elif action!='list': raise ValueError('Invalid action')
    workers=[]
    for r in c.execute('SELECT payload FROM applications'):
        a=json.loads(r[0]); f=a['fields']
        if a['status']=='Approved': workers.append({'id':a['id'],'name':f['name'],'category':f['category'],'rate':f['rate'],'rate_type':f['rate_type'],'demo':bool(a.get('demo'))})
    return {'name':name,'account_id':id,'role':role,'workers':workers,'jobs':[j for j in rows(c,'bookings') if j.get('customer_id' if role=='customer' else 'worker_id')==id]}
