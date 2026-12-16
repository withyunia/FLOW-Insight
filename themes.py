"""Validated local theme preferences and contrast-aware palettes."""
import re

# Accent plus page background. Neutral surfaces are derived for readability.
PRESETS = {
    'sage': ('기본 · 세이지 그린', '#387466', '#F7F8F5'),
    'spring': ('봄', '#C15E83', '#FFF5F7'),
    'summer': ('여름', '#197DA5', '#EDF9FC'),
    'autumn': ('가을', '#A55F37', '#FAF2E7'),
    'winter': ('겨울', '#506EA0', '#F0F5FC'),
    'christmas': ('크리스마스', '#AD3045', '#EAF4EC'),
    'new_year': ('설날', '#AD3D32', '#FFF4E3'),
    'korea': ('대한민국', '#244FA2', '#FFF2F3'),
    'mid_autumn': ('미드어텀', '#A77832', '#FFF6E1'),
    'lavender': ('라벤더', '#7754A5', '#F7F2FC'),
    'dark': ('다크', '#88C9B1', '#162421'),
    'custom': ('직접 선택', '#387466', '#F7F8F5'),
}
DEFAULT_PREFS = {'preset':'sage', 'custom_accent':'#387466', 'custom_background':'#F7F8F5'}


def hex_color(value):
    if not isinstance(value,str) or not re.fullmatch(r'#[0-9A-Fa-f]{6}',value):
        raise ValueError('색상은 #RRGGBB 형식으로 입력하세요.')
    return value.upper()


def normalize(raw=None):
    if raw is None:
        return dict(DEFAULT_PREFS)
    if not isinstance(raw,dict) or raw.get('preset') not in PRESETS:
        raise ValueError('테마 정보가 잘못되었습니다.')
    return {
        'preset':raw['preset'],
        'custom_accent':hex_color(raw.get('custom_accent',DEFAULT_PREFS['custom_accent'])),
        'custom_background':hex_color(raw.get('custom_background',DEFAULT_PREFS['custom_background'])),
    }


def rgb(h):
    h = hex_color(h)
    return tuple(int(h[p:p+2],16) for p in (1,3,5))


def luminance(h):
    def linear(c):
        c = c/255
        return c/12.92 if c<=0.04045 else ((c+0.055)/1.055)**2.4
    r,g,b = map(linear,rgb(h))
    return .2126*r+.7152*g+.0722*b


def contrast(a,b):
    x,y = sorted((luminance(a),luminance(b)))
    return (y+.05)/(x+.05)


def mix(a,b,weight):
    return '#'+''.join(f'{round(x*(1-weight)+y*weight):02X}' for x,y in zip(rgb(a),rgb(b)))


def text_for(bg):
    for c in ('#202C29','#F7FAF9'):
        if contrast(c,bg)>=4.5:
            return c
    return max(('#000000','#FFFFFF'),key=lambda c:contrast(c,bg))


def readable(c,bg,ratio=4.5):
    if contrast(c,bg)>=ratio:
        return c
    target = max(('#000000','#FFFFFF'),key=lambda x:contrast(x,bg))
    for n in range(1,21):
        candidate=mix(c,target,n/20)
        if contrast(candidate,bg)>=ratio:
            return candidate
    return target


def palette(raw=None):
    p=normalize(raw)
    _, accent, bg=PRESETS[p['preset']]
    if p['preset']=='custom':
        accent,bg=p['custom_accent'],p['custom_background']
    txt=text_for(bg)
    dark=luminance(txt)>.5
    surface=mix(bg,'#FFFFFF',.075 if dark else .82)
    if contrast(txt,surface)<4.5:
        surface=mix(bg,'#000000' if dark else '#FFFFFF',.12)
    alt=mix(surface,accent,.065)
    due=mix(surface,accent,.21)
    muted=readable(mix(txt,surface,.32),surface)
    brand=readable(accent,bg)
    return {
        'background':bg,'accent':accent,'text':txt,
        'surface':surface,'surface-text':text_for(surface),'muted':muted,
        'page-muted':readable(mix(txt,bg,.32),bg),
        'sidebar':mix(bg,surface,.58),
        'input':surface,'alt':alt,'on-alt':text_for(alt),
        'due':due,'on-due':text_for(due),
        'done':mix(surface,accent,.09),'on-done':text_for(mix(surface,accent,.09)),
        'inactive':mix(surface,'#818A86',.12),'on-inactive':text_for(mix(surface,'#818A86',.12)),
        'border':mix(surface,text_for(surface),.22),
        'accent-ink':brand,'on-accent':text_for(accent),
        'focus':readable(accent,surface,3),
        'track':mix(surface,text_for(surface),.13),
        'progress':readable(accent,mix(surface,text_for(surface),.13),3),
        'star':readable('#B17B22' if not dark else '#F1C76C',surface),
        'time-base':'#9BA5A2' if not dark else '#B3BDBA',
        'time-extra':'#BD4E49' if not dark else '#FF736E',
    }


def css_variables(colors):
    return ':root {' + ''.join(f'--flow-{k}:{hex_color(v)};' for k,v in colors.items()) + '}'
