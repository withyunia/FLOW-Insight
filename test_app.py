"""Streamlit interaction tests. The AI response is mocked; no keys or fees."""
import json
import os
import tempfile
import unittest
from datetime import datetime, timedelta, time
from zoneinfo import ZoneInfo
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch

from streamlit.testing.v1 import AppTest
from storage import ScheduleStore
from flow import summary

APP = str(Path(__file__).with_name('app.py'))
DAY = datetime.now(ZoneInfo('Asia/Seoul')).date() + timedelta(days=1)

def click(at, label):
    next(b for b in at.button if b.label == label).click().run()
    assert not at.exception, at.exception

def choose(at,d):
    iso = d.isocalendar()
    if at.selectbox(key='nav_year').value != iso.year:
        at.selectbox(key='nav_year').set_value(iso.year).run()
    if at.selectbox(key='nav_week').value != iso.week:
        at.selectbox(key='nav_week').set_value(iso.week).run()
    at.button(key='day_'+d.isoformat()).click().run()
    assert not at.exception, at.exception


class AppTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db = str(Path(self.temp.name) / 'flow.sqlite3')
        env = patch.dict(os.environ, {'FLOW_DB_PATH':self.db})
        env.start()
        self.addCleanup(env.stop)
        self.at = AppTest.from_file(APP, default_timeout=15).run()
        self.assertFalse(self.at.exception)
        choose(self.at,DAY)
        click(self.at, '예제 일정으로 시작하기')
        self.store = ScheduleStore(self.db)

    def test_offline_preview_cancel_approve_and_reopen(self):
        at = self.at
        at.time_input(key='target').set_value(time(16,0)).run()
        click(at,'수동 도구 미리보기')
        self.assertEqual(self.store.load(DAY.isoformat())[1][1]['start'],'12:00')
        click(at,'미리보기 취소')
        self.assertEqual(self.store.load(DAY.isoformat())[1][1]['start'],'12:00')
        click(at,'수동 도구 미리보기')
        click(at,'승인 및 적용')
        self.assertEqual(next(x['start'] for x in self.store.load(DAY.isoformat())[1] if x['title']=='점심'),'16:00')
        self.assertFalse(any(b.label=='승인 및 적용' for b in at.button))
        self.assertTrue(any('점심' in e.label and '16:00' in e.label for e in at.button))
        reopened = AppTest.from_file(APP, default_timeout=15).run()
        choose(reopened,DAY)
        self.assertTrue(any('점심' in e.label and '16:00' in e.label for e in reopened.button))

    def test_mock_ai_approval(self):
        at = self.at
        items = self.store.load(DAY.isoformat())[1]
        ident = next(x['id'] for x in items if x['title']=='점심')
        class Msg:
            def __init__(self, calls=None, content=None):
                self.tool_calls, self.content = calls, content
            def model_dump(self,**kwargs):
                return {'role':'assistant','tool_calls':[{'id':x.id,'type':'function','function':vars(x.function)} for x in self.tool_calls]}
        def call(name,args,ident):
            return NS(id=ident,function=NS(name=name,arguments=json.dumps(args)))
        msgs = iter([
            Msg([call('get_schedule',{},'a')]),
            Msg([call('preview_schedule',{'changes':[{'action':'move','id':ident,'preferred_start':'13:00'},
                  {'action':'add','title':'운동','duration':30,'preferred_start':'11:00'}]},'b')]),
            Msg(content='미리보기 성공')])
        class Client:
            def __init__(self,**opts):
                assert opts['base_url']=='https://api.groq.com/openai/v1'
                self.chat = NS(completions=NS(create=lambda **kw:NS(choices=[NS(message=next(msgs))])))
            def __enter__(self): return self
            def __exit__(self,*a): pass
        at.text_input(key='_key_Groq').set_value('gsk_mock_test').run()
        at.text_area(key='query').set_value('점심 오후 1시로 이동').run()
        with patch('openai.OpenAI',Client):
            click(at,'AI 미리보기 생성')
        self.assertTrue(any(b.label=='승인 및 적용' for b in at.button))
        click(at,'승인 및 적용')
        saved = self.store.load(DAY.isoformat())[1]
        self.assertEqual(next(x['start'] for x in saved if x['title']=='점심'),'13:00')
        self.assertEqual(next(x['start'] for x in saved if x['title']=='회의'),'10:00')
        self.assertEqual(summary(saved)['extra_minutes'],30)
        self.assertNotIn(b'gsk_mock_test',Path(self.db).read_bytes())

    def test_complete_cancel_restore_carry(self):
        at=self.at
        items=self.store.load(DAY.isoformat())[1]
        ident=next(t['id'] for t in items if t['title']=='점심')
        report=next(t['id'] for t in items if t['title']=='보고서 작성')
        self.assertTrue(at.button(key='carry'+report).disabled)
        at.button(key='done'+ident).click().run()
        self.assertFalse(at.exception)
        self.assertEqual(summary(self.store.load(DAY.isoformat())[1])['percent'],33)
        at.button(key='done'+ident).click().run()
        at.button(key='cancel'+ident).click().run()
        self.assertFalse(at.exception)
        self.assertEqual(summary(self.store.load(DAY.isoformat())[1])['count'],2)
        self.assertTrue(any('점심' in b.label and '취소' in b.label for b in at.button))
        at.button(key='cancel'+ident).click().run()
        self.assertEqual(summary(self.store.load(DAY.isoformat())[1])['count'],3)
        at.button(key='carry'+ident).click().run()
        self.assertFalse(at.exception)
        self.assertEqual(summary(self.store.load(DAY.isoformat())[1])['count'],2)
        nextday=DAY+timedelta(days=1)
        choose(at,nextday)
        self.assertTrue(any('점심' in b.label and '12:00' in b.label for b in at.button))
        self.assertEqual(summary(self.store.load(nextday.isoformat())[1])['extra_minutes'],60)
        self.assertEqual(at.query_params['date'],nextday.isoformat())

    def test_week_navigation_and_refresh(self):
        at=self.at
        from datetime import date
        choose(at,date(2026,12,31))
        self.assertEqual(at.selectbox(key='nav_week').value,53)
        self.assertEqual(len([b for b in at.button if b.key and b.key.startswith('day_')]),7)
        at.selectbox(key='nav_year').set_value(2027).run()
        self.assertFalse(at.exception)
        self.assertEqual(at.selectbox(key='nav_week').value,52)
        at.selectbox(key='nav_month').set_value(6).run()
        self.assertFalse(at.exception)
        self.assertEqual(at.selectbox(key='nav_month').value,6)
        reopened=AppTest.from_file(APP,default_timeout=15)
        reopened.query_params['date']=DAY.isoformat()
        reopened.run()
        self.assertFalse(reopened.exception)
        self.assertTrue(any('점심' in b.label for b in reopened.button))

    def test_manual_detail_duration_extension(self):
        at=self.at
        ident=next(t['id'] for t in self.store.load(DAY.isoformat())[1] if t['title']=='점심')
        next(b for b in at.button if b.key and b.key.startswith('tasktitle_') and '점심' in b.label).click().run()
        self.assertFalse(at.exception)
        next(w for w in at.number_input if w.label=='소요 시간(분)' and w.value==60).set_value(90)
        click(at,'수정 저장')
        self.assertEqual(summary(self.store.load(DAY.isoformat())[1])['extra_minutes'],30)

if __name__ == '__main__': unittest.main()
