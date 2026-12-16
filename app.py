"""FLOW Insight — Streamlit UI with local persistence and human approval."""
import copy
import hashlib
import calendar
import json
import os
import sqlite3
from datetime import datetime, date, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import streamlit as st
from flow import (task, preview, run_agent, calendar_url, minutes, clock,
                  is_active, summary, week_count, week_days, set_status)
from providers import PROVIDERS, client_options, error_message
from storage import ScheduleStore, ConflictError, clean
from themes import PRESETS, DEFAULT_PREFS, palette, css_variables

st.set_page_config(page_title='FLOW Insight', layout='wide', initial_sidebar_state='collapsed')
ss=st.session_state
try:
    store=ScheduleStore(os.environ.get('FLOW_DB_PATH',str(Path(__file__).with_name('flow_data.sqlite3'))))
    prefs=store.load_theme()
except (OSError,sqlite3.Error,ValueError):
    st.error('저장 데이터를 열 수 없습니다. FLOW 폴더의 저장 권한과 데이터 파일을 확인하세요.')
    st.stop()
colors=palette(prefs)
st.markdown("<style>"+css_variables(colors)+"</style>",unsafe_allow_html=True)
st.markdown("""
<style>
.block-container {max-width: 1380px; padding-top: 2.6rem; padding-bottom: 4rem;}
html, body, [data-testid="stAppViewContainer"] {font-family:Arial,"Malgun Gothic","Apple SD Gothic Neo",sans-serif;}
html,body,.stApp,[data-testid="stAppViewContainer"],[data-testid="stMain"] {background:var(--flow-background)!important;color:var(--flow-text)!important;}
[data-testid="stHeader"],[data-testid="stToolbar"] {background:transparent!important;color:var(--flow-text)!important;}
[data-testid="stSidebar"],[data-testid="stSidebarContent"] {background:var(--flow-sidebar)!important;color:var(--flow-text)!important;}
[data-testid="stSidebar"] {border-right:1px solid var(--flow-border);}
.stApp :is(h1,h2,h3,h4,h5, p,label,[data-testid="stMarkdownContainer"]) {color:inherit;}
.stApp [data-testid="stMarkdownContainer"],.stApp [data-testid="stWidgetLabel"] {color:var(--flow-text);}
[data-testid="stCaptionContainer"],[data-testid="stCaptionContainer"] p {color:var(--flow-page-muted)!important;}
[data-testid="stExpander"] details {background:var(--flow-surface)!important;border-color:var(--flow-border)!important;border-radius:10px;color:var(--flow-surface-text);}
[data-testid="stExpander"] summary {color:var(--flow-surface-text)!important;}
[data-testid="stForm"] {background:var(--flow-surface)!important;border-color:var(--flow-border)!important;border-radius:10px;color:var(--flow-surface-text);}
[data-testid="stVerticalBlockBorderWrapper"] > div {border-color:var(--flow-border)!important;border-radius:14px;}
[data-testid="stButton"] button,[data-testid="stFormSubmitButton"] button,[data-testid="stDownloadButton"] button,[data-testid="stLinkButton"] a {border-radius:8px;font-weight:550;}
:is([data-testid="stButton"],[data-testid="stFormSubmitButton"],[data-testid="stDownloadButton"]) button:is([kind="primary"],[data-testid="stBaseButton-primary"]) {background:var(--flow-accent)!important;color:var(--flow-on-accent)!important;border-color:var(--flow-focus)!important;}
:is([data-testid="stButton"],[data-testid="stFormSubmitButton"],[data-testid="stDownloadButton"]) button:not([kind="primary"]):not([data-testid="stBaseButton-primary"]),[data-testid="stLinkButton"] a {background:var(--flow-surface)!important;color:var(--flow-surface-text)!important;border-color:var(--flow-border)!important;}
:is([data-testid="stButton"],[data-testid="stFormSubmitButton"],[data-testid="stDownloadButton"]) button p,[data-testid="stLinkButton"] a p {color:inherit!important;}
:is([data-testid="stButton"],[data-testid="stFormSubmitButton"],[data-testid="stDownloadButton"]) button [data-testid="stMarkdownContainer"],[data-testid="stLinkButton"] a [data-testid="stMarkdownContainer"] {color:inherit!important;}
:is([data-testid="stButton"],[data-testid="stFormSubmitButton"],[data-testid="stDownloadButton"]) button:not(:disabled):hover {border-color:var(--flow-focus)!important;filter:brightness(.96);}
:is([data-testid="stButton"],[data-testid="stFormSubmitButton"],[data-testid="stDownloadButton"]) button:disabled {opacity:.48!important;cursor:not-allowed;}
.stApp :is(input,textarea), [data-baseweb="input"], [data-baseweb="textarea"],[data-baseweb="select"]>div {background:var(--flow-input)!important;color:var(--flow-surface-text)!important;border-color:var(--flow-border)!important;}
.stApp :is(input,textarea)::placeholder {color:var(--flow-muted)!important;opacity:.85;}
[data-baseweb="input"]:focus-within,[data-baseweb="textarea"]:focus-within,[data-baseweb="select"]:focus-within>div {border-color:var(--flow-focus)!important;box-shadow:0 0 0 1px var(--flow-focus)!important;}
[data-baseweb="select"] svg,[data-baseweb="input"] svg {color:inherit!important;}
[data-baseweb="popover"] [role="listbox"],[data-baseweb="popover"] [role="option"] {background:var(--flow-surface)!important;color:var(--flow-surface-text)!important;}
[data-baseweb="popover"] [role="option"]:hover {background:var(--flow-alt)!important;color:var(--flow-on-alt)!important;}
[data-baseweb="checkbox"] [aria-checked="true"],[data-baseweb="checkbox"] input:checked+div {background:var(--flow-accent)!important;border-color:var(--flow-focus)!important;}
[data-testid="stAlert"] {background:var(--flow-alt)!important;color:var(--flow-on-alt)!important;border-left:3px solid var(--flow-focus);}
[data-testid="stAlert"] [data-testid="stMarkdownContainer"] {color:var(--flow-on-alt)!important;}
[data-testid="stCodeBlock"] {color:var(--flow-surface-text);}
[data-testid="stFileUploaderDropzone"] {background:var(--flow-alt)!important;color:var(--flow-on-alt)!important;}
[data-testid="stFileUploaderDropzone"] small {color:var(--flow-on-alt)!important;}
.stApp hr {border-color:var(--flow-border)!important;}
h1,h2,h3 {letter-spacing:-.025em;}
.flow-brand {font-size:2.1rem;line-height:1.15;font-weight:800;letter-spacing:-.06em;color:var(--flow-accent-ink);}
.flow-sub {font-size:.9rem;color:var(--flow-page-muted);margin:.45rem 0 1rem;}
.flow-day {font-size:.77rem;color:var(--flow-page-muted);text-align:center;margin-top:-.4rem;font-variant-numeric:tabular-nums;}
.flow-day-selected {font-weight:750;color:var(--flow-accent-ink);}
.flow-bar-card {background:var(--flow-surface);border:1px solid var(--flow-border);border-radius:13px;padding:15px 17px 14px;min-height:110px;box-sizing:border-box;}
.flow-bar-heading {display:flex;justify-content:space-between;align-items:baseline;gap:12px;font-size:.92rem;font-weight:650;color:var(--flow-surface-text);margin-bottom:10px;}
.flow-bar-heading strong {font-size:1.08rem;font-variant-numeric:tabular-nums;white-space:nowrap;}
.flow-track {display:flex;height:10px;width:100%;background:var(--flow-track);border-radius:7px;overflow:hidden;}
.flow-track span {display:block;height:100%;}
.flow-bar-foot {font-size:.78rem;color:var(--flow-muted);margin-top:8px;display:flex;gap:14px;flex-wrap:wrap;align-items:center;}
.flow-dot {display:inline-block;width:8px;height:8px;margin-right:5px;border-radius:2px;vertical-align:1px;}
.flow-theme-preview {display:flex;align-items:center;gap:.55rem;font-size:.8rem;color:var(--flow-page-muted);flex-wrap:wrap;}
.flow-theme-preview span {display:inline-block;width:22px;height:22px;border-radius:5px;border:1px solid var(--flow-border);vertical-align:middle;margin-right:.25rem;}
[class*="st-key-week_nav"] [data-testid="stButton"] button {min-height:2.5rem;padding:.3rem .1rem;font-size:.85rem;}
[class*="st-key-row_"] {border-radius:10px;}
[class*="st-key-row_due_"] {background:var(--flow-due)!important;border-color:var(--flow-focus)!important;border-left:4px solid var(--flow-focus)!important;}
[class*="st-key-row_normal_"], [class*="st-key-row_high_"] {background:var(--flow-surface)!important;}
[class*="st-key-row_done_"] {background:var(--flow-done)!important;}
[class*="st-key-row_inactive_"] {background:var(--flow-inactive)!important;}
[class*="st-key-row_"] [data-testid="stButton"] button {min-height:2.25rem;padding:.28rem .3rem;font-size:.79rem;white-space:normal;}
[class*="st-key-row_"] [data-testid="stButton"] button p {font-size:inherit;}
[class*="st-key-tasktitle_"] [data-testid="stButton"] button:not([kind="primary"]):not([data-testid="stBaseButton-primary"]) {text-align:left;justify-content:flex-start;border:0!important;background:transparent!important;box-shadow:none!important;padding:.25rem 0!important;color:var(--flow-surface-text)!important;}
[class*="st-key-row_due_"] [class*="st-key-tasktitle_"] [data-testid="stButton"] button:not([kind="primary"]):not([data-testid="stBaseButton-primary"]) {color:var(--flow-on-due)!important;}
[class*="st-key-row_done_"] [class*="st-key-tasktitle_"] [data-testid="stButton"] button:not([kind="primary"]):not([data-testid="stBaseButton-primary"]) {color:var(--flow-on-done)!important;}
[class*="st-key-row_inactive_"] [class*="st-key-tasktitle_"] [data-testid="stButton"] button:not([kind="primary"]):not([data-testid="stBaseButton-primary"]) {color:var(--flow-on-inactive)!important;}
[class*="st-key-tasktitle_"] button p {text-align:left;line-height:1.4;overflow-wrap:anywhere;}
[class*="st-key-row_inactive_"] [class*="st-key-tasktitle_"] button p,
[class*="st-key-row_done_"] [class*="st-key-tasktitle_"] button p {text-decoration:line-through;}
[class*="st-key-row_high_"] [class*="st-key-tasktitle_"] button p::first-letter,
[class*="st-key-row_due_"] [class*="st-key-tasktitle_high_"] button p::first-letter {color:var(--flow-star)!important;}
[class*="st-key-row_"] [data-testid="stHorizontalBlock"] {align-items:center;gap:.35rem;}
[class*="st-key-row_"] [data-testid="stVerticalBlock"] {gap:.45rem;}
[class*="st-key-week_nav"] [data-testid="stHorizontalBlock"] {gap:.35rem;}
@media(max-width:700px){
  [class*="st-key-week_days"] [data-testid="stHorizontalBlock"] {display:flex!important;flex-direction:row!important;flex-wrap:nowrap!important;gap:.2rem!important;}
  [class*="st-key-week_days"] [data-testid="stColumn"] {min-width:0!important;flex:1 1 0!important;width:auto!important;}
  [class*="st-key-week_days"] button {min-width:0!important;}
  [class*="st-key-row_actions"] [data-testid="stHorizontalBlock"] {display:flex!important;flex-direction:row!important;flex-wrap:nowrap!important;}
  [class*="st-key-row_actions"] [data-testid="stColumn"] {min-width:0!important;flex:1 1 0!important;width:auto!important;}
}
@media(max-width:640px){.block-container{padding-top:1.8rem;padding-left:1rem;padding-right:1rem}.flow-brand{font-size:1.8rem;}}
</style>
""", unsafe_allow_html=True)

