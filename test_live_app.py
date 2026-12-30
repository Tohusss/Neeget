import unittest,tempfile,base64,threading,http.client,json
from pathlib import Path
from datetime import date
import server,onboarding as o,marketplace as m
class LiveApp(unittest.TestCase):
 def test_session_chat_stream(self):
  with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
   old=server.DB;server.DB=Path(tmp)/'db';server.init()
   try:
    with server.connect() as c:
     f={k:'Example' for k in o.REQUIRED};f.update(birth='1990-01-01',phone='01700000000',category='Electrician',experience='5',rate='500',rate_type='Hourly',nid='1234567890',payment='bKash')
     a=o.submit(c,{'fields':f,'consent':True,'documents':{k:base64.b64encode(b'\x89PNG\r\n\x1a\nmock').decode() for k in ('photo','nid_front','nid_back','selfie')}})
     o.review(c,dict(id=a['id'],action='Save checklist',reason='checked',checks=o.CHECKS),'admin');o.review(c,dict(id=a['id'],action='Approved',reason='checked'),'admin')
    httpd=server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler);threading.Thread(target=httpd.serve_forever,daemon=True).start();port=httpd.server_port
    def post(path,b,cookie=''):
     h=http.client.HTTPConnection('127.0.0.1',port,timeout=5);h.request('POST','/api/app/'+path,json.dumps(b),{'Content-Type':'application/json','Cookie':cookie});r=h.getresponse();out=(r.status,json.loads(r.read()),(r.getheader('Set-Cookie') or '').split(';')[0]);h.close();return out
    try:
     customer=dict(role='customer',email='demo@example.com',name='Demo',password='DemoPassword123');other=dict(customer,email='other@example.com');worker=dict(role='provider',id=a['id'],key=a['key'])
     for x in (customer,other):self.assertEqual(post('register',x)[0],200)
     _,_,cc=post('login',customer);_,_,wc=post('login',worker);_,_,oc=post('login',other)
     status,d,_=post('action',dict(action='book',worker=a['id'],date=date.today().isoformat(),units=1,service='Repair'),cc);self.assertEqual(status,200);bid=d['jobs'][0]['id']
     self.assertEqual(post('action',dict(action='message',booking=bid,message='unauthorized'),oc)[0],400)
     h=http.client.HTTPConnection('127.0.0.1',port,timeout=5);h.request('GET','/api/chat/events?booking='+bid,headers={'Cookie':wc});r=h.getresponse();self.assertEqual(r.status,200);self.assertEqual(r.readline(),b'data: []\n');r.readline()
     self.assertEqual(post('action',dict(action='message',booking=bid,message='Hello worker'),cc)[0],200)
     while True:
      line=r.readline()
      if line.startswith(b'data: '):break
     self.assertEqual(json.loads(line[6:])[0]['text'],'Hello worker');h.close()
     self.assertEqual(post('action',{'action':'logout'},cc)[0],200);self.assertEqual(post('action',{'action':'list'},cc)[0],400)
    finally:httpd.shutdown();httpd.server_close()
   finally:server.DB=old
