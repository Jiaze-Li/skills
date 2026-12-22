"""Estimate rendered text and equation sizes. slide_builder refuses what does not fit; audit_deck checks the same way."""
from functools import lru_cache
from pathlib import Path
import re

import tokens

M = '{http://schemas.openxmlformats.org/officeDocument/2006/math}'
_FONT_FILES = {
    'text': ['/System/Library/Fonts/Supplemental/Arial.ttf', '/Library/Fonts/Arial.ttf',
             '/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf'],
    'bold': ['/System/Library/Fonts/Supplemental/Arial Bold.ttf', '/Library/Fonts/Arial Bold.ttf',
             '/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf'],
    'math': ['/System/Library/Fonts/Supplemental/Times New Roman Italic.ttf',
             '/usr/share/fonts/truetype/liberation/LiberationSerif-Italic.ttf'],
}
_FALLBACK_EM = {'text': 0.55, 'bold': 0.6, 'math': 0.55}
_MATH_SCALE = 1.12            # Cambria Math runs wider than Times Italic
_SCRIPT = 0.72
LINE = 1.2                    # one Arial line, as a multiple of the font size


@lru_cache(None)
def _font(kind):
    try:
        from PIL import ImageFont
    except ImportError:
        return None
    for f in _FONT_FILES[kind]:
        if Path(f).is_file():
            return ImageFont.truetype(f, 200)
    return None


@lru_cache(4096)
def text_em(text, kind='text'):
    """Width of a string in em."""
    f = _font(kind)
    return f.getlength(text) / 200 if f else len(text) * _FALLBACK_EM[kind]


def omath_em(el):
    """Width of an OMML node in em of its base size."""
    tag = el.tag
    if tag == M + 't':
        t = el.text or ''
        return text_em(t, 'math') * _MATH_SCALE + 0.5 * len(re.findall(r'[=≈∝<>≤≥→~]', t)) + 0.35 * len(re.findall(r'[+−±×]', t))
    def part(name):
        p = el.find(M + name)
        return omath_em(p) if p is not None else 0.0
    if tag == M + 'f':
        return max(part('num'), part('den')) + 0.2
    if tag in (M + 'sSub', M + 'sSup', M + 'sSubSup'):
        return part('e') + _SCRIPT * max(part('sub'), part('sup'))
    if tag == M + 'nary':
        pr = el.find(M + 'naryPr/' + M + 'limLoc')
        lim = _SCRIPT * max(part('sub'), part('sup'))
        under = pr is None or pr.get(M + 'val', 'undOvr') == 'undOvr'
        return part('e') + (max(1.1, lim) if under else 0.8 + lim) + 0.1
    if tag == M + 'd':
        return sum(omath_em(e) for e in el.findall(M + 'e')) + 0.8
    if tag == M + 'rad':
        return part('e') + 0.9
    if tag == M + 'eqArr':
        return max((omath_em(e) for e in el.findall(M + 'e')), default=0.0)
    return sum(omath_em(c) for c in el)


def omath_height(el):
    """Height of an OMML node as a multiple of its font size."""
    tag = el.tag
    if tag == M + 't':
        return 1.3
    def part(name, default=1.0):
        p = el.find(M + name)
        return omath_height(p) if p is not None else default
    if tag == M + 'f':
        return 0.85 * part('num') + 0.85 * part('den') + 0.25
    if tag == M + 'nary':
        lim = el.find(M + 'naryPr/' + M + 'limLoc')
        loc = (lim.get(M + 'val') or lim.get('val')) if lim is not None else 'undOvr'
        return max(2.2, part('e', 1.3)) if loc == 'subSup' else max(3.0, part('e', 1.3) + 0.4)
    if tag in (M + 'sSub', M + 'sSup', M + 'sSubSup'):
        return part('e', 1.3) + 0.25
    if tag == M + 'eqArr':
        return sum(omath_height(e) + 0.2 for e in el.findall(M + 'e'))
    if tag == M + 'd':
        inner = max((omath_height(c) for c in el if c.tag != M + 'dPr'), default=1.3)
        return inner + 0.15 if inner > 1.6 else inner
    return max((omath_height(c) for c in el), default=1.3)


def wrap(atoms, width_em):
    """Greedy line breaking. atoms: (width_em, height_mult, is_space, text). Returns (line heights, widest atom)."""
    lines, w, h, pending, widest = [], 0.0, LINE, 0.0, max((a[0] for a in atoms if not a[2]), default=0.0)
    for aw, ah, space, _ in atoms:
        if space:
            pending += aw if w else 0
            continue
        if w and w + pending + aw > width_em:
            lines.append(h)
            w, h, pending = 0.0, LINE, 0.0
        w += pending + aw
        h, pending = max(h, ah), 0.0
    lines.append(h)
    return lines, widest


def cm(em, size_pt):
    return em * size_pt * tokens.EMU_PER_PT / tokens.EMU_PER_CM