now = datetime.now(ZoneInfo('Asia/Seoul'))
ss = st.session_state
if 'nav_date' not in ss:
    try:
        selected_url = date.fromisoformat(st.query_params.get('date',''))
        if not 2000 <= selected_url.year <= 2100:
            raise ValueError
        ss.nav_date = selected_url
    except (ValueError,TypeError):
        ss.nav_date = now.date()

def choose_day(d):
    ss.nav_date = d
    st.query_params['date'] = d.isoformat()

def choose_year():
    old = ss.nav_date.isocalendar()
    year = ss.nav_year
    choose_day(date.fromisocalendar(year,min(old.week,week_count(year)),old.weekday))

def choose_month():
    year, month = ss.nav_year, ss.nav_month
    old = ss.nav_date
    # Jan/Dec can cross an ISO year: use a date within the requested month and week-year.
    picked = date(year,month,min(old.day,calendar.monthrange(year,month)[1]))
    if picked.isocalendar().year != year:
        picked = date(year,month,7 if month==1 else 24)
    choose_day(picked)

def choose_week():
    choose_day(date.fromisocalendar(ss.nav_year,ss.nav_week,ss.nav_date.isoweekday()))

selected = ss.nav_date
iso = selected.isocalendar()
ss.nav_year, ss.nav_month, ss.nav_week = iso.year, selected.month, iso.week
top, date_col = st.columns([1.02, 1], gap='large')
with top:
    st.markdown('<div class="flow-brand">FLOW Insight</div><div class="flow-sub">오늘을 계획하고, 변화에 맞춰 일정을 다시 설계하세요.</div>', unsafe_allow_html=True)
    if selected != now.date():
        st.button('오늘',key='today',on_click=choose_day,args=(now.date(),))
