import unittest
from types import SimpleNamespace
from flow import task, preview, validate, run_agent, calendar_url

class FlowTests(unittest.TestCase):
    def setUp(self):
        self.tasks = [task('회의','10:00',60,1,True), task('점심','12:00',60), task('보고서','14:00',90,1)]
    def test_move(self):
        p = preview(self.tasks,[{'action':'move','id':self.tasks[1]['id'],'preferred_start':'16:00'}])
        self.assertEqual(next(x['start'] for x in p if x['title']=='점심'),'16:00')
        self.assertEqual(self.tasks[1]['start'],'12:00')
    def test_overlap(self):
        with self.assertRaises(ValueError):
            preview(self.tasks,[{'action':'move','id':self.tasks[1]['id'],'preferred_start':'10:30'}])
    def test_locked(self):
        with self.assertRaises(ValueError):
            preview(self.tasks,[{'action':'move','id':self.tasks[0]['id'],'preferred_start':'16:00'}])
    def test_add(self):
        p=preview(self.tasks,[{'action':'add','title':'운동','duration':30,'priority':1}]); self.assertEqual(len(p),4); self.assertTrue(validate(p))
    def test_calendar(self):
        self.assertIn('Asia%2FSeoul',calendar_url(self.tasks[0],'2026-12-16'))
    def test_tool_loop(self):
        import json
        class Msg:
            def __init__(self, calls=None, content=None): self.tool_calls=calls; self.content=content
            def model_dump(self, **kw): return {'role':'assistant','tool_calls':[{'id':x.id,'type':'function','function':vars(x.function)} for x in self.tool_calls]}
        def call(name,args,ident): return SimpleNamespace(id=ident,function=SimpleNamespace(name=name,arguments=json.dumps(args)))
        msgs=iter([Msg([call('get_schedule',{},'a')]), Msg([call('preview_schedule',{'changes':[{'action':'move','id':self.tasks[1]['id'],'preferred_start':'16:00'}]},'b')]),Msg(content='미리보기 성공')])
        client=SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=lambda **kw: SimpleNamespace(choices=[SimpleNamespace(message=next(msgs))]))))
        text,p,trace=run_agent(client,'test','점심 이동',self.tasks,'2026-12-16','2026-12-15T12:00:00+09:00')
        self.assertEqual(len(trace),2); self.assertIsNotNone(p); self.assertEqual(self.tasks[1]['start'],'12:00')
    def test_no_space(self):
        with self.assertRaises(ValueError): preview(self.tasks,[{'action':'add','title':'운동','duration':120}], '10:00','11:00')
    def test_invalid(self):
        with self.assertRaises(ValueError): task('오류','25:00',30)
if __name__=='__main__': unittest.main()
