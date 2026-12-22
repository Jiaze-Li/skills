#!/usr/bin/env python3
"""The one way to put content on a slide: pick a style, write markup, place it on the grid.

    deck = Deck('SRC.pptx')                       # or a copy of template.pptx
    s = deck.new_slide('02 / OUR SYSTEM', 'Torque follows the $E_x$ field', after=7)
    s = deck.slide(8)                             # an existing slide, 1-based presentation order
    sid = s.text('The field $E_x$ drives **orbital** current', x, y, w, style='body')
    sid = s.text('$\\\\sigma_{xy}=\\\\frac{e^2}{\\\\hbar}$', x, y, w, style='equation', align='ctr')
    sid, box = s.picture('fig.png', x, y, w, h)   # largest size that fits, aspect kept
    s.key('One message')   s.source('Li et al., ...')   # fixed places on every slide
    s.arrow(x1, y1, x2, y2, role='callout', color='orange', dashed=False)
    s.rect(x, y, w, h, fill='tint_blue')   s.rule(x, y, w)
    s.height('markup', w, style)                  # height it will need, for stacking
    s.animate(ab.Sequence().click(ab.wipe(sid)))  # animation_builder
    deck.save('DST.pptx')

All coordinates are cm on the 33.87 x 19.05 slide; tokens.py holds the grid. Styles: tokens.STYLES.
There is no size argument: text that does not fit raises FitError, so shorten it, widen its box or
split the slide. Markup and the typed-math check: mathtext.py. Ready arrangements: layouts.py.
"""
import copy
import re

from lxml import etree
from pptx import Presentation

import animation_builder as ab
import equation_builder as eb
import mathtext
import measure
import tokens

A = '{%s}' % eb.NS_A
P = '{%s}' % eb.NS_P
M = '{%s}' % eb.NS_M
A14 = '{%s}' % eb.NS_A14
MC = '{%s}' % eb.NS_MC


class FitError(ValueError):
    pass


def emu(cm):
    return int(round(cm * tokens.EMU_PER_CM))


def _hex(color):
    if color not in tokens.COLORS:
        raise ValueError(f'unknown colour {color!r}; choose from {sorted(tokens.COLORS)}')
    return tokens.COLORS[color]


def _style(name):
    if name not in tokens.STYLES:
        raise ValueError(f'unknown style {name!r}; choose from {sorted(tokens.STYLES)}')
    return tokens.STYLES[name]


def _rpr(parent, tag, size, color, bold=False, italic=False, baseline=0, font='Arial'):
    rp = etree.SubElement(parent, A + tag, lang='en-US', sz=str(int(size * 100)))
    if bold:
        rp.set('b', '1')
    if italic:
        rp.set('i', '1')
    if baseline:
        rp.set('baseline', str(baseline))
    rp.set('dirty', '0')
    etree.SubElement(etree.SubElement(rp, A + 'solidFill'), A + 'srgbClr', val=color)
    for t in ('latin', 'ea', 'cs'):
        etree.SubElement(rp, A + t, typeface=font)
    return rp


def _run(p, text, size, color, **kw):
    r = etree.SubElement(p, A + 'r')
    _rpr(r, 'rPr', size, color, **kw)
    etree.SubElement(r, A + 't').text = text


def _omath(nodes, size, color, bold):
    el = eb.build_omath(*nodes, size_pt=size, color=color)
    el = etree.fromstring(eb.ET.tostring(el))
    if bold:                                   # equations inside bold text match its weight
        for r in el.iter(M + 'r'):
            pr = r.find(M + 'rPr')
            if pr is None:
                pr = etree.Element(M + 'rPr')
                r.insert(0, pr)
            sty = pr.find(M + 'sty')
            if sty is None:
                sty = etree.SubElement(pr, M + 'sty')
            sty.set(M + 'val', {'p': 'b', 'b': 'b'}.get(sty.get(M + 'val'), 'bi'))
            r.find(A + 'rPr').set('b', '1')
    return el