with date_col:
    with st.container(key='week_nav'):
        a,b,c = st.columns([1,1,1.3],gap='small')
        a.selectbox('연도',range(2000,2102),key='nav_year',on_change=choose_year,label_visibility='collapsed')
        b.selectbox('월',range(1,13),format_func=lambda x: calendar.month_abbr[x],key='nav_month',on_change=choose_month,label_visibility='collapsed')
        c.selectbox('주차',range(1,week_count(iso.year)+1),format_func=lambda x:f'{x}/{week_count(iso.year)} wks',key='nav_week',on_change=choose_week,label_visibility='collapsed')
        with st.container(key='week_days'):
            for col, name, d in zip(st.columns(7,gap='small'),['M','T','W','TH','F','S','S'],week_days(selected)):
                with col:
                    st.button(name,key='day_'+d.isoformat(),type='primary' if d==selected else 'secondary',
                              width='stretch',on_click=choose_day,args=(d,),help=d.isoformat())
                    st.markdown(f'<div class="flow-day {"flow-day-selected" if d==selected else ""}">{d.month}/{d.day}</div>',unsafe_allow_html=True)
day = selected.isoformat()
try:
    revision, tasks = store.load(day)
except (OSError, sqlite3.Error, ValueError) as e:
    st.error('일정 데이터를 열 수 없습니다. FLOW 폴더의 저장 권한과 데이터 파일을 확인하세요.')
    st.stop()

