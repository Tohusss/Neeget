import unittest,tempfile,base64
from pathlib import Path
import server,onboarding as o
class Onboarding(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(ignore_cleanup_errors=True); server.DB=Path(self.tmp.name)/'db'; server.init()
  self.body={'fields':{k:'Example' for k in o.REQUIRED},'consent':True,'documents':{k:base64.b64encode(b'\x89PNG\r\n\x1a\nmock').decode() for k in ('photo','nid_front','nid_back','selfie')}}
  self.body['fields'].update(birth='1990-01-01',phone='01700000000',category='Electrician',experience='5',rate='500',rate_type='Hourly',nid='1234567890',payment='bKash')
 def tearDown(self): self.tmp.cleanup()
 def test_lifecycle(self):
  with server.connect() as c:
   d=o.submit(c,self.body); id=d['id']; key=d['key']; self.assertEqual(len(o.documents(c,id)),4)
   with self.assertRaises(ValueError): o.authenticate(c,id,'wrong')
   with self.assertRaises(ValueError): server.action(c,'providers',id,'Approved','bypass','admin')
   with self.assertRaises(ValueError): o.review(c,dict(id=id,action='Approved',reason='check'),'admin')
   o.review(c,dict(id=id,action='Correction requested',reason='Update skills'),'admin')
   self.body.update(id=id,key=key,documents={}); o.submit(c,self.body)
   o.review(c,dict(id=id,action='Save checklist',reason='checked',checks=o.CHECKS),'admin')
   o.review(c,dict(id=id,action='Add note',reason='private'),'admin')
   o.review(c,dict(id=id,action='Approved',reason='verified'),'admin')
   self.assertEqual(server.get(c,'providers',id)['status'],'Approved'); self.assertNotIn('notes',o.view(c,o.authenticate(c,id,key)))
   o.review(c,dict(id=id,action='Suspended',reason='review'),'admin'); o.review(c,dict(id=id,action='Approved',reason='cleared'),'admin')
  server.init()
  with server.connect() as c: self.assertEqual(o.load(c,id)['status'],'Approved'); self.assertEqual(len(o.documents(c,id)),4)
 def test_missing_document(self):
  self.body['documents'].pop('selfie')
  with server.connect() as c:
   with self.assertRaises(ValueError): o.submit(c,self.body)
 def test_driver_requires_licence(self):
  self.body['fields'].update(category='Driver',licence_expiry='2099-01-01')
  with server.connect() as c:
   with self.assertRaises(ValueError): o.submit(c,self.body)
 def test_invalid_file(self):
  self.body['documents']['photo']=base64.b64encode(b'<html>').decode()
  with server.connect() as c:
   with self.assertRaises(ValueError): o.submit(c,self.body)
