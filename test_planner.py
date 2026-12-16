import json
import sqlite3
import tempfile
import unittest
from datetime import date
from pathlib import Path

from flow import (task, validate, preview, week_count, week_days, is_active,
                  summary, set_status, plan_carry)
from storage import ScheduleStore, ConflictError, FIELDS

class PlannerTests(unittest.TestCase):
    def setUp(self):
        self.items = [task('회의','10:00',60,1,True),task('점심','12:00',60),task('보고서','14:00',90,1,due_today=True)]
        self.lunch=self.items[1]['id']

    def test_iso_week(self):
        self.assertEqual(week_count(2026),53)
        self.assertEqual(week_count(2027),52)
        days=week_days(date(2026,12,31))
        self.assertEqual(days[0],date(2026,12,28))
        self.assertEqual(days[-1],date(2027,1,3))

    def test_status_and_count(self):
        completed=set_status(self.items,self.lunch,'complete')
        self.assertEqual(summary(completed)['percent'],33)
        cancelled=set_status(completed,self.lunch,'cancel')
        self.assertEqual(summary(cancelled)['count'],2)
        self.assertEqual(summary(cancelled)['done'],0)
        self.assertEqual(summary(cancelled)['total_minutes'],150)
        restored=set_status(cancelled,self.lunch,'cancel')
        self.assertEqual(summary(restored)['count'],3)

    def test_cancelled_slot_available_and_restore_conflict(self):
        cancelled=set_status(self.items,self.lunch,'cancel')
        new=preview(cancelled,[{'action':'add','title':'운동','duration':30,'preferred_start':'12:00'}])
        self.assertEqual(summary(new)['extra_minutes'],30)
        self.assertEqual(len(new),4)
        self.assertEqual(summary(new)['count'],3)
        with self.assertRaises(ValueError):
            set_status(new,self.lunch,'cancel')
        self.assertFalse(is_active(next(t for t in new if t['id']==self.lunch)))

    def test_cancelled_not_movable(self):
        cancelled=set_status(self.items,self.lunch,'cancel')
        with self.assertRaises(ValueError):
            preview(cancelled,[{'action':'move','id':self.lunch,'preferred_start':'16:00'}])

    def test_carry_same_time(self):
        origin,target,moved=plan_carry(self.items,[],self.lunch,'2026-12-18')
        self.assertEqual(moved['start'],'12:00')
        self.assertNotEqual(moved['id'],self.lunch)
        self.assertEqual(summary(origin)['count'],2)
        self.assertEqual(summary(target)['extra_minutes'],60)
        self.assertEqual(origin[1]['carried_to'],'2026-12-18')

    def test_carry_collision_and_protection(self):
        target=[task('다른 약속','12:00',60)]
        origin,destination,moved=plan_carry(self.items,target,self.lunch,'2026-12-18')
        self.assertEqual(moved['start'],'11:00')
        self.assertTrue(validate(destination))
        for ident in (self.items[0]['id'],self.items[2]['id']):
            with self.assertRaises(ValueError):
                plan_carry(self.items,[],ident,'2026-12-18')

    def test_v2_sqlite_migration(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'flow_data.sqlite3'; store=ScheduleStore(p)
            legacy=[{k:t[k] for k in FIELDS} for t in self.items]
            with sqlite3.connect(p) as con:
                con.execute('INSERT INTO schedules VALUES(?,?,?)',('2026-12-17',4,json.dumps(legacy)))
            revision,items=store.load('2026-12-17')
            self.assertEqual(revision,4)
            self.assertEqual(items[1]['extra_minutes'],0)
            self.assertTrue(is_active(items[1]))
            self.assertFalse(items[0]['due_today'])
            store.save('2026-12-17',4,items)
            self.assertEqual(ScheduleStore(p).load('2026-12-17')[0],5)

    def test_carry_transaction_revision_and_no_space(self):
        with tempfile.TemporaryDirectory() as d:
            store=ScheduleStore(Path(d)/'flow.sqlite3')
            source='2026-12-17'; dest='2026-12-18'
            store.save(source,0,self.items)
            full=[task('업무1','00:00',720),task('업무2','12:00',719)]
            store.save(dest,0,full)
            with self.assertRaises(ValueError):
                store.carry(source,1,self.lunch)
            self.assertEqual(store.load(source),(1,self.items))
            self.assertEqual(store.load(dest),(1,full))
            store.save(dest,1,[])
            store.carry(source,1,self.lunch)
            self.assertEqual(summary(store.load(source)[1])['count'],2)
            self.assertEqual(summary(store.load(dest)[1])['count'],1)
            with self.assertRaises(ConflictError):
                store.carry(source,1,self.lunch)

if __name__=='__main__': unittest.main()