ss = st.session_state
if 'provider_keys' not in ss:
    ss.provider_keys = {}
    ss.provider_models = {}
if ss.get('active_day') != day:
    ss.active_day = day
    ss.pending = None
    ss.message = ''
    ss.trace = []
    ss.notice = None
    ss.query = ''
    ss.edit_id = None
    ss.restore_confirm = False
if ss.get('pending') and ss.pending[:2] != (day, revision):
    ss.pending = None
    ss.message = ''
    ss.trace = []
    ss.notice = ('warning', '일정이 바뀌어 기존 미리보기를 취소했습니다. 다시 요청해주세요.')

def changed(items, notice='일정이 저장되었습니다.', preserve_trace=False):
    try:
        store.save(day, revision, items)
    except ConflictError as e:
        ss.notice = ('warning', str(e))
        ss.pending = None
        ss.message = ''
        ss.trace = []
        st.rerun()
    except ValueError as e:
        st.error(str(e))
        return
    except (OSError, sqlite3.Error):
        st.error('저장하지 못했습니다. 기존 일정은 유지됩니다. 저장 권한을 확인하세요.')
        return
    ss.pending = None
    ss.message = ''
    if not preserve_trace:
        ss.trace = []
    ss.notice = ('success', notice)
    st.rerun()

def remember(store_name, widget, provider):
    ss[store_name][provider] = ss[widget]

def load_example():
    if tasks:
        st.warning('예제는 일정이 없는 날짜에서만 시작할 수 있습니다.')
    else:
        changed([task('회의', '10:00', 60, 1, True), task('점심', '12:00', 60),
                 task('보고서 작성', '14:00', 90, 1, due_today=True)], '예제 일정을 저장했습니다.')

def save_theme_from_widgets():
    # Called before the next full run; only validated color settings persist.
    try:
        choice=ss.theme_preset
        new=dict(store.load_theme(),preset=choice)
        if choice=='custom':
            new.update(custom_accent=ss.get('theme_accent',new['custom_accent']),
                       custom_background=ss.get('theme_background',new['custom_background']))
        store.save_theme(new)
        ss.theme_error=''
    except (OSError,sqlite3.Error,ValueError):
        ss.theme_error='테마를 저장하지 못했습니다. 저장 권한을 확인하세요.'