def _flat(el, level=0):
    """(text, italic, baseline) runs that imitate an equation where OMML is not drawn (Quick Look, phones)."""
    tag = el.tag
    if tag == M + 'r':
        sty = el.find(M + 'rPr/' + M + 'sty')
        text = re.sub(r'^\s*([=≈∝±≤≥→~])\s*$', r' \1 ', ''.join(t.text or '' for t in el.iter(M + 't')))
        return [(text, sty is None or sty.get(M + 'val') in ('i', 'bi'), level)]
    kid = lambda n: [x for c in el.findall(M + n) for g in c for x in _flat(g, level)]
    scr = lambda n, b: [(t, i, level or b) for t, i, _ in kid(n)]
    lit = lambda t: [(t, False, level)]
    if tag == M + 'f':
        num, den = kid('num'), kid('den')
        wrap = lambda q: lit('(') + q + lit(')') if len(q) > 2 else q
        return wrap(num) + lit('/') + wrap(den)
    if tag == M + 'nary':
        ch = el.find(M + 'naryPr/' + M + 'chr')
        return lit(ch.get(M + 'val') if ch is not None else '∫') + scr('sub', -25000) + scr('sup', 30000) + kid('e')
    if tag in (M + 'sSub', M + 'sSup', M + 'sSubSup'):
        return kid('e') + scr('sub', -25000) + scr('sup', 30000)
    if tag == M + 'd':
        g = lambda n, d: (lambda c: c.get(M + 'val') if c is not None else d)(el.find(M + 'dPr/' + M + n))
        return lit(g('begChr', '(')) + kid('e') + lit(g('endChr', ')'))
    if tag == M + 'rad':
        return lit('√') + kid('e')
    if tag == M + 'acc':
        ch = el.find(M + 'accPr/' + M + 'chr')
        return kid('e') + lit(ch.get(M + 'val') if ch is not None else '\u0302')
    if tag.endswith('Pr'):
        return []
    return [x for c in el for x in _flat(c, level)]


def _atoms(segs, size, color, bold):
    out = []
    for kind, val, b, _ in segs:
        if kind == 'text':
            for w in re.findall(r'\s+|\S+', val):
                out.append((measure.text_em(w, 'bold' if b or bold else 'text'), measure.LINE, w.isspace(), w))
        else:
            om = _omath(val, size, color, False)
            out.append((measure.omath_em(om), measure.omath_height(om), False, 'equation'))
    # text glued to an equation (no space between) wraps with it
    merged = []
    for a in out:
        if merged and not a[2] and not merged[-1][2]:
            p = merged[-1]
            merged[-1] = (p[0] + a[0], max(p[1], a[1]), False, p[3] + a[3])
        else:
            merged.append(a)
    return merged


def _measure(paragraphs, w, style):
    size, bold, color = _style(style)
    total = 0.0
    for segs in paragraphs:
        lines, widest = measure.wrap(_atoms(segs, size, '000000', bold), w / measure.cm(1, size))
        if measure.cm(widest, size) > w:
            raise FitError(f'needs {measure.cm(widest, size):.1f} cm for one unbreakable part, box is {w:.1f} cm wide')
        total += sum(measure.cm(h * tokens.LINE_SPACING, size) for h in lines)
    return total


def _fill(body, paragraphs, style, align):
    """Write paragraphs into a p:txBody. Returns True if they contain equations."""
    size, bold, cname = _style(style)
    has_math = False
    for old in body.findall(A + 'p'):
        body.remove(old)
    for segs in paragraphs:
        p = etree.SubElement(body, A + 'p')
        ppr = etree.SubElement(p, A + 'pPr')
        if align:
            ppr.set('algn', align)
        etree.SubElement(etree.SubElement(ppr, A + 'lnSpc'), A + 'spcPct', val=str(int(tokens.LINE_SPACING * 100000)))
        alone = len(segs) == 1 and segs[0][0] == 'math'
        for kind, val, b, col in segs:
            color = _hex(col or cname)
            if kind == 'text':
                _run(p, val, size, color, bold=bold or b)
                continue
            has_math = True
            holder = etree.SubElement(p, A14 + 'm', nsmap={'a14': eb.NS_A14})
            if alone:                          # display form; inline equations are a bare m:oMath, as PowerPoint saves them
                holder = etree.SubElement(holder, M + 'oMathPara', nsmap={'m': eb.NS_M})
                pr = etree.SubElement(holder, M + 'oMathParaPr')
                etree.SubElement(pr, M + 'jc').set(M + 'val', {'ctr': 'center', 'r': 'right'}.get(align, 'left'))
            holder.append(_omath(val, size, color, bold or b))
        _rpr(p, 'endParaRPr', size, _hex(cname))
    return has_math


