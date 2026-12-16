import random
import tempfile
import unittest
from pathlib import Path
from streamlit.testing.v1 import AppTest
from unittest.mock import patch
import os

from themes import PRESETS, DEFAULT_PREFS, normalize, palette, css_variables, contrast
from storage import ScheduleStore
from flow import task

APP = str(Path(__file__).with_name('app.py'))

class ThemeTests(unittest.TestCase):
    def test_all_presets_and_custom_contrast(self):
        candidates=[dict(DEFAULT_PREFS,preset=k) for k in PRESETS]
        rand=random.Random(7)
        candidates += [dict(DEFAULT_PREFS,preset='custom',custom_accent=f'#{rand.randrange(0x1000000):06x}',
                            custom_background=f'#{rand.randrange(0x1000000):06x}') for _ in range(100)]
        candidates += [dict(DEFAULT_PREFS,preset='custom',custom_accent=a,custom_background=b)
                       for a,b in [('#FFFFFF','#FFFFFF'),('#000000','#000000'),('#FFFFFF','#000000'),('#000000','#FFFFFF')]]
        for p in candidates:
            c=palette(p)
            for fg,bg,threshold in [('text','background',4.5),('surface-text','surface',4.5),('on-accent','accent',4.5),
                                    ('on-due','due',4.5),('on-alt','alt',4.5),('muted','surface',4.5),
                                    ('page-muted','background',4.5),('progress','track',3)]:
                self.assertGreaterEqual(contrast(c[fg],c[bg]),threshold,(p,fg,bg))
            self.assertIn('--flow-accent:',css_variables(c))

    def test_invalid_color(self):
        with self.assertRaises(ValueError):
            normalize(dict(DEFAULT_PREFS,custom_accent='red;}</style>'))
        with self.assertRaises(ValueError):
            normalize(dict(DEFAULT_PREFS,preset='unrecognized'))

    def test_persistence_independent_of_schedule(self):
        with tempfile.TemporaryDirectory() as d:
            store=ScheduleStore(Path(d)/'data.sqlite3')
            day='2026-12-17'; items=[task('Meeting','10:00',60)]
            store.save(day,0,items)
            self.assertEqual(store.load_theme(),DEFAULT_PREFS)
            custom=dict(DEFAULT_PREFS,preset='custom',custom_accent='#123abc',custom_background='#fdf0ff')
            store.save_theme(custom)
            reopened=ScheduleStore(Path(d)/'data.sqlite3')
            self.assertEqual(reopened.load_theme()['custom_accent'],'#123ABC')
            self.assertEqual(reopened.load(day),(1,items))

    def test_streamlit_theme_switch_custom_and_reopen(self):
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ,{'FLOW_DB_PATH':str(Path(d)/'data.sqlite3')}):
            at=AppTest.from_file(APP, default_timeout=15).run()
            self.assertFalse(at.exception)
            at.selectbox(key='theme_preset').set_value('christmas').run()
            self.assertFalse(at.exception)
            store=ScheduleStore(Path(d)/'data.sqlite3')
            self.assertEqual(store.load_theme()['preset'],'christmas')
            self.assertTrue(any('--flow-accent:#AD3045' in m.value for m in at.markdown))
            at.selectbox(key='theme_preset').set_value('custom').run()
            self.assertFalse(at.exception)
            at.color_picker(key='theme_accent').set_value('#F1A7C5').run()
            at.color_picker(key='theme_background').set_value('#202035').run()
            self.assertFalse(at.exception)
            self.assertEqual(store.load_theme()['custom_accent'],'#F1A7C5')
            self.assertEqual(store.load_theme()['custom_background'],'#202035')
            self.assertTrue(any('--flow-background:#202035' in m.value for m in at.markdown))
            at.selectbox(key='theme_preset').set_value('spring').run()
            at.selectbox(key='theme_preset').set_value('custom').run()
            self.assertEqual(store.load_theme()['custom_background'],'#202035')
            reopened=AppTest.from_file(APP, default_timeout=15).run()
            self.assertFalse(reopened.exception)
            self.assertEqual(reopened.selectbox(key='theme_preset').value,'custom')
            self.assertEqual(reopened.color_picker(key='theme_accent').value,'#F1A7C5')

if __name__=='__main__':
    unittest.main()