ss.theme_preset=prefs['preset']
ss.theme_accent=prefs['custom_accent']
ss.theme_background=prefs['custom_background']
with st.sidebar:
    st.header('설정')
    with st.expander('테마 설정',expanded=True):
        st.selectbox('테마',list(PRESETS),format_func=lambda v:PRESETS[v][0],
                     key='theme_preset',on_change=save_theme_from_widgets)
        if prefs['preset']=='custom':
            a,b=st.columns(2)
            a.color_picker('강조색',key='theme_accent',on_change=save_theme_from_widgets)
            b.color_picker('배경색',key='theme_background',on_change=save_theme_from_widgets)
        st.markdown(f'<div class="flow-theme-preview"><div><span style="background:{colors["accent"]}"></span>강조색</div><div><span style="background:{colors["background"]}"></span>배경색</div></div>',unsafe_allow_html=True)
        st.caption('색상이 즉시 적용되고 자동 저장됩니다.')
        if ss.get('theme_error'):
            st.warning(ss.theme_error)
    st.divider()
    st.subheader('AI 연결')
    provider = st.selectbox('AI 제공처', list(PROVIDERS), format_func=lambda p: {
        'Groq': 'Groq · 무료 플랜 추천', 'Gemini': 'Google Gemini · 무료 범위',
        'OpenRouter': 'OpenRouter · 무료 모델 전용', 'OpenAI': 'OpenAI · 유료'}[p])
    _, default_model, key_url = PROVIDERS[provider]
    key_widget, model_widget = '_key_' + provider, '_model_' + provider
    key = st.text_input('API 키', type='password', key=key_widget,
                        value=ss.provider_keys.get(provider, ''),
                        on_change=remember, args=('provider_keys', key_widget, provider))
    model = st.text_input('모델 ID', key=model_widget,
                          value=ss.provider_models.get(provider, default_model),
                          on_change=remember, args=('provider_models', model_widget, provider))
    st.link_button('API 키 발급', key_url, width='stretch')
    allow_paid = st.checkbox('OpenAI 유료 사용에 동의합니다.', key='allow_paid') if provider == 'OpenAI' else False
    if provider != 'OpenAI':
        st.caption('무료 한도 내에서 사용하세요. Groq/Gemini는 계정의 결제 상태에 따라 과금될 수 있습니다.')
    st.caption('API 키는 세션 메모리에만 보관하며 제공처를 자동 전환하지 않습니다. AI 호출 시 일정 정보가 선택한 제공처로 전송됩니다.')
    if st.button('API 연결 테스트', width='stretch'):
        try:
            from openai import OpenAI
            opts = client_options(provider, key, model, allow_paid)
        except ValueError as e:
            st.warning(str(e))
        else:
            try:
                with st.spinner('연결 확인 중'):
                    with OpenAI(**opts) as client:
                        response = client.chat.completions.create(model=model.strip(), messages=[{'role':'user','content':'Reply with OK.'}])
                    if not response.choices:
                        raise RuntimeError('empty response')
                st.success('API 응답 확인 완료')
            except Exception as e:
                st.error(error_message(e))
    st.divider()
    st.subheader('일정 데이터')
    st.caption('이 PC의 FLOW 폴더에 자동 저장됩니다. API 키는 파일에 저장하지 않습니다.')
    st.download_button('선택 날짜 JSON 백업', json.dumps(tasks, ensure_ascii=False, indent=2),
                       file_name=f'flow-{day}.json', mime='application/json', width='stretch')
    with st.expander('JSON 복원'):
        upload = st.file_uploader('기존 일정 파일', type=['json'], key='restore_file')
        replace = st.checkbox('선택한 날짜의 일정을 교체합니다.', key='restore_confirm')
        if st.button('일정 복원', disabled=not (upload and replace), width='stretch'):
            try:
                items = clean(json.loads(upload.getvalue()))
                changed(items, '백업에서 일정을 복원했습니다.')
            except (ValueError, TypeError, UnicodeError):
                st.error('잘못된 일정 파일입니다. 기존 일정은 유지됩니다.')
    if st.button('예제 일정 불러오기', width='stretch'):
        load_example()

stats = summary(tasks)
def fmt_minutes(m):
    return f'{m//60}시간 {m%60}분' if m>=60 else f'{m}분'

def bar_card(label, value, segments, footer, aria):
    fills = ''.join(f'<span style="width:{max(0,min(100,w)):.4f}%;background:{color};"></span>' for w,color in segments)
    st.markdown(f"""
    <div class="flow-bar-card">
      <div class="flow-bar-heading"><span>{label}</span><strong>{value}</strong></div>
      <div class="flow-track" role="img" aria-label="{aria}">{fills}</div>
      <div class="flow-bar-foot">{footer}</div>
    </div>
    """,unsafe_allow_html=True)

