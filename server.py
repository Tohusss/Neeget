import os, json, sqlite3, secrets, hashlib, hmac, time
from pathlib import Path
from contextlib import closing
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from http.cookies import SimpleCookie
from datetime import datetime, timezone
from performance import report
import onboarding, marketplace, app_sessions
ROOT=Path(__file__).resolve().parent
DB=Path(os.environ.get('NEEGET_DB',str(ROOT/'data'/'neeget.sqlite3')))
SEED=json.loads((ROOT/'seed.json').read_text())
PASSWORD=os.environ.get('NEEGET_PASSWORD')
USERNAME=os.environ.get('NEEGET_USER','admin')
SESSIONS={}
def connect():
    c=sqlite3.connect(DB,timeout=15); c.row_factory=sqlite3.Row; return c

def init():
    DB.parent.mkdir(parents=True,exist_ok=True)
    with connect() as c:
        c.execute('CREATE TABLE IF NOT EXISTS records (category TEXT, id TEXT, payload TEXT NOT NULL, PRIMARY KEY(category,id))')
        c.execute('CREATE TABLE IF NOT EXISTS audit (seq INTEGER PRIMARY KEY AUTOINCREMENT, time TEXT, actor TEXT, id TEXT, action TEXT, reason TEXT)')
        onboarding.init(c)
        marketplace.init(c)
        app_sessions.init(c)
        c.execute('CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY, value TEXT)')
        if not c.execute("SELECT 1 FROM metadata WHERE key='initialized'").fetchone():
            for g in ('users','providers','bookings','payments'):
                for r in SEED[g]: put(c,g,r['id'],r)
            put(c,'dispute','NG-20452',SEED['dispute'])
            c.execute("INSERT INTO metadata VALUES ('initialized','1')")
        # Idempotent migration: link original sample bookings to stable worker IDs.
        if not c.execute("SELECT 1 FROM metadata WHERE key='performance_v1'").fetchone():
            for bid,wid,name,day in [('NG-20481','W-RAHIM','Rahim Uddin','2026-11-19'),('NG-20476','W-NUSRAT','Nusrat Jahan','2026-11-21'),('NG-20452','W-RAHIM','Rahim Uddin','2026-11-14')]:
                try: b=get(c,'bookings',bid)
                except ValueError: continue
                b.update(worker_id=wid,worker_name=name,date=day); put(c,'bookings',bid,b)
            c.execute("INSERT INTO metadata VALUES ('performance_v1','1')")
def put(c,g,id,r): c.execute('INSERT OR REPLACE INTO records VALUES (?,?,?)',(g,id,json.dumps(r)))
def get(c,g,id):
    row=c.execute('SELECT payload FROM records WHERE category=? AND id=?',(g,id)).fetchone()
    if not row: raise ValueError('Record not found')
    return json.loads(row[0])
def snapshot(c):
    result={g:[json.loads(r[0]) for r in c.execute('SELECT payload FROM records WHERE category=? ORDER BY id',(g,))] for g in ('users','providers','bookings','payments')}
    result['performance']=report(c); result['dispute']=get(c,'dispute','NG-20452'); result['audit']=[dict(r) for r in c.execute('SELECT time,actor,id,action,reason FROM audit ORDER BY seq DESC')]; return result

def action(c,g,id,a,reason,actor):
    if not isinstance(reason,str) or not 1<=len(reason.strip())<=500: raise ValueError('Reason is required (1–500 characters)')
    if g=='performance':
        r=get(c,'bookings',id)
        if r['status']!='Completed': raise ValueError('Only completed jobs can be reviewed')
        if a.startswith('Rating ' ) and a[7:] in ('1','2','3','4','5'): r['rating']=int(a[7:])
        elif a in ('On time','Late'): r['on_time']=a=='On time'
        else: raise ValueError('Invalid performance action')
        put(c,'bookings',id,r)
    elif g=='providers' and c.execute('SELECT 1 FROM applications WHERE id=?',(id,)).fetchone():
        raise ValueError('Review this application in Provider applications')
    elif g=='dispute' or (g=='payments' and a=='Refunded'):
        if id!='NG-20452': raise ValueError('Unknown dispute')
        d=get(c,'dispute',id)
        if a=='Message both parties' and g=='dispute': d['messages'].append(reason)
        elif (g=='dispute' and a in ('Pay provider','Refund customer')) or (g=='payments' and a=='Refunded'):
            if d['status']!='Open': raise ValueError('Dispute already resolved')
            p=get(c,'payments',id); b=get(c,'bookings',id)
            if p['status']!='Pending' or b['status']!='Disputed': raise ValueError('Invalid payment or booking state')
            d.update(status='Resolved',resolution='Provider payout approved (manual settlement required)' if a=='Pay provider' else 'Customer refund approved (manual settlement required)')
            p['status']='Payout approved' if a=='Pay provider' else 'Refund approved'; b['status']='Resolved'; put(c,'payments',id,p); put(c,'bookings',id,b)
        else: raise ValueError('Invalid action')
        put(c,'dispute',id,d)
    else:
        transitions={'users':{'Active':['Blocked'],'Blocked':['Active']},'providers':{'Pending':['Approved','Rejected']},'bookings':{'Pending':['Confirmed','Cancelled'],'Confirmed':['In progress','Cancelled'],'In progress':['Completed']}}
        if g not in transitions: raise ValueError('Invalid category')
        r=get(c,g,id)
        if a not in transitions[g].get(r['status'],[]): raise ValueError('Invalid status transition')
        r['status']=a
        if g=='bookings' and a=='Completed': r['completed_date']=datetime.now(timezone.utc).date().isoformat()
        put(c,g,id,r)
    c.execute('INSERT INTO audit(time,actor,id,action,reason) VALUES (?,?,?,?,?)',(datetime.now(timezone.utc).isoformat(),actor,id,a,reason.strip()))

