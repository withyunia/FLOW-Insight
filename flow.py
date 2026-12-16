"""FLOW Insight: deterministic schedule tools and bounded LLM tool loop."""
import copy
import json
import uuid
from datetime import date, timedelta


def minutes(value):
    if not isinstance(value, str) or len(value) != 5 or value[2] != ':':
        raise ValueError('시간은 HH:MM 형식입니다.')
    h, m = map(int, value.split(':'))
    if not 0 <= h < 24 or not 0 <= m < 60:
        raise ValueError('유효하지 않은 시간입니다.')
    return h * 60 + m


def clock(value):
    return f'{value // 60:02d}:{value % 60:02d}'


def task(title, start, duration, priority=2, locked=False, due_today=False):
    if not isinstance(title, str) or not title.strip():
        raise ValueError('할 일 이름을 입력하세요.')
    if type(duration) is not int or not 1 <= duration <= 720:
        raise ValueError('소요 시간은 1~720분 정수입니다.')
    if type(priority) is not int or priority not in (1, 2, 3):
        raise ValueError('우선순위는 1~3입니다.')
    if type(locked) is not bool or type(due_today) is not bool:
        raise ValueError('고정 및 마감 여부는 참/거짓입니다.')
    if minutes(start) + duration >= 1440:
        raise ValueError('자정을 넘기는 일정은 지원하지 않습니다.')
    return dict(id=uuid.uuid4().hex[:10], title=title.strip(), start=start,
                duration=duration, priority=priority, locked=locked, done=False,
                cancelled=False, carried_to=None, due_today=due_today, extra_minutes=0)


def is_active(t):
    return not t.get('cancelled', False) and not t.get('carried_to')


def summary(tasks):
    active = [t for t in tasks if is_active(t)]
    done = sum(t['done'] for t in active)
    total = sum(t['duration'] for t in active)
    extra = sum(t.get('extra_minutes', 0) for t in active)
    return dict(count=len(active), done=done, total_minutes=total,
                base_minutes=total-extra, extra_minutes=extra,
                percent=round(100*done/len(active)) if active else 0)


def week_count(year):
    # ISO-8601: some week-years have 53 Mondays-based weeks.
    return date(year, 12, 28).isocalendar().week


def week_days(day):
    monday = day - timedelta(days=day.weekday())
    return [monday + timedelta(days=i) for i in range(7)]


def set_status(tasks, ident, action):
    items = copy.deepcopy(tasks)
    t = next((x for x in items if x['id'] == ident), None)
    if t is None:
        raise ValueError('일정을 찾을 수 없습니다.')
    if t.get('carried_to'):
        raise ValueError('이월 기록은 변경할 수 없습니다.')
    if action == 'complete':
        if not is_active(t):
            raise ValueError('취소한 일정은 먼저 복원하세요.')
        t['done'] = not t['done']
    elif action == 'cancel':
        if t.get('cancelled'):
            t['cancelled'] = False
        else:
            t['cancelled'] = True
            t['done'] = False
    else:
        raise ValueError('지원하지 않는 상태 변경입니다.')
    validate(items)
    return items


def plan_carry(source, target, ident, next_day):
    """Keep an excluded history row on source day, add a fresh ID on next day."""
    validate(source); validate(target)
    current = next((t for t in source if t['id']==ident), None)
    if current is None or not is_active(current) or current['done'] or current['locked'] or current.get('due_today'):
        raise ValueError('완료·취소·이월·고정·당일 필수 일정은 이월할 수 없습니다.')
    date.fromisoformat(next_day)
    # Preserve start where possible, else find the nearest free 5-minute slot.
    wanted = minutes(current['start'])
    duration = current['duration']
    occupied = [(minutes(t['start']), minutes(t['start'])+t['duration']) for t in target if is_active(t)]
    candidates = [wanted] + sorted(range(9*60, 22*60, 5), key=lambda x:(abs(x-wanted), x))
    start = next((s for s in candidates if s+duration<1440
                  and (s==wanted or s+duration<=22*60)
                  and all(s+duration<=a or s>=b for a,b in occupied)), None)
    if start is None:
        raise ValueError('다음 날에 이월할 빈 시간이 없습니다. 기존 일정은 유지됩니다.')
    new = task(current['title'], clock(start), duration, current['priority'])
    new['extra_minutes'] = duration
    updated = copy.deepcopy(source)
    next(t for t in updated if t['id']==ident)['carried_to'] = next_day
    destination = copy.deepcopy(target)+[new]
    validate(updated); validate(destination)
    return updated, destination, new


