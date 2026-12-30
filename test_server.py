import tempfile, unittest
from pathlib import Path
import server
class AdminTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(ignore_cleanup_errors=True); server.DB=Path(self.tmp.name)/'test.db'; server.init()
    def tearDown(self): self.tmp.cleanup()
    def test_user(self):
        with server.connect() as c: server.action(c,'users','U-01','Blocked','test','admin')
        with server.connect() as c: self.assertEqual(server.get(c,'users','U-01')['status'],'Blocked'); self.assertEqual(len(server.snapshot(c)['audit']),1)
    def test_provider(self):
        with server.connect() as c: server.action(c,'providers','P-01','Approved','checked','admin')
        with server.connect() as c:
            with self.assertRaises(ValueError): server.action(c,'providers','P-01','Rejected','invalid','admin')
    def test_booking(self):
        with server.connect() as c: server.action(c,'bookings','NG-20476','Confirmed','confirmed','admin')
        with server.connect() as c: self.assertEqual(server.get(c,'bookings','NG-20476')['status'],'Confirmed')
    def test_dispute(self):
        with server.connect() as c: server.action(c,'dispute','NG-20452','Refund customer','reviewed','admin')
        with server.connect() as c:
            self.assertEqual(server.get(c,'payments','NG-20452')['status'],'Refund approved'); self.assertEqual(server.get(c,'bookings','NG-20452')['status'],'Resolved')
            with self.assertRaises(ValueError): server.action(c,'dispute','NG-20452','Pay provider','duplicate','admin')
    def test_performance(self):
        with server.connect() as c:
            with self.assertRaises(ValueError): server.action(c,'performance','NG-20481','Rating 5','review','admin')
            server.action(c,'bookings','NG-20481','In progress','started','admin')
            server.action(c,'bookings','NG-20481','Completed','finished','admin')
            server.action(c,'performance','NG-20481','Rating 5','review','admin')
            server.action(c,'performance','NG-20481','On time','review','admin')
        server.init()
        with server.connect() as c:
            w=next(w for w in server.snapshot(c)['performance'] if w['id']=='W-RAHIM')
            j=next(j for j in w['jobs'] if j['id']=='NG-20481')
            self.assertEqual((j['status'],j['rating'],j['on_time']),('Completed',5,True))
    def test_reason(self):
        with server.connect() as c:
            with self.assertRaises(ValueError): server.action(c,'users','U-01','Blocked','','admin')
if __name__=='__main__': unittest.main()