a,b = st.columns([1,1])
with a:
    bar_card('일정 완료율', f"{stats['percent']}%",
             [(stats['percent'],colors['progress'])],
             f"완료 {stats['done']} / 전체 {stats['count']}개",
             f"일정 완료율 {stats['percent']}퍼센트")
with b:
    total = stats['total_minutes']
    base_pct = 100*stats['base_minutes']/total if total else 0
    extra_pct = 100*stats['extra_minutes']/total if total else 0
    bar_card('총 계획 시간',fmt_minutes(total),[(base_pct,colors['time-base']),(extra_pct,colors['time-extra'])],
             f'<span><i class="flow-dot" style="background:{colors["time-base"]}"></i>기본 {fmt_minutes(stats["base_minutes"])}</span><span><i class="flow-dot" style="background:{colors["time-extra"]}"></i>추가 {fmt_minutes(stats["extra_minutes"])}</span>',
             f'기본 {stats["base_minutes"]}분, 추가 {stats["extra_minutes"]}분')
if ss.notice:
    kind, msg = ss.notice
    getattr(st, kind)(msg)
    ss.notice = None

left, right = st.columns([1.3, 1], gap='large')
def priority_label(x):
    return {1:'높음', 2:'보통', 3:'낮음'}[x]

def endtime(t):
    return clock(minutes(t['start'])+t['duration'])

