import tempfile
import unittest
from pathlib import Path
from flow import task, verified_alternatives, preview
from storage import ScheduleStore, ConflictError, clean

class StorageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'schedule.sqlite3'
        self.store = ScheduleStore(self.path)
        self.day = '2026-12-17'
        self.items = [task('회의', '10:00', 60, 1, True), task('운동', '11:00', 30), task('점심', '16:00', 60)]

    def test_reopen(self):
        self.assertEqual(self.store.load(self.day), (0, []))
        self.store.save(self.day, 0, self.items)
        self.assertEqual(ScheduleStore(self.path).load(self.day), (1,self.items))

    def test_stale_save(self):
        self.store.save(self.day, 0, self.items)
        with self.assertRaises(ConflictError):
            self.store.save(self.day, 0, [])
        self.assertEqual(self.store.load(self.day), (1,self.items))

    def test_invalid_import_is_atomic(self):
        self.store.save(self.day, 0, self.items)
        with self.assertRaises(ValueError):
            self.store.save(self.day, 1, [dict(self.items[0],start='99:00')])
        self.assertEqual(self.store.load(self.day), (1,self.items))

    def test_strip_extra_fields(self):
        self.assertEqual(clean([dict(self.items[0],secret='not saved')]),self.items[:1])

    def test_date_isolation(self):
        self.store.save(self.day,0,self.items)
        self.assertEqual(self.store.load('2026-12-18'),(0,[]))

    def test_verified_alternatives(self):
        ch = {'action':'move','id':self.items[2]['id'],'preferred_start':'10:30'}
        options = verified_alternatives(self.items,[ch],'09:00','22:00')
        self.assertTrue(options)
        self.assertNotIn('11:00',options)
        for option in options:
            preview(self.items,[dict(ch, preferred_start=option)])
        self.assertEqual(verified_alternatives(self.items,[dict(ch,id=self.items[0]['id'])],'09:00','22:00'),[])

if __name__ == '__main__': unittest.main()
