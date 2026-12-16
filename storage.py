"""Local SQLite storage. Existing v2 JSON payloads migrate on read."""
import json
import sqlite3
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path

from flow import validate, plan_carry
from themes import normalize

FIELDS = ('id', 'title', 'start', 'duration', 'priority', 'locked', 'done')
DEFAULTS = {'cancelled':False, 'carried_to':None, 'due_today':False, 'extra_minutes':0}


def clean(items):
    if not isinstance(items, list) or any(not isinstance(x, dict) for x in items):
        raise ValueError('일정 파일은 목록 형식이어야 합니다.')
    try:
        items = [{**{k: x[k] for k in FIELDS},
                  **{k:x.get(k,v) for k,v in DEFAULTS.items()}} for x in items]
        validate(items)
    except (KeyError, TypeError) as exc:
        raise ValueError('일정 파일의 필드가 올바르지 않습니다.') from exc
    return items


class ConflictError(Exception):
    pass


class ScheduleStore:
    def __init__(self, path):
        self.path = Path(path)
        with closing(self.connect()) as con, con:
            con.execute('CREATE TABLE IF NOT EXISTS schedules (day TEXT PRIMARY KEY, revision INTEGER NOT NULL, items TEXT NOT NULL)')
            con.execute('CREATE TABLE IF NOT EXISTS preferences (name TEXT PRIMARY KEY, payload TEXT NOT NULL)')

    def connect(self):
        return sqlite3.connect(self.path, timeout=5)

    def load_theme(self):
        with closing(self.connect()) as con:
            row = con.execute("SELECT payload FROM preferences WHERE name='theme'").fetchone()
        if not row:
            return normalize()
        try:
            return normalize(json.loads(row[0]))
        except (ValueError, TypeError):
            return normalize()

    def save_theme(self, prefs):
        value = normalize(prefs)
        with closing(self.connect()) as con, con:
            con.execute("INSERT INTO preferences(name,payload) VALUES('theme',?) ON CONFLICT(name) DO UPDATE SET payload=excluded.payload",
                        (json.dumps(value,ensure_ascii=False),))
        return value

    @staticmethod
    def _read(con, day):
        row = con.execute('SELECT revision, items FROM schedules WHERE day=?', (day,)).fetchone()
        return (row[0], clean(json.loads(row[1]))) if row else (0, [])

    @staticmethod
    def _write(con, day, revision, items):
        payload = json.dumps(clean(items), ensure_ascii=False)
        con.execute('INSERT INTO schedules(day,revision,items) VALUES(?,?,?) ON CONFLICT(day) DO UPDATE SET revision=excluded.revision,items=excluded.items', (day, revision, payload))

    def load(self, day):
        date.fromisoformat(day)
        with closing(self.connect()) as con:
            return self._read(con,day)

    def save(self, day, expected_revision, items):
        date.fromisoformat(day)
        with closing(self.connect()) as con, con:
            con.execute('BEGIN IMMEDIATE')
            actual, _ = self._read(con,day)
            if expected_revision != actual:
                raise ConflictError('다른 창에서 일정이 변경되었습니다. 최신 목록을 확인하고 다시 시도하세요.')
            self._write(con,day,actual+1,items)
        return actual+1

    def carry(self, day, expected_revision, ident):
        """Save both dates atomically, after re-reading destination schedule."""
        next_day = (date.fromisoformat(day)+timedelta(days=1)).isoformat()
        with closing(self.connect()) as con, con:
            con.execute('BEGIN IMMEDIATE')
            actual, source = self._read(con,day)
            if actual != expected_revision:
                raise ConflictError('다른 창에서 일정이 변경되었습니다. 다시 시도하세요.')
            target_rev, target = self._read(con,next_day)
            source_new, target_new, moved = plan_carry(source,target,ident,next_day)
            self._write(con,day,actual+1,source_new)
            self._write(con,next_day,target_rev+1,target_new)
        return next_day,moved