with left:
    st.subheader('나의 일정')
    with st.expander('새 일정 추가', expanded=not tasks):
        with st.form('new', clear_on_submit=True):
            title = st.text_input('할 일', placeholder='예: 보고서 작성')
            a,b = st.columns(2)
            start = a.time_input('시작 시간', datetime.strptime('09:00', '%H:%M').time(), step=300)
            duration = b.number_input('소요 시간(분)', min_value=1, max_value=720, value=30, step=5)
            a,b = st.columns(2)
            priority = a.selectbox('우선순위', [1,2,3], index=1, format_func=priority_label)
            locked = b.checkbox('고정 일정', help='AI가 임의로 이동할 수 없는 일정입니다.')
            due_today = st.checkbox('당일 필수', help='선택 날짜까지 꼭 마쳐야 하는 일정입니다.')
            if st.form_submit_button('일정 추가', type='primary', width='stretch'):
                try:
                    changed(tasks + [task(title, start.strftime('%H:%M'), int(duration), priority, locked, due_today)])
                except ValueError as e:
                    st.error(str(e))
    if not tasks:
        st.info('등록된 일정이 없습니다.')
        if st.button('예제 일정으로 시작하기', width='stretch'):
            load_example()
    if tasks:
        st.caption('일정명을 누르면 상세 수정 및 삭제할 수 있습니다.')
    def do_status(t, action):
        try:
            updated = set_status(tasks,t['id'],action)
            if action == 'complete':
                msg = '완료 상태를 변경했습니다.'
            else:
                msg = '일정을 복원했습니다.' if t.get('cancelled') else '일정을 취소했습니다. 기록은 유지됩니다.'
            changed(updated,msg)
        except ValueError as e:
            st.error(str(e))

    def carry(t):
        try:
            next_day, moved = store.carry(day,revision,t['id'])
            ss.pending = None; ss.message = ''; ss.trace = []; ss.edit_id = None
            ss.notice = ('success',f"{moved['title']} → {next_day[5:]} {moved['start']}로 이월했습니다.")
            st.rerun()
        except (ConflictError,ValueError) as e:
            st.error(str(e))
        except (OSError,sqlite3.Error):
            st.error('이월 저장에 실패했습니다. 기존 일정은 유지됩니다.')

    def markdown_title(value):
        # Streamlit button labels support Markdown; escape user-supplied punctuation.
        punctuation = chr(92) + "`*_{}[]()#+-.!|<>~"
        return ''.join((chr(92)+ch if ch in punctuation else ch) for ch in value.replace(chr(10),' ').replace(chr(13),' '))

    for section, lower, upper in [('오전',0,720), ('오후',720,1080), ('저녁',1080,1440)]:
        group = sorted([t for t in tasks if lower <= minutes(t['start']) < upper], key=lambda t:t['start'])
        if not group:
            continue
        st.caption(f'{section} · {sum(is_active(t) for t in group)}개')
        for t in group:
            ident = hashlib.sha256(t['id'].encode()).hexdigest()[:14]
            active = is_active(t)
            carried = t.get('carried_to')
            cancelled = t.get('cancelled')
            due = t.get('due_today') and active and not t['done']
            tone = 'inactive' if not active else 'done' if t['done'] else 'due' if due else 'high' if t['priority']==1 else 'normal'
            status = (' · 고정' if t['locked'] else '') + (' · 당일 필수' if t.get('due_today') else '')
            status += ' · 취소' if cancelled else f" · {carried[5:]} 이월" if carried else ' · 완료' if t['done'] else ''
            label = ('★ ' if t['priority']==1 else '') + f"{t['start']}–{endtime(t)} | {markdown_title(t['title'])}{status}"
            with st.container(border=True,key=f'row_{tone}_{ident}'):
                title_col, actions_col = st.columns([1.5,1],gap='small',vertical_alignment='center')
                with title_col:
                    if st.button(label,key=f"tasktitle_{'high_' if t['priority']==1 else ''}{ident}",width='stretch',help='일정 상세 보기'):
                        ss.edit_id = None if ss.get('edit_id')==t['id'] else t['id']
                with actions_col:
                    with st.container(key='row_actions_'+ident):
                        complete, cancel, nextd = st.columns(3,gap='small',vertical_alignment='center')
                        if complete.button('되돌리기' if t['done'] else '완료',key='done'+t['id'],disabled=not active,width='stretch',help='완료 상태 변경'):
                            do_status(t,'complete')
                        if cancel.button('복원' if cancelled else '취소',key='cancel'+t['id'],disabled=bool(carried),width='stretch',help='취소는 기록만 남기고 집계에서 제외합니다.'):
                            do_status(t,'cancel')
                        if nextd.button('이월',key='carry'+t['id'],disabled=not active or t['done'] or t['locked'] or t.get('due_today',False),width='stretch',
                                        help='다음 날에 저장합니다. 고정·당일 필수·완료 일정은 이월할 수 없습니다.'):
                            carry(t)
                if ss.get('edit_id') == t['id']:
                    st.caption(f"{t['duration']}분 · 우선순위 {priority_label(t['priority'])}" + (f" · 추가 시간 {t['extra_minutes']}분" if t.get('extra_minutes') else ''))
                    if carried:
                        st.info(f'{carried}에 이월된 기록입니다. 실제 일정은 다음 날짜에서 수정하세요.')
                    else:
                        if active:
                            st.link_button('캘린더에 추가',calendar_url(t,day),width='stretch')
                        with st.form('edit'+t['id']):
                            edit_title = st.text_input('할 일', t['title'])
                            a,b = st.columns(2)
                            edit_start = a.time_input('시작 시간', datetime.strptime(t['start'], '%H:%M').time(), step=60)
                            edit_duration = b.number_input('소요 시간(분)', 1, 720, t['duration'])
                            a,b = st.columns(2)
                            edit_priority = a.selectbox('우선순위', [1,2,3], index=t['priority']-1, format_func=priority_label)
                            edit_locked = b.checkbox('고정 일정', t['locked'])
                            edit_due = st.checkbox('당일 필수',t.get('due_today',False))
                            if st.form_submit_button('수정 저장',width='stretch'):
                                try:
                                    item = task(edit_title,edit_start.strftime('%H:%M'),int(edit_duration),edit_priority,edit_locked,edit_due)
                                    base = t['duration']-t.get('extra_minutes',0)
                                    item.update(id=t['id'],done=t['done'],cancelled=bool(cancelled),
                                                extra_minutes=max(0,int(edit_duration)-base))
                                    changed([item if x['id']==t['id'] else x for x in tasks])
                                except ValueError as e:
                                    st.error(str(e))
                    if st.checkbox('영구 삭제 확인', key='confirm'+t['id']):
                        if st.button('일정 삭제', key='del'+t['id'],width='stretch'):
                            ss.edit_id = None
                            changed([x for x in tasks if x['id']!=t['id']],'일정을 삭제했습니다.')