def _with_fallback(sp):
    """Wrap a shape with equations in mc:AlternateContent; the fallback shows them as formatted text."""
    ac = etree.Element(MC + 'AlternateContent', nsmap={'mc': eb.NS_MC})
    etree.SubElement(ac, MC + 'Choice', nsmap={'a14': eb.NS_A14}, Requires='a14').append(sp)
    fb = copy.deepcopy(sp)
    for holder in list(fb.iter(A14 + 'm')):
        p, runs = holder.getparent(), etree.Element(A + 'p')
        for om in holder.iter(M + 'oMath'):
            rp = om.find('.//' + A + 'rPr')
            for t, italic, base in _flat(om):
                # Quick Look ignores the baseline shift, so scripts are also set smaller
                _run(runs, t, int(rp.get('sz')) / 100 * (0.7 if base else 1), rp.find('.//' + A + 'srgbClr').get('val'),
                     bold=rp.get('b') == '1', italic=italic, baseline=base)
        at = p.index(holder)
        p.remove(holder)
        for k, r in enumerate(list(runs)):
            p.insert(at + k, r)
    etree.SubElement(ac, MC + 'Fallback').append(fb)
    return ac


class Slide:
    def __init__(self, slide):
        self._slide, self.root = slide, slide._element

    # -- low level
    def _next_id(self):
        return eb.next_shape_id(self.root)

    def _add(self, el):
        eb.insert_shape(self.root, el)

    def _sp(self, name, x, y, w, h, text=False):
        sid = self._next_id()
        sp = etree.Element(P + 'sp', nsmap={'p': eb.NS_P, 'a': eb.NS_A})
        nv = etree.SubElement(sp, P + 'nvSpPr')
        etree.SubElement(nv, P + 'cNvPr', id=str(sid), name=name)
        c = etree.SubElement(nv, P + 'cNvSpPr')
        etree.SubElement(nv, P + 'nvPr')
        pr = etree.SubElement(sp, P + 'spPr')
        xf = etree.SubElement(pr, A + 'xfrm')
        etree.SubElement(xf, A + 'off', x=str(emu(x)), y=str(emu(y)))
        etree.SubElement(xf, A + 'ext', cx=str(emu(w)), cy=str(emu(h)))
        etree.SubElement(etree.SubElement(pr, A + 'prstGeom', prst='rect'), A + 'avLst')
        if text:
            c.set('txBox', '1')
        return sp, pr, sid

    # -- text
    def height(self, markup, w, style='body'):
        return _measure(mathtext.parse_markup(markup), w, style)

    def text(self, markup, x, y, w, h=None, style='body', align='l', anchor='t', name=None):
        """Add text (words, equations or both). h=None takes the height it needs. Returns the shape id."""
        if style in ('title', 'tag'):
            raise ValueError('use title() / tag(): they fill the template placeholders')
        paragraphs = mathtext.parse_markup(markup)
        try:
            need = _measure(paragraphs, w, style)
        except FitError as e:
            raise FitError(f'{markup!r}: {e}') from None
        if h is None:
            h = need
        elif need > h + 0.05:
            raise FitError(f'{markup!r} needs {need:.1f} cm at {_style(style)[0]:g} pt ({style}), box is {h:.1f} cm high: '
                           'shorten it, enlarge the box or split the slide')
        if x < 0 or x + w > tokens.SLIDE_W / tokens.EMU_PER_CM or y < 0 or y + h > tokens.FOOTER_Y / tokens.EMU_PER_CM + 0.01:
            raise FitError(f'{markup!r} leaves the slide or enters the footer')
        sp, pr, sid = self._sp(name or style.capitalize(), x, y, w, h, text=True)
        etree.SubElement(pr, A + 'noFill')
        body = etree.SubElement(sp, P + 'txBody')
        etree.SubElement(body, A + 'bodyPr', wrap='square', lIns='0', tIns='0', rIns='0', bIns='0', anchor=anchor)
        etree.SubElement(body, A + 'lstStyle')
        self._add(_with_fallback(sp) if _fill(body, paragraphs, style, align) else sp)
        return sid

    def _placeholder(self, idx, markup, style):
        for sp in self.root.iter(P + 'sp'):
            ph = sp.find('./' + P + 'nvSpPr/' + P + 'nvPr/' + P + 'ph')
            if ph is not None and (ph.get('idx', '0') == str(idx)):
                break
        else:
            raise ValueError(f'this slide has no {style} placeholder; use a template layout')
        paragraphs = mathtext.parse_markup(markup)
        width = {'title': tokens.WIDTH, 'tag': 16.0}[style]
        size, bold, _ = _style(style)
        em = sum(a[0] for segs in paragraphs for a in _atoms(segs, size, '000000', bold))
        if len(paragraphs) > 1 or measure.cm(em, size) > width:
            raise FitError(f'{style} {markup!r} must fit on one line')
        if any(a.tag == MC + 'AlternateContent' for a in sp.iterancestors()):
            raise ValueError(f'this {style} already contains an equation; edit it by hand')
        parent, at = sp.getparent(), sp.getparent().index(sp)
        if _fill(sp.find(P + 'txBody'), paragraphs, style, None):
            parent.insert(at, _with_fallback(sp))
        return int(sp.find('.//' + P + 'cNvPr').get('id'))

    def title(self, markup):
        return self._placeholder(0, markup, 'title')

    def tag(self, markup):
        return self._placeholder(13, markup, 'tag')

    def key(self, markup):
        """The slide's one message: always the same place, bar and colour. Returns [bar id, text id]."""
        w = tokens.WIDTH - 0.6
        h = self.height(markup, w, 'key')
        if h > tokens.KEY_H:
            raise FitError(f'key sentence {markup!r} takes more than two lines')
        y = tokens.KEY_Y + (tokens.KEY_H - h) / 2
        return [self.rect(tokens.LEFT, y, 0.15, h, 'orange', name='Key bar'),
                self.text(markup, tokens.LEFT + 0.6, y, w, h, 'key', anchor='ctr')]

    def source(self, markup):
        return self.text(markup, tokens.LEFT, tokens.SOURCE_Y, tokens.WIDTH, tokens.SOURCE_H, 'note', name='Source')

    # -- shapes and pictures
    def rect(self, x, y, w, h, fill='tint_blue', name='Rect'):
        sp, pr, sid = self._sp(name, x, y, w, h)
        etree.SubElement(etree.SubElement(pr, A + 'solidFill'), A + 'srgbClr', val=_hex(fill))
        etree.SubElement(etree.SubElement(pr, A + 'ln'), A + 'noFill')
        body = etree.SubElement(sp, P + 'txBody')
        etree.SubElement(body, A + 'bodyPr')
        etree.SubElement(body, A + 'lstStyle')
        etree.SubElement(etree.SubElement(body, A + 'p'), A + 'endParaRPr', lang='en-US')
        self._add(sp)
        return sid

    def rule(self, x, y, w):
        return self.rect(x, y, w, 0.04, 'rule', name='Rule')

    def arrow(self, x1, y1, x2, y2, role='callout', color='orange', dashed=False, name='Arrow'):
        if role not in tokens.ARROW_WIDTH_PT:
            raise ValueError(f'unknown arrow role {role!r}; choose from {sorted(tokens.ARROW_WIDTH_PT)}')
        sid = self._next_id()
        cx = etree.Element(P + 'cxnSp', nsmap={'p': eb.NS_P, 'a': eb.NS_A})
        nv = etree.SubElement(cx, P + 'nvCxnSpPr')
        etree.SubElement(nv, P + 'cNvPr', id=str(sid), name=name)
        etree.SubElement(nv, P + 'cNvCxnSpPr')
        etree.SubElement(nv, P + 'nvPr')
        pr = etree.SubElement(cx, P + 'spPr')
        xf = etree.SubElement(pr, A + 'xfrm')
        if x2 < x1:
            xf.set('flipH', '1')
        if y2 < y1:
            xf.set('flipV', '1')
        etree.SubElement(xf, A + 'off', x=str(emu(min(x1, x2))), y=str(emu(min(y1, y2))))
        etree.SubElement(xf, A + 'ext', cx=str(emu(abs(x2 - x1))), cy=str(emu(abs(y2 - y1))))
        etree.SubElement(etree.SubElement(pr, A + 'prstGeom', prst='straightConnector1'), A + 'avLst')
        ln = etree.SubElement(pr, A + 'ln', w=str(int(tokens.ARROW_WIDTH_PT[role] * tokens.EMU_PER_PT)))
        etree.SubElement(etree.SubElement(ln, A + 'solidFill'), A + 'srgbClr', val=_hex(color))
        if dashed:
            etree.SubElement(ln, A + 'prstDash', val='dash')
        etree.SubElement(ln, A + 'tailEnd', type='triangle', w='med', len='med')
        self._add(cx)
        return sid

    def picture(self, path, x, y, w, h, align='l', anchor='t', name=None):
        """Place an image as large as the box allows. Returns (shape id, (x, y, w, h) actually used)."""
        sid = self._next_id()
        pic = self._slide.shapes.add_picture(str(path), 0, 0)
        k = min(emu(w) / pic.width, emu(h) / pic.height)
        pw, ph = pic.width * k / tokens.EMU_PER_CM, pic.height * k / tokens.EMU_PER_CM
        px = x + {'l': 0, 'ctr': (w - pw) / 2, 'r': w - pw}[align]
        py = y + {'t': 0, 'ctr': (h - ph) / 2, 'b': h - ph}[anchor]
        pic.left, pic.top, pic.width, pic.height = emu(px), emu(py), emu(pw), emu(ph)
        pic._element.find('.//' + P + 'cNvPr').set('id', str(sid))
        if name:
            pic.name = name
        return sid, (px, py, pw, ph)

    def animate(self, seq, replace=False):
        """Set the click animation (animation_builder.Sequence)."""
        new = etree.fromstring(ab.set_timing(etree.tostring(self.root), seq, replace=replace)).find(P + 'timing')
        old = self.root.find(P + 'timing')
        if old is not None:
            self.root.replace(old, new)
            return
        after = [c for c in self.root if c.tag in (P + 'cSld', P + 'clrMapOvr', P + 'transition')
                 or c.tag == MC + 'AlternateContent']
        after[-1].addnext(new)


class Deck:
    def __init__(self, path):
        self.prs = Presentation(str(path))

    def slide(self, number):
        n = len(self.prs.slides)
        if not 1 <= number <= n:
            raise ValueError(f'no slide {number}: the deck has {n} slides')
        return Slide(self.prs.slides[number - 1])

    def new_slide(self, tag, title, after=None):
        """Add a content slide ("Title Only" layout) at the end or after slide ``after``."""
        layout = next((l for m in self.prs.slide_masters for l in m.slide_layouts if l.name == 'Title Only'), None)
        if layout is None:
            raise ValueError('the deck has no "Title Only" layout; start from template.pptx')
        s = Slide(self.prs.slides.add_slide(layout))
        s.tag(tag)
        s.title(title)
        if after is not None:
            ids = self.prs.slides._sldIdLst
            el = ids[-1]
            ids.remove(el)
            ids.insert(after, el)
        return s

    def save(self, path):
        self.prs.save(str(path))


if __name__ == '__main__':
    print(__doc__.strip())