def validate(tasks):
    ids = set()
    intervals = []
    for t in tasks:
        task(t['title'], t['start'], t['duration'], t['priority'], t['locked'], t.get('due_today',False))
        if not isinstance(t['id'], str) or not t['id'] or t['id'] in ids:
            raise ValueError('중복 또는 잘못된 ID입니다.')
        if type(t['done']) is not bool or type(t.get('cancelled',False)) is not bool:
            raise ValueError('완료 또는 취소 상태가 잘못되었습니다.')
        carried = t.get('carried_to')
        if carried is not None:
            if not isinstance(carried,str):
                raise ValueError('이월 날짜가 잘못되었습니다.')
            date.fromisoformat(carried)
        if (t.get('cancelled') and (t['done'] or carried)) or (carried and t['done']):
            raise ValueError('일정 상태가 서로 충돌합니다.')
        extra = t.get('extra_minutes',0)
        if type(extra) is not int or not 0 <= extra <= t['duration']:
            raise ValueError('추가 시간이 잘못되었습니다.')
        ids.add(t['id'])
        s = minutes(t['start'])
        if is_active(t):
            intervals.append((s, s + t['duration'], t['title']))
    intervals.sort()
    for left, right in zip(intervals, intervals[1:]):
        if left[1] > right[0]:
            raise ValueError(f'일정 충돌: {left[2]} / {right[2]}')
    return True


def preview(tasks, changes, earliest='09:00', latest='22:00'):
    """Only explicitly selected unfinished/unlocked items are moved.
    Existing unrelated tasks are retained. All changes are atomic."""
    validate(tasks)
    low, high = minutes(earliest), minutes(latest)
    if low >= high or not isinstance(changes, list) or not 1 <= len(changes) <= 20:
        raise ValueError('계획 범위 또는 요청 개수가 잘못되었습니다.')
    before = copy.deepcopy(tasks)
    byid = {t['id']: t for t in before}
    moving, selected = [], set()
    for ch in changes:
        action = ch.get('action')
        preferred = ch.get('preferred_start')
        if preferred is not None and not isinstance(preferred, str):
            raise ValueError('시작 시간이 잘못되었습니다.')
        if preferred is not None:
            minutes(preferred)
        if action == 'move':
            ident = ch.get('id')
            if ident not in byid or ident in selected:
                raise ValueError('잘못된/중복 일정 ID입니다.')
            t = copy.deepcopy(byid[ident])
            if t['locked'] or t['done'] or not is_active(t):
                raise ValueError('고정·완료·취소·이월 일정은 이동할 수 없습니다.')
            selected.add(ident)
        elif action == 'add':
            t = task(ch.get('title'), '00:00', ch.get('duration'),
                     ch.get('priority', 2))
            t['extra_minutes'] = t['duration']
        else:
            raise ValueError('지원하지 않는 동작입니다.')
        moving.append((t, preferred))
    result = [t for t in before if t['id'] not in selected]
    # Explicit times first, then priority. Flexible slots use first-fit.
    moving.sort(key=lambda pair: (pair[1] is None, pair[0]['priority']))
    for t, preferred in moving:
        occupied = [(minutes(x['start']), minutes(x['start']) + x['duration'])
                    for x in result if is_active(x)]
        starts = [minutes(preferred)] if preferred is not None else range(low, high, 5)
        for start in starts:
            end = start + t['duration']
            if low <= start and end <= high and all(
                end <= a or start >= b for a, b in occupied
            ):
                t['start'] = clock(start)
                result.append(t)
                break
        else:
            if preferred is not None:
                start = minutes(preferred)
                if start < low or start+t['duration'] > high:
                    raise ValueError(f"{t['title']}: {preferred}는 허용 시간({clock(low)}–{clock(high)}) 밖입니다.")
                conflicts = [x['title'] for x in result if is_active(x)
                             and start < minutes(x['start'])+x['duration']
                             and start+t['duration'] > minutes(x['start'])]
                if conflicts:
                    raise ValueError(f"{t['title']}: {', '.join(conflicts)}와 시간이 겹칩니다.")
            raise ValueError(f"빈 시간이 부족합니다: {t['title']}")
    validate(result)
    return sorted(result, key=lambda t: t['start'])


def verified_alternatives(tasks, changes, earliest, latest):
    """Return only conflict-free alternatives for a single explicit change."""
    try:
        if len(changes) != 1 or not changes[0].get('preferred_start'):
            return []
        ch = changes[0]
        low, high, wanted = minutes(earliest), minutes(latest), minutes(ch['preferred_start'])
        starts = sorted(range(low, high, 5), key=lambda x: (abs(x-wanted), x))
        result = []
        for start in starts:
            if any(abs(start - minutes(t)) < 30 for t in result):
                continue
            try:
                preview(tasks, [dict(ch, preferred_start=clock(start))], earliest, latest)
            except (ValueError, TypeError, KeyError):
                continue
            result.append(clock(start))
            if len(result) == 3:
                break
        return result
    except (ValueError, TypeError, KeyError, AttributeError, IndexError):
        return []


def calendar_url(t, day):
    from datetime import datetime, timedelta
    from urllib.parse import urlencode
    start = datetime.fromisoformat(f"{day}T{t['start']}:00")
    end = start + timedelta(minutes=t['duration'])
    dates = '/'.join(x.strftime('%Y%m%dT%H%M%S') for x in (start, end))
    return 'https://calendar.google.com/calendar/render?' + urlencode({
        'action': 'TEMPLATE', 'text': t['title'], 'dates': dates, 'ctz': 'Asia/Seoul'})


