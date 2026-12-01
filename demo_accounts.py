"""Create a fictional approved provider for local testing. No real ID documents."""
import secrets, hashlib, os
import server, marketplace as m, onboarding as o

def main():
    if not os.environ.get("NEEGET_DB"):
        raise SystemExit("Set NEEGET_DB to a separate demo database path first.")
    server.init()
    pid='P-DEMO-'+secrets.token_hex(5).upper()
    key=secrets.token_urlsafe(24)
    with server.connect() as c:
        fields={k:'' for k in o.FIELDS}
        fields.update(name='Demo Electrician',category='Electrician',rate='500',rate_type='Hourly',skills='Demo repairs',experience='5')
        a={'id':pid,'fields':fields,'status':'Approved','demo':True,'checks':[], 'history':[{'time':o.now(),'action':'Demo created','reason':'Fictional test account; no identity verification'}],'notes':[],'interview':'','created':o.now(),'updated':o.now()}
        import json
        c.execute('INSERT INTO applications VALUES (?,?,?)',(pid,hashlib.sha256(key.encode()).hexdigest(),json.dumps(a)))
        m.put(c,'providers',{'id':pid,'name':fields['name'],'detail':'Fictional test provider','docs':'Demo only','status':'Approved'})
    print('Fictional provider created. Use only for demo testing.')
    print('Application ID:',pid)
    print('Private access key:',key)
    print('Create your customer account at /Signup.html and book Demo Electrician.')
if __name__=='__main__':main()
