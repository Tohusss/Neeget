import unittest,tempfile,base64
from pathlib import Path
from datetime import date
import server,onboarding as o,marketplace as m
class Marketplace(unittest.TestCase):
 def test_workflow(self):
  with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
   server.DB=Path(tmp)/'db';server.init()
   with server.connect() as c:
    f={k:'Example' for k in o.REQUIRED};f.update(birth='1990-01-01',phone='01700000000',category='Electrician',experience='5',rate='500',rate_type='Hourly',nid='1234567890',payment='bKash')
    a=o.submit(c,{'fields':f,'consent':True,'documents':{k:base64.b64encode(b'\x89PNG\r\n\x1a\nmock').decode() for k in ('photo','nid_front','nid_back','selfie')}})
    o.review(c,dict(id=a['id'],action='Save checklist',reason='checked',checks=o.CHECKS),'admin');o.review(c,dict(id=a['id'],action='Approved',reason='checked'),'admin')
    customer=dict(role='customer',email='demo@example.com',name='Demo Customer',password='DemoPassword123');worker=dict(role='provider',id=a['id'],key=a['key'])
    m.process(c,dict(customer,action='register'));d=m.process(c,dict(customer,action='book',worker=a['id'],date=date.today().isoformat(),units=2,service='Repair'));bid=d['jobs'][0]['id']
    with self.assertRaises(ValueError):m.process(c,dict(customer,action='complete',booking=bid))
    for action in ('accept','start','complete'):m.process(c,dict(worker,action=action,booking=bid))
    m.process(c,dict(customer,action='rate',booking=bid,rating=5));m.process(c,dict(customer,action='message',booking=bid,message='Thank you'))
    self.assertEqual(m.process(c,dict(worker,action='list'))['jobs'][0]['messages'][0]['text'],'Thank you');self.assertEqual(server.get(c,'bookings',bid)['rating'],5);self.assertEqual(server.get(c,'payments',bid)['status'],'Unpaid')
    self.assertEqual(next(w for w in server.snapshot(c)['performance'] if w['id']==a['id'])['jobs'][0]['status'],'Completed')