TOOLS = [
    {'type': 'function', 'function': {'name': 'get_schedule',
     'description': 'Read the selected date and current tasks with exact IDs.',
     'parameters': {'type': 'object', 'properties': {}, 'additionalProperties': False}}},
    {'type': 'function', 'function': {'name': 'preview_schedule',
     'description': 'Preview explicit additions/moves. No saved state changes.',
     'parameters': {'type': 'object', 'properties': {
         'changes': {'type': 'array', 'items': {'type': 'object', 'properties': {
             'action': {'type': 'string', 'enum': ['add', 'move']},
             'id': {'type': 'string'}, 'title': {'type': 'string'},
             'duration': {'type': 'integer'}, 'priority': {'type': 'integer'},
             'preferred_start': {'type': 'string', 'description': 'HH:MM; omit if flexible'}
         }, 'required': ['action'], 'additionalProperties': False}},
         'earliest': {'type': 'string'}, 'latest': {'type': 'string'}},
         'required': ['changes'], 'additionalProperties': False}}}
]
SYSTEM = '''당신은 하루 일정 재설계 에이전트다. 선택한 날짜만 처리한다.
먼저 get_schedule로 기존 일정을 확인한다. 명확한 요청만 preview_schedule로 검증한다.
이동은 실제 ID를 사용하고, 추가는 제목, 정수 소요시간, 우선순위(1 높음, 2 보통, 3 낮음)를 지정한다.
선호 시작시간이 명시되면 HH:MM을 사용한다. 유연한 일정은 preferred_start 필드를 생략한다.
고정/완료 일정은 이동하지 않는다. 취소·이월 기록은 활성 일정으로 간주하지 않는다. 의미가 불명확하면 확인 질문을 하고 변경하지 않는다.
시간이 명확한 추가/이동 요청은 충돌이 예상되어도 preview_schedule을 호출해서 검증한다.
충돌 시 사용자 지정 시간이나 제약을 마음대로 무시하지 말고 대안 승인을 요청한다.
도구 오류에 verified_alternatives가 있으면 그 시작 시간만 대안으로 제시한다.
검증된 대안이 없으면 시간대를 만들어내지 말고 다른 시간대를 요청한다.
도구 결과가 성공일 때만 미리보기 성공으로 설명한다. 저장은 사용자가 별도 버튼으로 한다.
과거 시각 또는 다른 날짜를 임의로 조정하지 않는다. 요청과 무관한 일정은 건드리지 않는다.'''


def run_agent(client, model, user_input, tasks, day, now):
    """Client dependency is injected so the tool loop can be unit tested."""
    messages = [{'role': 'system', 'content': SYSTEM},
                {'role': 'user', 'content': f'선택 날짜: {day}; 현재 한국 시간: {now}\n{user_input}'}]
    proposal = None
    trace = []
    read = False
    # For today, never propose an earlier time than the current minute.
    earliest_limit = now[11:16] if now[:10] == day else '00:00'
    for _ in range(6):
        response = client.chat.completions.create(model=model, messages=messages,
                                                tools=TOOLS, tool_choice='auto')
        msg = response.choices[0].message
        if not msg.tool_calls:
            return msg.content or '응답이 없습니다.', proposal, trace
        messages.append(msg.model_dump(exclude_none=True))
        for call in msg.tool_calls:
            name = call.function.name
            args = None
            try:
                args = json.loads(call.function.arguments)
                if name == 'get_schedule':
                    value = {'date': day, 'tasks': [t for t in tasks if is_active(t)]}
                    read = True
                elif name == 'preview_schedule':
                    proposal = None
                    if not read:
                        raise ValueError('get_schedule를 먼저 호출하세요.')
                    low = max(args.get('earliest', '09:00'), earliest_limit)
                    proposal = preview(tasks, args['changes'], low, args.get('latest', '22:00'))
                    value = {'status': 'success', 'preview': [t for t in proposal if is_active(t)]}
                else:
                    raise ValueError('허용되지 않은 도구입니다.')
                trace.append(f'{name}: 성공')
            except (ValueError, KeyError, TypeError, AttributeError) as e:
                value = {'status': 'error', 'message': str(e)}
                if name == 'preview_schedule' and read and isinstance(args, dict):
                    try:
                        value['verified_alternatives'] = verified_alternatives(
                            tasks, args['changes'], max(args.get('earliest', '09:00'), earliest_limit),
                            args.get('latest', '22:00'))
                    except (TypeError, ValueError, KeyError):
                        value['verified_alternatives'] = []
                trace.append(f'{name}: 실패 - {e}')
            messages.append({'role': 'tool', 'tool_call_id': call.id,
                             'content': json.dumps(value, ensure_ascii=False)})
    return '도구 호출 한도에 도달했습니다. 다시 요청해주세요.', None, trace
