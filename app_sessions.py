import secrets,time,json
import marketplace as m
import onboarding

def init(c):
    c.execute('CREATE TABLE IF NOT EXISTS app_sessions (token TEXT PRIMARY KEY, credentials TEXT, expires REAL)')
    c.execute('CREATE TABLE IF NOT EXISTS app_profiles (id TEXT PRIMARY KEY, payload TEXT)')

def login(c,b):
    credentials={k:b.get(k,'') for k in ('role','email','password','id','key')}
    d=m.process(c,dict(credentials,action='list')); token=secrets.token_urlsafe(32)
    c.execute('DELETE FROM app_sessions WHERE expires<?',(time.time(),))
    # Store only identity, never passwords or application keys.
    c.execute('INSERT INTO app_sessions VALUES (?,?,?)',(token,json.dumps({'role':credentials['role'],'id':d['account_id']}),time.time()+28800))
    return token,d

def identity(c,token):
    r=c.execute('SELECT credentials FROM app_sessions WHERE token=? AND expires>?',(token,time.time())).fetchone()
    if not r: raise ValueError('Sign in required')
    return json.loads(r[0])

def process(c,token,b):
    i=identity(c,token); action=b.get('action'); id=i['id']; role=i['role']
    if action=='logout':
        c.execute('DELETE FROM app_sessions WHERE token=?',(token,)); return {'ok':True}
    d=m.process(c,{'action':'list'},identity=i)
    if action in ('profile','address','remove_address','preferences','report'):
        row=c.execute('SELECT payload FROM app_profiles WHERE id=?',(id,)).fetchone(); p=json.loads(row[0]) if row else {}
        if action=='profile':
            name=str(b.get('name','')).strip(); phone=str(b.get('phone','')).strip()
            if not 1<=len(name)<=100 or len(phone)>30: raise ValueError('Invalid profile')
            p.update(name=name,phone=phone)
            if role=='customer':
                c.execute('UPDATE customers SET name=? WHERE id=?',(name,id)); r=m.get(c,'users',id);r['name']=name;m.put(c,'users',r)
            else:
                a=onboarding.load(c,id);a['fields']['name']=name;a['fields']['phone']=phone;onboarding.save(c,a);r=m.get(c,'providers',id);r['name']=name;m.put(c,'providers',r)
        elif action=='address':
            v=str(b.get('address','')).strip()
            if not 1<=len(v)<=300: raise ValueError('Enter an address')
            p.setdefault('addresses',[]).append({'id':secrets.token_hex(8),'text':v})
        elif action=='remove_address': p['addresses']=[a for a in p.get('addresses',[]) if a['id']!=b.get('address_id')]
        elif action=='preferences': p['notifications']=bool(b.get('notifications'))
        else:
            text=str(b.get('text','')).strip()
            if not 1<=len(text)<=1000: raise ValueError('Enter report details')
            p.setdefault('reports',[]).append({'id':secrets.token_hex(8),'text':text,'time':onboarding.now()})
        c.execute('INSERT OR REPLACE INTO app_profiles VALUES (?,?)',(id,json.dumps(p)))
    elif action!='list': d=m.process(c,b,identity=i)
    row=c.execute('SELECT payload FROM app_profiles WHERE id=?',(id,)).fetchone(); d['profile']=json.loads(row[0]) if row else {}; return d