with right:
    st.subheader('AI 일정 재설계')
    st.caption(f'{provider} · '+ ('API 키 입력됨' if key else '왼쪽 상단 메뉴에서 API 키를 입력하세요'))
    with st.container(border=True):
        query = st.text_area('어떻게 일정을 바꾸고 싶으신가요?', key='query', height=124,
                             placeholder='점심을 오후 4시로 옮기고, 빈 시간에 운동 30분을 추가해줘.')
        st.caption('예: 고정된 회의를 유지하고 점심을 오후 1시로 옮겨줘.')
        if st.button('AI 미리보기 생성', type='primary', width='stretch'):
            ss.pending = None
            ss.trace = []
            ss.message = ''
            if not key or not query.strip():
                ss.message = 'API 키와 변경 요청을 입력하세요. 수동 일정 관리는 계속 사용할 수 있습니다.'
            else:
                try:
                    from openai import OpenAI
                    opts = client_options(provider, key, model, allow_paid)
                except ValueError as e:
                    ss.message = str(e)
                else:
                    try:
                        with st.spinner('일정 조회 · 충돌 검증 중'):
                            with OpenAI(**opts) as client:
                                reply, result, trace = run_agent(client, model.strip(), query, tasks, day, now.isoformat())
                        ss.message = reply
                        ss.trace = [f'AI 제공처: {provider} / {model.strip()}'] + trace
                        if result is not None:
                            ss.pending = (day, revision, result)
                    except Exception as e:
                        ss.message = error_message(e) + ' 기존 일정은 유지됩니다.'
    proposal = ss.get('pending')
    if proposal and proposal[:2] == (day,revision):
        st.subheader('변경 미리보기')
        after = proposal[2]
        byid = {t['id']:t for t in tasks}
        changes = []
        for t in after:
            old = byid.get(t['id'])
            if old is None or old['start'] != t['start']:
                changes.append({'일정':t['title'], '변경 전': f"{old['start']}–{endtime(old)}" if old else '신규',
                                '변경 후': f"{t['start']}–{endtime(t)}"})
        if changes:
            st.dataframe(changes, hide_index=True, width='stretch')
            st.caption(f'{len(changes)}개 변경 · 그 외 기존 일정 유지 · 아직 저장되지 않았습니다.')
        else:
            st.info('실제 시간 변경이 없는 미리보기입니다.')
        with st.expander('전체 변경 전 / 변경 후'):
            def display(items):
                return [{'시간':f"{x['start']}–{endtime(x)}", '일정':x['title'],
                         '고정':x['locked'], '완료':x['done'], '상태':'취소/이월 기록' if not is_active(x) else '활성'} for x in sorted(items,key=lambda t:t['start'])]
            st.caption('변경 전')
            st.dataframe(display(tasks), hide_index=True, width='stretch')
            st.caption('변경 후')
            st.dataframe(display(after), hide_index=True, width='stretch')
        a,b = st.columns([2,1])
        if a.button('승인 및 적용', type='primary', width='stretch'):
            changed(after, 'AI 일정 변경을 승인하고 저장했습니다.', preserve_trace=True)
        if b.button('미리보기 취소', width='stretch'):
            ss.pending = None
            ss.message = ''
            ss.trace = []
            ss.notice = ('info', '변경을 취소했습니다. 기존 일정은 유지됩니다.')
            st.rerun()
        if ss.message:
            with st.expander('AI 상세 응답'):
                st.write(ss.message)
    elif ss.message:
        st.markdown('**AI 응답**')
        st.write(ss.message)
        st.caption('검증된 변경 미리보기가 없으므로 일정은 수정되지 않았습니다.')
    if ss.trace:
        with st.expander('AI 도구 호출 로그'):
            st.code('\n'.join(ss.trace), language=None)
    with st.expander('개발용: 오프라인 도구 테스트 (AI 아님)'):
        st.caption('API 없이 일정 이동과 충돌 검증을 시험합니다.')
        candidates = [t for t in tasks if is_active(t) and not t['locked'] and not t['done']]
        if candidates:
            chosen = st.selectbox('이동할 일정', candidates, format_func=lambda x:x['title'])
            target = st.time_input('목표 시간', datetime.strptime('15:00','%H:%M').time(), key='target')
            if st.button('수동 도구 미리보기', width='stretch'):
                ss.pending = None
                try:
                    result = preview(tasks, [{'action':'move','id':chosen['id'],'preferred_start':target.strftime('%H:%M')}], '00:00', '23:59')
                    ss.pending = (day, revision, result)
                    ss.message = '오프라인 도구 검증 성공 (AI 호출 없음)'
                    ss.trace = ['preview_schedule: 성공 (수동)']
                except ValueError as e:
                    ss.message = str(e) + ' / 기존 일정 유지'
                    ss.trace = ['preview_schedule: 실패 (수동)']
                st.rerun()
        else:
            st.caption('이동 가능한 일정이 없습니다.')

st.divider()
st.caption('일정 자동 저장 · 로컬 PC 전용 · API 키는 세션 종료 시 다시 입력 · 캘린더 등록은 외부 화면에서 직접 저장')