class Handler(SimpleHTTPRequestHandler):
    def __init__(self,*args,**kwargs): super().__init__(*args,directory=str(ROOT/'public'),**kwargs)
    def end_headers(self):
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff'); self.send_header('X-Frame-Options','DENY'); self.send_header('Referrer-Policy','same-origin'); super().end_headers()
    def reply(self,status,obj,cookie=None):
        data=json.dumps(obj).encode(); self.send_response(status); self.send_header('Content-Type','application/json'); self.send_header('Cache-Control','no-store'); self.send_header('Content-Length',str(len(data)))
        if cookie: self.send_header('Set-Cookie',cookie)
        self.end_headers(); self.wfile.write(data)
    def session(self):
        try:
            ck=SimpleCookie(self.headers.get('Cookie','')); token=ck['neeget_session'].value; s=SESSIONS.get(token)
            if s and s[1]>time.time(): return token,s
        except (KeyError,ValueError): pass
        return None,None
    def app_token(self):
        try: return SimpleCookie(self.headers.get('Cookie',''))['neeget_app'].value
        except (KeyError,ValueError): return ''
    def do_GET(self):
        if self.path.startswith('/api/chat/events?'):
            from urllib.parse import parse_qs,urlsplit
            bid=parse_qs(urlsplit(self.path).query).get('booking',[''])[0]
            def messages():
                with closing(connect()) as c:
                    i=app_sessions.identity(c,self.app_token()); d=marketplace.process(c,{'action':'list'},identity=i)
                    j=next((j for j in d['jobs'] if j['id']==bid),None)
                    if not j: raise ValueError('Access denied')
                    return j.get('messages',[])
            try: initial=messages()
            except ValueError: return self.reply(403,{'error':'Access denied'})
            self.send_response(200); self.send_header('Content-Type','text/event-stream'); self.send_header('Cache-Control','no-cache, no-transform'); self.send_header('X-Accel-Buffering','no'); self.end_headers()
            try:
                previous=None
                for _ in range(25):
                    current=json.dumps(messages())
                    if current!=previous:
                        self.wfile.write(('data: '+current+'\n\n').encode()); previous=current
                    else: self.wfile.write(b': heartbeat\n\n')
                    self.wfile.flush(); time.sleep(1)
            except (OSError,ValueError): pass
            return

        if self.path=='/api/applications':
            if not self.session()[1]: return self.reply(401,{'error':'Sign in required'})
            with connect() as c: return self.reply(200,{'applications':[onboarding.view(c,json.loads(r[0]),True) for r in c.execute('SELECT payload FROM applications')]})
        if self.path.startswith('/api/document/'):
            if not self.session()[1]: return self.reply(401,{'error':'Sign in required'})
            parts=self.path.split('/')
            if len(parts)!=5: return self.reply(404,{'error':'Not found'})
            with connect() as c: row=c.execute('SELECT mime,data FROM application_docs WHERE id=? AND kind=?',(parts[3],parts[4])).fetchone()
            if not row: return self.reply(404,{'error':'Not found'})
            self.send_response(200); self.send_header('Content-Type',row[0]); self.send_header('Content-Disposition','attachment; filename=verified-document.'+{'image/png':'png','image/jpeg':'jpg','application/pdf':'pdf'}[row[0]]); self.send_header('Cache-Control','no-store'); self.send_header('Content-Length',str(len(row[1]))); self.end_headers(); self.wfile.write(row[1]); return
        if self.path=='/api/state':
            _,s=self.session()
            if not s: return self.reply(401,{'error':'Sign in required'})
            with connect() as c: return self.reply(200,{'state':snapshot(c),'csrf':s[2],'actor':s[0]})
        if self.path.startswith('/api/'): return self.reply(404,{'error':'Not found'})
        return super().do_GET()
    def do_POST(self):
        try:
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<=(24*1024*1024 if self.path=='/api/application/submit' else 16000): raise ValueError('Invalid request size')
            if self.headers.get_content_type()!='application/json': raise ValueError('JSON required')
            body=json.loads(self.rfile.read(n)); assert isinstance(body,dict)
        except Exception: return self.reply(400,{'error':'Invalid request'})
        if self.path in ('/api/app/login','/api/app/register','/api/app/action'):
            try:
                with connect() as c:
                    c.execute('BEGIN IMMEDIATE')
                    if self.path.endswith('/login'):
                        token,result=app_sessions.login(c,body)
                    elif self.path.endswith('/register'): result=marketplace.process(c,dict(body,action='register'))
                    else: result=app_sessions.process(c,self.app_token(),body)
                cookie=None
                if self.path.endswith('/login'): cookie='neeget_app='+token+'; HttpOnly; SameSite=Strict; Path=/; Max-Age=28800'+('; Secure' if os.getenv('NEEGET_SECURE_COOKIE')=='1' else '')
                if body.get('action')=='logout': cookie='neeget_app=; Path=/; Max-Age=0; HttpOnly; SameSite=Strict'
                return self.reply(200,result,cookie)
            except (ValueError,TypeError,OverflowError) as e: return self.reply(400,{'error':str(e) if isinstance(e,ValueError) else 'Check your input and try again.'})
            except sqlite3.Error: return self.reply(503,{'error':'Database unavailable'})
        if self.path=='/api/marketplace':
            try:
                with connect() as c:
                    c.execute('BEGIN IMMEDIATE'); result=marketplace.process(c,body)
                return self.reply(200,result)
            except (ValueError,TypeError,OverflowError): return self.reply(400,{'error':'Invalid credentials or action; check fields and account status.'})
            except sqlite3.Error: return self.reply(503,{'error':'Database unavailable'})
        if self.path in ('/api/application/submit','/api/application/status'):
            try:
                with connect() as c:
                    c.execute('BEGIN IMMEDIATE')
                    result=onboarding.submit(c,body) if self.path.endswith('submit') else onboarding.view(c,onboarding.authenticate(c,body.get('id'),body.get('key')))
                return self.reply(200,result)
            except (ValueError,TypeError,sqlite3.Error) as e: return self.reply(400,{'error':str(e) if not isinstance(e,sqlite3.Error) else 'Database unavailable'})
        if self.path=='/api/login':
            if not (hmac.compare_digest(str(body.get('username','')).encode(),USERNAME.encode()) and hmac.compare_digest(str(body.get('password','')).encode(),PASSWORD.encode())):
                time.sleep(0.5); return self.reply(401,{'error':'Invalid credentials'})
            token=secrets.token_urlsafe(32); SESSIONS[token]=(USERNAME,time.time()+28800,secrets.token_urlsafe(32)); return self.reply(200,{'ok':True},'neeget_session='+token+'; HttpOnly; SameSite=Strict; Path=/; Max-Age=28800'+('; Secure' if os.getenv('NEEGET_SECURE_COOKIE')=='1' else ''))
        token,s=self.session()
        if not s: return self.reply(401,{'error':'Sign in required'})
        if not hmac.compare_digest(self.headers.get('X-CSRF-Token',''),s[2]): return self.reply(403,{'error':'Invalid CSRF token'})
        if self.path=='/api/logout':
            SESSIONS.pop(token,None); return self.reply(200,{'ok':True},'neeget_session=; Path=/; Max-Age=0; HttpOnly; SameSite=Strict')
        if self.path=='/api/application/review':
            try:
                with connect() as c:
                    c.execute('BEGIN IMMEDIATE'); result=onboarding.review(c,body,s[0])
                return self.reply(200,result)
            except (ValueError,TypeError,sqlite3.Error) as e: return self.reply(409,{'error':str(e) if not isinstance(e,sqlite3.Error) else 'Database unavailable'})
        if self.path!='/api/action': return self.reply(404,{'error':'Not found'})
        try:
            with connect() as c:
                c.execute('BEGIN IMMEDIATE'); action(c,body.get('group'),body.get('id'),body.get('action'),body.get('reason'),s[0]); result=snapshot(c)
            return self.reply(200,{'state':result})
        except (ValueError,TypeError) as e: return self.reply(409,{'error':str(e)})
        except sqlite3.Error: return self.reply(503,{'error':'Database unavailable'})
if __name__=='__main__':
    if not PASSWORD or len(PASSWORD)<12: raise SystemExit('Set NEEGET_PASSWORD to a password of at least 12 characters.')
    init(); host=os.getenv('HOST','127.0.0.1'); port=int(os.getenv('PORT','8000')); httpd=ThreadingHTTPServer((host,port),Handler); print(f'Neeget ready: http://{host}:{port}',flush=True); httpd.serve_forever()
