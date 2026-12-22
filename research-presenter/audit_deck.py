#!/usr/bin/env python3
"""Audit a talk deck against the research-presenter format rules (read-only).

usage: python3 audit_deck.py DECK.pptx [slide numbers...]

Prints per slide: tag size, title size/length, effective text size (explicit, or inherited
from the shape, layout, master or deck defaults) under 12 pt outside the footer (12-19 pt
is a note only), grey text, fonts other than Arial / Cambria Math (theme fonts resolved),
shapes touching the slide edge, duplicate shape ids, the animation summary (clicks, effects
whose target does not exist, text targets without their p:bldP entry, wipes whose
filter contradicts their direction) and, as notes, rows
or columns of three or more similar pictures/cards with unequal sizes or gaps.
Deck-wide: scientific notation and recognizable citation formatting (not source accuracy). Exit code 1 if any problem is found.
Nothing is written. Standard values live in the constants below; change them
when Jack changes the standard (and update format.md).
"""
import posixpath
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

_SKILL_DIR = str(Path(__file__).resolve().parent)
if _SKILL_DIR not in sys.path:
    sys.path.insert(0, _SKILL_DIR)
import tokens  # noqa: E402

TAG_SZ, TITLE_SZ, MIN_BODY_SZ = tokens.TAG_SZ, tokens.TITLE_SZ, tokens.MIN_BODY_SZ
MIN_NOTE_SZ, MAX_REMARK_SZ = tokens.MIN_NOTE_SZ, tokens.MAX_REMARK_SZ
MIN_IMG_HARD_PT, MIN_IMG_NOTE_PT = tokens.MIN_IMG_HARD_PT, tokens.MIN_IMG_NOTE_PT
MIN_ARROW_W_EMU = tokens.MIN_ARROW_W_EMU
SLIDE_W, EDGE = tokens.SLIDE_W, tokens.EDGE
SKIPPABLE_CHECKS = ('image-ocr', 'spacing')
FOOTER_Y = tokens.FOOTER_Y
TITLE_MAX_CHARS = tokens.TITLE_MAX_CHARS
FONTS_OK = {'Arial', 'Cambria Math'}
SERIES_SIZE_TOL, SERIES_GAP_TOL = 0.03, 60000
WIPE_FILTER = {'1': 'wipe(up)', '2': 'wipe(right)', '4': 'wipe(down)', '8': 'wipe(left)'}   # as PowerPoint saves Wipe From Top/Right/Bottom/Left              # series items: relative size spread, gap spread (EMU)
MATH_CHARS = set('∫∑∂∇∝∞ΩΣΔℏħ𝜴𝑓𝒌𝑬𝒋𝒗θσλτ')   # math symbols typed as plain text = wrong, must be native equations
TYPED_SUB_RE = re.compile(
    r'(?<![A-Za-z0-9_/])[A-Za-zα-ωΑ-Ω]_[A-Za-z0-9]+(?![A-Za-z0-9_/])'
    r'|(?<![A-Za-z0-9_.])(?:t2g|eg|EF|pz|px\+y)(?![A-Za-z0-9_.])'
)

A = '{http://schemas.openxmlformats.org/drawingml/2006/main}'
P = '{http://schemas.openxmlformats.org/presentationml/2006/main}'
MC = '{http://schemas.openxmlformats.org/markup-compatibility/2006}'


def shapes(root):
    """Yield (element, id, name, in_group) for every sp/pic/grpSp, skipping mc:Fallback copies."""
    def walk(node, nested):
        for ch in node:
            if ch.tag == MC + 'Fallback':
                continue
            if ch.tag in (P + 'sp', P + 'pic', P + 'grpSp', P + 'cxnSp'):
                nv = ch.find('.//' + P + 'cNvPr')
                yield ch, nv.get('id'), nv.get('name'), nested
                if ch.tag == P + 'grpSp':
                    yield from walk(ch, True)    # group children use group-local coordinates
                    continue
            yield from walk(ch, nested)
    yield from walk(root, False)


def xfrm(el):
    x = el.find('.//' + A + 'xfrm')
    if x is None:
        return None
    off, ext = x.find(A + 'off'), x.find(A + 'ext')
    if off is None or ext is None:
        return None
    return int(off.get('x')), int(off.get('y')), int(ext.get('cx')), int(ext.get('cy'))


def _latin(rp):
    lat = rp.find(A + 'latin') if rp is not None else None
    return lat.get('typeface') if lat is not None else None


def runs(el):
    """(text, rPr, paragraph level) for each text run of the shape itself, including runs inside
    equations; a group's children are separate shapes and are not included."""
    out = []
    if el.tag == P + 'grpSp':
        return out
    for par in el.iter(A + 'p'):
        ppr = par.find(A + 'pPr')
        lvl = int(ppr.get('lvl', 0)) if ppr is not None else 0
        for r in par.iter():
            if r.tag == A + 'r':
                t = r.find(A + 't')
                out.append(((t.text or '') if t is not None else '', r.find(A + 'rPr'), lvl))
            elif r.tag == M_NS + 'r':
                t = [c for c in r if c.tag == M_NS + 't']
                out.append(((t[0].text or '') if t else '', r.find(A + 'rPr'), lvl))
    return out


M_NS = '{http://schemas.openxmlformats.org/officeDocument/2006/math}'


def mtext(el):
    return ''.join(t.text or '' for t in el.iter(M_NS + 't')).strip()


IDX = set('𝑎𝑏𝑐𝑑𝑒𝑖𝑗𝑘𝑙𝑚𝑛𝑝𝑞𝑟𝑠𝑡𝑥𝑦𝑧')                      # index letters (math italic)
BASES = set('𝜕𝑓𝑄𝜴𝜎𝐸𝒋𝑬𝑸𝒌𝑘𝑉𝑗')                          # symbols that carry indices


def eq_checks(root, n):
    """Native equations: every index must be a subscript, one colour per equation, scripts the colour of their base."""
    out = []
    hidden = {id(e) for fb in root.iter(MC + 'Fallback') for e in fb.iter()}
    def col(el):
        c = el.find('.//' + A + 'srgbClr')
        return c.get('val') if c is not None else None
    for om in root.iter(M_NS + 'oMath'):
        if id(om) in hidden:
            continue
        label = mtext(om)[:28]
        # (1) index typed on the baseline next to its symbol:  ∂ a ∂ b  or a single run like f0n
        for parent in om.iter():
            kids = [c for c in parent if c.tag == M_NS + 'r']
            for k1, k2, k3 in zip(kids, kids[1:], kids[2:]):
                t1, t2, t3 = mtext(k1), mtext(k2), mtext(k3)
                if t1 == '𝜕' and len(t2) == 1 and t2 in IDX and t3 and t3[0] in BASES:
                    out.append('equation %r: index %r sits on the baseline after %r, make it a subscript (sSub)' % (label, t2, t1))
        for r in om.iter(M_NS + 'r'):
            t = mtext(r)
            if len(t) >= 2 and t[0] in BASES and all(ch in IDX or ch.isdigit() for ch in t[1:]) and r.find(M_NS + 'rPr/' + M_NS + 'sty') is None:
                out.append('equation %r: %r packs an index into the symbol run, make the index a subscript' % (label, t))
        # (2) a script has a different colour than its base
        for tag in ('sSub', 'sSup', 'sSubSup'):
            for st in om.iter(M_NS + tag):
                e = st.find(M_NS + 'e'); cb = col(e) if e is not None else None
                for part in ('sub', 'sup'):
                    sc = st.find(M_NS + part)
                    if sc is not None and cb and col(sc) and col(sc) != cb:
                        out.append('equation %r: %s %r is #%s but its base is #%s (one colour per symbol)' % (label, part, mtext(sc), col(sc), cb))
    return out


R_ID = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id'


def slide_parts(z):
    """Slide part names in presentation order, so that slide N is what PowerPoint shows as N.
    The file names (slideK.xml) need not follow that order."""
    rels = ET.fromstring(z.read('ppt/_rels/presentation.xml.rels'))
    targets = {r.get('Id'): r.get('Target') for r in rels}
    pres = ET.fromstring(z.read('ppt/presentation.xml'))
    out = []
    for s in pres.iter(P + 'sldId'):
        t = targets[s.get(R_ID)]
        out.append(t.lstrip('/') if t.startswith('/') else posixpath.normpath('ppt/' + t))
    return out


def _rel_target(z, part, rel_type):
    """Target part of the first relationship of ``rel_type`` (e.g. 'slideLayout') of ``part``."""
    d, f = posixpath.split(part)
    try:
        rels = ET.fromstring(z.read(posixpath.join(d, '_rels', f + '.rels')))
    except KeyError:
        return None
    for r in rels:
        if r.get('Type', '').endswith('/' + rel_type):
            t = r.get('Target')
            return t.lstrip('/') if t.startswith('/') else posixpath.normpath(posixpath.join(d, t))
    return None


def _read(z, part):
    try:
        return ET.fromstring(z.read(part)) if part else None
    except (KeyError, ET.ParseError):
        return None


def _ph(el):
    ph = el.find('./' + P + 'nvSpPr/' + P + 'nvPr/' + P + 'ph')
    if ph is None:
        return None
    return ph.get('type', 'body'), ph.get('idx')


TITLE_PH, FOOTER_PH = {'title', 'ctrTitle'}, {'dt', 'ftr', 'sldNum'}


class Inherit:
    """What a slide shape inherits from its layout, master, theme and the deck defaults."""

    def __init__(self, z, part):
        self.layout = _read(z, _rel_target(z, part, 'slideLayout'))
        master_part = _rel_target(z, _rel_target(z, part, 'slideLayout') or '', 'slideMaster')
        self.master = _read(z, master_part)
        theme = _read(z, _rel_target(z, master_part, 'theme')) if master_part else None
        pres = _read(z, 'ppt/presentation.xml')
        self.fonts, self.scheme = {}, {'dk1': '000000', 'lt1': 'FFFFFF'}
        self.obj_default = []
        if theme is not None:
            for kind, key in (('majorFont', '+mj-lt'), ('minorFont', '+mn-lt')):
                lat = theme.find('.//' + A + kind + '/' + A + 'latin')
                if lat is not None:
                    self.fonts[key] = lat.get('typeface')
            for name in ('dk1', 'lt1'):
                c = theme.find('.//' + A + 'clrScheme/' + A + name)
                if c is not None and len(c):
                    self.scheme[name] = c[0].get('lastClr') or c[0].get('val') or self.scheme[name]
            txdef = theme.find('.//' + A + 'objectDefaults/' + A + 'txDef/' + A + 'lstStyle')
            if txdef is not None:
                self.obj_default.append(txdef)
        if pres is not None and pres.find(P + 'defaultTextStyle') is not None:
            self.obj_default.append(pres.find(P + 'defaultTextStyle'))

    @staticmethod
    def _match(tree, key, by_type_only=False):
        if tree is None or key is None:
            return None
        typ, idx = key
        cands = [(sp, _ph(sp)) for sp in tree.iter(P + 'sp') if _ph(sp)]
        if idx is not None and not by_type_only:
            for sp, k in cands:
                if k[1] == idx:
                    return sp
        mtyp = 'title' if typ in TITLE_PH else ('body' if typ in ('body', 'obj', 'subTitle') else typ)
        for sp, k in cands:
            ktyp = 'title' if k[0] in TITLE_PH else ('body' if k[0] in ('body', 'obj', 'subTitle') else k[0])
            if ktyp == mtyp:
                return sp
        return None

    def chain(self, el):
        """lstStyle-like elements to search in order, after the run itself."""
        out = []
        own = el.find('./' + P + 'txBody/' + A + 'lstStyle')
        if own is not None:
            out.append(own)
        key = _ph(el)
        if key is None:
            return out + self.obj_default
        lay = self._match(self.layout, key)
        mas = self._match(self.master, _ph(lay) if lay is not None else key, by_type_only=True)
        for sp in (lay, mas):
            ls = sp.find('./' + P + 'txBody/' + A + 'lstStyle') if sp is not None else None
            if ls is not None:
                out.append(ls)
        if self.master is not None:
            style = 'titleStyle' if key[0] in TITLE_PH else 'bodyStyle' if key[0] in ('body', 'obj', 'subTitle') else 'otherStyle'
            ts = self.master.find('./' + P + 'txStyles/' + P + style)
            if ts is not None:
                out.append(ts)
        return out

    def xfrm(self, el):
        box = xfrm(el)
        key = _ph(el)
        if box is None and key is not None:
            lay = self._match(self.layout, key)
            box = xfrm(lay) if lay is not None else None
            if box is None:
                mas = self._match(self.master, _ph(lay) if lay is not None else key, by_type_only=True)
                box = xfrm(mas) if mas is not None else None
        return box

    def prop(self, chain, rpr, lvl, what):
        """Effective size ('sz', int) or fill ('fill', solidFill element) of a run."""
        def get(rp):
            if rp is None:
                return None
            if what == 'sz':
                return int(rp.get('sz')) if rp.get('sz') else None
            return rp.find(A + 'solidFill')
        v = get(rpr)
        if v is not None:
            return v
        for ls in chain:
            lp = ls.find(A + 'lvl%dpPr' % (lvl + 1))
            v = get(lp.find(A + 'defRPr') if lp is not None else None)
            if v is not None:
                return v
        return 1800 if what == 'sz' else None

    def font(self, typeface):
        return self.fonts.get(typeface, typeface)

    def grey(self, fill):
        """'#RRGGBB' if a solidFill is a visible grey (not near-black/white), else None."""
        if fill is None or not len(fill):
            return None
        c = fill[0]
        if c.tag == A + 'srgbClr':
            rgb = [int(c.get('val', '000000')[i:i + 2], 16) for i in (0, 2, 4)]
        elif c.tag == A + 'schemeClr' and c.get('val') in ('tx1', 'dk1', 'bg1', 'lt1'):
            base = self.scheme['dk1' if c.get('val') in ('tx1', 'dk1') else 'lt1']
            rgb = [int(base[i:i + 2], 16) for i in (0, 2, 4)]
        else:
            return None
        for m in c:
            v = int(m.get('val', '100000')) / 100000
            name = m.tag.split('}')[1]
            if name == 'lumMod':
                rgb = [x * v for x in rgb]
            elif name == 'lumOff':
                rgb = [x + 255 * v for x in rgb]
            elif name == 'tint':
                rgb = [255 - (255 - x) * v for x in rgb]
            elif name == 'shade':
                rgb = [x * v for x in rgb]
        rgb = [min(255, max(0, round(x))) for x in rgb]
        if max(rgb) - min(rgb) <= 16 and 48 <= sum(rgb) / 3 <= 230:
            return '#%02X%02X%02X' % tuple(rgb)
        return None


def series_notes(items):
    """items: (kind, name, x, y, w, h) of top-level pictures / filled cards. A series is >= 3
    items of the same kind and nearly the same size (within 10%) lined up in a row or column
    with gaps smaller than half an item; it should have equal sizes and equal gaps."""
    notes = []
    for kind in ('pic', 'card'):
        group = [i for i in items if i[0] == kind]
        label = 'picture' if kind == 'pic' else 'card'
        for axis, pos, ext, cross, cext in (('row', 2, 4, 3, 5), ('column', 3, 5, 2, 4)):
            used = set()
            for a in group:
                if a in used:
                    continue
                line = sorted((b for b in group if b not in used and abs(b[cross] - a[cross]) <= 0.25 * a[cext]
                               and 0.9 <= b[4] / a[4] <= 1.1 and 0.9 <= b[5] / a[5] <= 1.1), key=lambda b: b[pos])
                used.update(line)
                runs_, cur = [], line[:1]
                for b, c in zip(line, line[1:]):    # a wide gap separates two series
                    if c[pos] - (b[pos] + b[ext]) > 0.5 * b[ext]:
                        runs_.append(cur)
                        cur = []
                    cur.append(c)
                runs_.append(cur)
                for run in runs_:
                    if len(run) < 3:
                        continue
                    names = ', '.join(repr(b[1]) for b in run)
                    ws, hs = [b[4] for b in run], [b[5] for b in run]
                    if max(ws) / min(ws) - 1 > SERIES_SIZE_TOL or max(hs) / min(hs) - 1 > SERIES_SIZE_TOL:
                        notes.append('note: %s of %d %ss with unequal sizes (%s): equal sizes unless the difference means something'
                                     % (axis, len(run), label, names))
                    gaps = [c[pos] - (b[pos] + b[ext]) for b, c in zip(run, run[1:])]
                    if max(gaps) - min(gaps) > SERIES_GAP_TOL:
                        notes.append('note: %s of %d %ss with unequal gaps (%s; gaps %s cm): check visible edges, transparent margins may differ'
                                     % (axis, len(run), label, names, '/'.join('%.2f' % (g / 360000) for g in gaps)))
    return notes


def audit(z, n, part, skip=()):
    problems, info = [], []
    raw = z.read(part)
    try:
        root = ET.fromstring(raw)
    except ET.ParseError as e:                     # invalid XML makes PowerPoint show the repair prompt
        return ['XML broken'], ['slide XML is not well-formed (%s): do NOT open it in PowerPoint' % e]
    # Check mc:Choice/@Requires prefixes are declared in scope (undeclared prefix triggers PowerPoint repair)
    ns_stack, ns_cur = [], {}
    import io
    for ev, val in ET.iterparse(io.BytesIO(raw), events=('start-ns', 'start', 'end')):
        if ev == 'start-ns':
            ns_cur[val[0]] = val[1]
        elif ev == 'start':
            scope = dict(ns_stack[-1]) if ns_stack else {}
            scope.update(ns_cur)
            ns_cur.clear()
            ns_stack.append(scope)
            if val.tag == MC + 'Choice':
                for pref in (val.get('Requires') or '').split():
                    if pref not in scope:
                        problems.append('mc:Choice Requires=%r is undeclared in scope (PowerPoint will repair)' % pref)
        elif ev == 'end':
            ns_stack.pop()
    inh = Inherit(z, part)
    seen, by_id, items = {}, {}, []
    for el, sid, name, nested in shapes(root):
        seen[sid] = seen.get(sid, 0) + 1
        by_id.setdefault(sid, el)
        key = _ph(el)
        if key is not None and key[0] in FOOTER_PH:
            continue
        box = inh.xfrm(el)
        rs = [r for r in runs(el) if r[0].strip()]
        if box is None:
            continue
        x, y, w, h = box
        if not nested and y >= FOOTER_Y - 1:       # footer zone: any size
            continue
        is_title = bool((not nested) and rs and ((key is not None and key[0] == 'title') or
                                                (700000 <= y <= 1300000 and h < 700000 and w > 8000000)))
        is_tag = bool((not nested) and y < 500000 and rs and not is_title)
        chain = inh.chain(el)
        fit = el.find('./' + P + 'txBody/' + A + 'bodyPr/' + A + 'normAutofit')
        scale = int(fit.get('fontScale', 100000)) / 100000 if fit is not None else 1
        small, greys = {}, {}
        for t, rpr, lvl in rs:
            szv = round(inh.prop(chain, rpr, lvl, 'sz') * scale)
            how = ('' if rpr is not None and rpr.get('sz') else ' (inherited)') + (' (autofit-shrunk)' if scale < 1 else '')
            if is_tag and szv != TAG_SZ:
                problems.append('tag is %s pt%s, standard %d pt: %r' % (szv / 100, how, TAG_SZ / 100, t))
            elif is_title and szv != TITLE_SZ:
                problems.append('title is %s pt%s, standard %d pt: %r' % (szv / 100, how, TITLE_SZ / 100, t[:30]))
            elif not is_tag and not is_title and szv < MIN_NOTE_SZ:
                problems.append('text %.1f pt%s (<%d) in %r: %r (too small even for a remark)' % (szv / 100, how, MIN_NOTE_SZ / 100, name, t[:30]))
            elif not is_tag and not is_title and MAX_REMARK_SZ < szv < MIN_BODY_SZ and not how:
                problems.append('text %.1f pt in %r: %r (dead zone 15-19 pt: use >=20 pt for body or 12-14 pt for remark)'
                                % (szv / 100, name, t[:30]))
            elif not is_tag and not is_title and szv < MIN_BODY_SZ:
                small.setdefault((szv, how), []).append(t)
            font = inh.font(_latin(rpr))
            if font and font not in FONTS_OK:
                problems.append('font %s in %r: %r' % (font, name, t[:30]))
            grey = inh.grey(inh.prop(chain, rpr, lvl, 'fill'))
            if grey:
                greys.setdefault(grey, []).append(t)
        for grey, ts in greys.items():
            problems.append('grey text %s in %r: %r (body is black; remarks are never grey)' % (grey, name, ''.join(ts)[:30]))
        for (szv, how), ts in small.items():
            info.append('note: %.1f pt%s text in %r: %r (fine for a remark; wrong if the audience is meant to read it)'
                        % (szv / 100, how, name, ''.join(ts)[:30]))
        for r_ in el.iter(A + 'r'):                         # math symbols or underscore subscripts typed as plain text runs (not native equation)
            rp_, t_ = r_.find(A + 'rPr'), r_.find(A + 't')
            if t_ is not None and t_.text and ((set(t_.text) & MATH_CHARS) or TYPED_SUB_RE.search(t_.text)):
                problems.append('math symbols typed as plain text in %r: %r (use a native equation, same as the other formulas)' % (name, t_.text[:30]))
        for mr_ in el.iter(M_NS + 'r'):                        # prose text (m:nor) embedded inside a native equation instead of an Arial text run
            if mr_.find(M_NS + 'rPr/' + M_NS + 'nor') is not None:
                mt_ = ''.join(t.text or '' for t in mr_.iter(M_NS + 't')).strip()
                if mt_:
                    problems.append('prose text inside equation in %r: %r (put words in Arial outside the equation)' % (name, mt_[:30]))
        if is_title:
            title = ''.join(r[0] for r in rs)
            info.append('title %r' % title)
            if len(title) > TITLE_MAX_CHARS:
                problems.append('title may wrap to two lines (%d chars)' % len(title))
        has_text = rs or any((t.text or '').strip() for t in el.iter(A + 't'))
        if not nested and y > 1400000 and not (x >= EDGE and x + w <= SLIDE_W - EDGE and y + h <= FOOTER_Y):
            if not has_text or x < 0 or x + w > SLIDE_W:       # a wide text box is fine; judge by what is visible
                problems.append('%r touches the slide edge or the footer (x %d..%d, y..%d)' % (name, x, x + w, y + h))
        if not nested and y > 1400000 and w > 0 and h > 0:
            if el.tag == P + 'pic':
                items.append(('pic', name, x, y, w, h))
            elif el.tag == P + 'sp' and key is None and el.find('./' + P + 'spPr/' + A + 'solidFill') is not None \
                    and el.find('./' + P + 'spPr/' + A + 'prstGeom') is not None and w > 300000 and h > 300000:
                items.append(('card', name, x, y, w, h))
    for sid, c in seen.items():
        if c > 1:
            problems.append('duplicate shape id %s' % sid)
    problems += eq_checks(root, n)
    for jc_ in root.iter(M_NS + 'jc'):
        if 'val' in jc_.attrib or (M_NS + 'val') not in jc_.attrib:
            problems.append('m:jc missing m:val namespace prefix (PowerPoint may repair)')
    info += series_notes(items)
    problems += arrow_line_checks(root)
    if 'spacing' not in skip:
        problems += eq_overlap_checks(root, inh)
    if 'image-ocr' not in skip:
        img_problems, img_notes = image_text_checks(z, part, root, inh)
        problems += img_problems
        info += img_notes
    # animation
    tm = root.find(P + 'timing')
    clicks = 0
    if tm is not None:
        targets = []
        built = {(b.get('spid'), b.get('grpId')) for b in tm.iter(P + 'bldP')}
        reported = set()
        for ctn in tm.iter(P + 'cTn'):
            nt = ctn.get('nodeType')
            if nt == 'clickEffect':
                clicks += 1
            if nt in ('clickEffect', 'withEffect', 'afterEffect'):
                tgt = ctn.find('.//' + P + 'spTgt')
                if tgt is None:
                    continue
                s = tgt.get('spid')
                targets.append(s)
                el = by_id.get(s)
                if el is None or el.tag != P + 'sp' or ctn.get('presetClass') not in ('entr', 'exit', 'emph'):
                    continue
                if ctn.get('grpId') is not None and (any((t.text or '').strip() for t in el.iter(A + 't'))
                                                    or el.find('.//' + M_NS + 'oMath') is not None):
                    if (s, ctn.get('grpId')) not in built and (s, ctn.get('grpId')) not in reported:
                        reported.add((s, ctn.get('grpId')))
                        problems.append('effect on text shape %s (grpId %s) has no matching p:bldP: PowerPoint may repair or ignore it'
                                        % (s, ctn.get('grpId')))
                ae = ctn.find('.//' + P + 'animEffect')
                want = WIPE_FILTER.get(ctn.get('presetSubtype')) if ctn.get('presetID') == '22' else None
                if want and ae is not None and ae.get('filter', '').startswith('wipe(') and ae.get('filter') != want:
                    problems.append('wipe on shape %s: subtype %s needs filter %s, has %s (plays in the wrong direction)'
                                    % (s, ctn.get('presetSubtype'), want, ae.get('filter')))
                prg = tgt.find('./' + P + 'txEl/' + P + 'pRg')
                if prg is not None:
                    npar = len(el.findall('./' + P + 'txBody/' + A + 'p'))
                    if int(prg.get('end', 0)) >= npar:
                        problems.append('effect on shape %s targets paragraph %s but it has %d' % (s, prg.get('end'), npar))
        for s in sorted(set(targets)):
            if s not in seen:
                problems.append('animation targets missing shape %s' % s)
        info.append('%d click(s), %d effect(s)' % (clicks, len(targets)))
    else:
        info.append('no animation')
    return info, problems


# Match the contents of a paper citation across PowerPoint run boundaries.
PAPER = re.compile(
    r"(?P<authors>(?:[A-Z]\. *)*[A-Z][\w’'-]+(?: et al\.| & (?:[A-Z]\. *)*[A-Z][\w’'-]+)?), "
    r"(?P<journal>[A-Z][A-Za-z. &-]*?) (?P<volume>\d+), [A-Za-z]?\d+(?:[–-]\d+)?"
    r"(?P<year>,? ?\(?[12]\d{3}\)?)")
JOURNAL_NAMES = {'PRL': 'Phys. Rev. Lett.', 'PRR': 'Phys. Rev. Research',
                 'Phys. Rev. Res.': 'Phys. Rev. Research', 'RMP': 'Rev. Mod. Phys.'}
LOCATOR = re.compile(r'(?:(manuscript|si|response[- ]letter) )?(Fig\.|Table|Eq\.) ([RS]?)(\d+[a-z]?(?:, *[a-z]\b)*)', re.I)


def citation_issues(par):
    """Check only the reference span, leaving surrounding evidence and prose alone."""
    text, spans = '', []
    for run in par.findall(A + 'r'):
        value = run.findtext(A + 't', '')
        if value:
            spans.append((len(text), len(text) + len(value), run.find(A + 'rPr')))
            text += value
    issues = set()
    def check(start, end, style=None):
        for left, right, rp in spans:
            if left >= end or right <= start or not text[max(left,start):min(right,end)].strip():
                continue
            if rp is None or rp.get('sz') != '1200' or _latin(rp) != 'Arial':
                issues.add('set citation text to explicit 12 pt Arial')
            if style and (rp is None or rp.get(style) not in ('1', 'true')):
                issues.add('italicize journal' if style == 'i' else 'bold volume')
            if rp is not None:
                rgb = rp.find(A + 'solidFill/' + A + 'srgbClr')
                if rgb is not None and rgb.get('val') != '000000':
                    issues.add('use black citation text')
    for m in PAPER.finditer(text):
        check(*m.span())
        check(*m.span('journal'), 'i')
        check(*m.span('volume'), 'b')
        if re.search(r'\b[A-Z]\.', m['authors']):
            issues.add('use surnames without initials')
        if m['journal'] in JOURNAL_NAMES:
            issues.add('use ' + JOURNAL_NAMES[m['journal']])
        if not re.fullmatch(r' \(\d{4}\)', m['year']):
            issues.add('put year in parentheses')
    for m in LOCATOR.finditer(text):
        source, kind, prefix, number = m.groups()
        if not source and not prefix:
            continue  # bare figure numbers can refer to external papers or ordinary prose
        expected = {'R': 'Response Letter', 'S': 'SI'}.get(prefix, 'Manuscript')
        if source != expected or ', ' in number:
            issues.add('use %s %s %s%s' % (expected, kind, prefix, number.replace(' ', '')))
        check(*m.span())
    if re.search(r'\bdoi\.org/10\.', text, re.I):
        issues.add('link the DOI instead of printing its URL')
    return sorted(issues)


def consistency(z, parts):
    """Same symbol, same typesetting on every slide: scripts (sup/sub) and bold/italic variants."""
    scripts, styles, spelled, marks = {}, {}, [], {}
    citations = []
    for n, part in enumerate(parts, 1):
        try:
            root = ET.fromstring(z.read(part))
        except ET.ParseError:
            continue
        hidden = {id(e) for fb in root.iter(MC + 'Fallback') for e in fb.iter()}   # fallback copies are never shown
        for par in root.iter(A + 'p'):                       # text-box labels like f + (2)
            if id(par) in hidden:
                continue
            for issue in citation_issues(par):
                citations.append('slide %d citation: %s' % (n, issue))
            rs = [(r.find(A + 't').text or '', r.find(A + 'rPr')) for r in par.findall(A + 'r') if r.find(A + 't') is not None]
            for (t1, _), (t2, rp2) in zip(rs, rs[1:]):
                if len(t1.strip()) == 1 and t1.strip().isalpha() and re.fullmatch(r'[\(\)0-9nkabxyz,;\s]{1,6}', t2) and t2.strip():
                    b = int(rp2.get('baseline')) if rp2 is not None and rp2.get('baseline') else 0
                    scripts.setdefault((t1.strip(), t2.strip()), {}).setdefault('sup' if b > 0 else 'sub' if b < 0 else 'inline', set()).add(n)
        for tag, kind in (('sSup', 'sup'), ('sSub', 'sub')):  # native equations
            for el in root.iter(M_NS + tag):
                e = el.find(M_NS + 'e'); sc = el.find(M_NS + ('sup' if kind == 'sup' else 'sub'))
                if e is None or sc is None:
                    continue
                base, script = mtext(e), mtext(sc)
                if base and script and len(base) <= 2:
                    scripts.setdefault((base, script), {}).setdefault(kind, set()).add(n)
        for el in root.iter(M_NS + 'sSubSup'):               # quantity with an extra mark (3w, (3), total)
            e = el.find(M_NS + 'e'); sb = el.find(M_NS + 'sub'); sp = el.find(M_NS + 'sup')
            if e is not None and sb is not None and sp is not None and len(mtext(e)) <= 2:
                marks.setdefault((mtext(e), mtext(sb)), {}).setdefault('marked:' + mtext(sp), set()).add(n)
        for el in root.iter(M_NS + 'sSub'):
            e = el.find(M_NS + 'e'); sb = el.find(M_NS + 'sub')
            if e is not None and sb is not None and len(mtext(e)) <= 2 and len(mtext(sb)) == 1:
                marks.setdefault((mtext(e), mtext(sb)), {}).setdefault('bare', set()).add(n)
        for r in root.iter(M_NS + 'r'):                      # bold/italic variants of single letters
            t = mtext(r)
            if len(t) == 1 and t.isalpha():
                sty = r.find(M_NS + 'rPr/' + M_NS + 'sty')
                styles.setdefault(t, {}).setdefault(sty.get(M_NS + 'val') if sty is not None else 'italic', set()).add(n)
        for t in root.iter(A + 't'):                         # spelled-out symbols
            if id(t) in hidden:
                continue
            for w in re.findall(r'\b(hbar|tau|omega|sigma|Omega|epsilon)\b', t.text or ''):
                spelled.append((n, w))
    problems, notes = [], []
    for (base, script), kinds in sorted(scripts.items()):
        k = {x: v for x, v in kinds.items() if x in ('sup', 'sub')}
        if len(k) > 1:
            problems.append('symbol %s(%s) is superscript on slide(s) %s but subscript on slide(s) %s'
                            % (base, script, sorted(k.get('sup', [])), sorted(k.get('sub', []))))
        elif len(kinds) > 1 and 'inline' in kinds:
            notes.append('symbol %s%s: written inline on slide(s) %s but as script elsewhere' % (base, script, sorted(kinds['inline'])))
    for (base, sb), kinds in sorted(marks.items()):          # same quantity, mark present on one slide and missing on another
        if 'bare' in kinds and len(kinds) > 1:
            marked = sorted({x.split(':', 1)[1] for x in kinds if x != 'bare'})
            notes.append('quantity %s_%s: written bare on slide(s) %s but with extra mark(s) %s on slide(s) %s (same quantity? then carry the same mark)'
                         % (base, sb, sorted(kinds['bare']), marked, sorted(set().union(*[v for k, v in kinds.items() if k != 'bare']))))
    for t, v in sorted(styles.items()):
        if len(v) > 1 and 'bi' in v:
            notes.append('letter %s: bold-italic on slide(s) %s, other style on slide(s) %s (fine for vector vs scalar, else unify)'
                         % (t, sorted(v['bi']), sorted(set().union(*[x for k, x in v.items() if k != 'bi']))))
    for n, w in spelled:
        problems.append('slide %d spells the symbol out as "%s": use the Greek letter / native symbol' % (n, w))
    return problems + citations, notes


def arrow_line_checks(root):
    """Flag native vector arrows thinner than MIN_ARROW_W_EMU (1.5 pt)."""
    problems = []
    for tag in (P + 'cxnSp', P + 'sp'):
        for el in root.iter(tag):
            ln = el.find('./' + P + 'spPr/' + A + 'ln')
            if ln is None:
                continue
            head = ln.find(A + 'headEnd')
            tail = ln.find(A + 'tailEnd')
            has_arrow = any(e is not None and e.get('type', 'none') != 'none' for e in (head, tail))
            if not has_arrow:
                continue
            w = int(ln.get('w', '0') or '0')
            if w < MIN_ARROW_W_EMU:
                cnv = el.find('.//' + P + 'cNvPr')
                name = cnv.get('name', '?') if cnv is not None else '?'
                problems.append('arrow %r line width %.2f pt (< 1.5 pt; use diagram_builder.append_arrow)'
                                % (name, w / 12700.0))
    return problems


def _est_omath_chars(el):
    """Estimate horizontal character width of an OMML node, counting stacked fractions by max(num, den)."""
    tag = el.tag
    if tag == M_NS + 't':
        return len(el.text or '')
    if tag == M_NS + 'f':
        num = el.find(M_NS + 'num')
        den = el.find(M_NS + 'den')
        return max(_est_omath_chars(num) if num is not None else 0,
                   _est_omath_chars(den) if den is not None else 0)
    if tag in (M_NS + 'sub', M_NS + 'sup'):
        return 0.65 * sum(_est_omath_chars(ch) for ch in el)
    return sum(_est_omath_chars(ch) for ch in el)


def _est_omath_height_mult(el):
    """Recursively estimate OMML vertical height as a multiple of font size."""
    tag = el.tag
    if tag == M_NS + 't':
        return 1.3
    if tag == M_NS + 'f':
        num = el.find(M_NS + 'num')
        den = el.find(M_NS + 'den')
        hn = _est_omath_height_mult(num) if num is not None else 1.0
        hd = _est_omath_height_mult(den) if den is not None else 1.0
        return 0.85 * hn + 0.85 * hd + 0.25
    if tag == M_NS + 'nary':
        nary_pr = el.find(M_NS + 'naryPr')
        lim_el = nary_pr.find(M_NS + 'limLoc') if nary_pr is not None else None
        lim_loc = (lim_el.get(M_NS + 'val') or lim_el.get('val')) if lim_el is not None else 'undOvr'
        e = el.find(M_NS + 'e')
        he = _est_omath_height_mult(e) if e is not None else 1.3
        if lim_loc == 'subSup':
            return max(2.2, he)
        return max(3.0, he + 0.4)
    if tag in (M_NS + 'sSub', M_NS + 'sSup', M_NS + 'sSubSup'):
        e = el.find(M_NS + 'e')
        return (_est_omath_height_mult(e) if e is not None else 1.3) + 0.25
    if tag == M_NS + 'd':
        inner = max((_est_omath_height_mult(ch) for ch in el if ch.tag != M_NS + 'dPr'), default=1.3)
        return inner + 0.15 if inner > 1.6 else inner
    return max((_est_omath_height_mult(ch) for ch in el), default=1.3)


def eq_overlap_checks(root, inh):
    """Flag overlapping sibling Equation/MixedText boxes and equations overflowing the right margin."""
    problems, boxes = [], []
    for el, sid, name, nested in shapes(root):
        if nested or el.tag != P + 'sp':
            continue
        is_eq = el.find('.//' + M_NS + 'oMath') is not None
        if not (is_eq or name.startswith('MixedText')):
            continue
        b = inh.xfrm(el)
        if b is None:
            continue
        x, y, w, h = b
        eff_h = h
        if is_eq:
            rpr = el.find('.//' + A + 'rPr')
            sz_pt = int(rpr.get('sz', '2000')) / 100.0 if (rpr is not None and rpr.get('sz')) else 20.0
            # Recursively estimate rendered OMML height (fractions, nary limits, nested scripts)
            mult = max((_est_omath_height_mult(om) for om in el.iter(M_NS + 'oMath')), default=1.3)
            if mult > 1.5:
                eff_h = max(h, int(round(sz_pt * mult * 12700.0)))
            # Conservative horizontal estimate for wrap="none" equation text (em ~ 0.56 * sz)
            body_pr = el.find('./' + P + 'txBody/' + A + 'bodyPr')
            if body_pr is not None and body_pr.get('wrap') == 'none':
                omath = el.find('.//' + M_NS + 'oMath')
                est_chars = _est_omath_chars(omath) if omath is not None else 0
                txt = ''.join(t.text or '' for t in el.iter(M_NS + 't'))
                est_w = est_chars * sz_pt * 0.56 * 12700.0
                if x + est_w > SLIDE_W - EDGE:
                    problems.append('equation %r may overflow the right edge (est. %.1f cm wide): %r'
                                    % (name, est_w / 360000.0, txt[:32]))
        boxes.append((name, x, y, w, eff_h))
    for i in range(len(boxes)):
        n1, x1, y1, w1, h1 = boxes[i]
        for j in range(i + 1, len(boxes)):
            n2, x2, y2, w2, h2 = boxes[j]
            ox = min(x1 + w1, x2 + w2) - max(x1, x2)
            oy = min(y1 + h1, y2 + h2) - max(y1, y2)
            if ox > 60000 and oy > 60000:
                problems.append('overlapping boxes %r and %r (overlap %.2f x %.2f cm)'
                                % (n1, n2, ox / 360000.0, oy / 360000.0))
            elif ox > 60000:
                gap_y = max(y1, y2) - min(y1 + h1, y2 + h2)
                if gap_y < tokens.MIN_GAP_EMU:
                    problems.append('cramped boxes %r and %r (vertical gap %.2f cm < %.2f cm min)'
                                    % (n1, n2, gap_y / 360000.0, tokens.MIN_GAP_EMU / 360000.0))
    return problems


def image_text_checks(z, slide_part, root, inh):
    """Check raster pictures for tiny baked-in text using tesseract OCR (if available)."""
    tess = shutil.which('tesseract')
    if not tess:
        return [], []
    try:
        from PIL import Image
    except ImportError:
        return [], []
    rels_part = posixpath.join(posixpath.dirname(slide_part), '_rels', posixpath.basename(slide_part) + '.rels')
    if rels_part not in z.namelist():
        return [], []
    rmap = {}
    for rel in ET.fromstring(z.read(rels_part)):
        rid, tgt = rel.get('Id'), rel.get('Target', '')
        if rid and tgt:
            rmap[rid] = posixpath.normpath(posixpath.join(posixpath.dirname(slide_part), tgt))
    r_embed = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}embed'
    problems, notes = [], []
    for el, sid, name, nested in shapes(root):
        if el.tag != P + 'pic':
            continue
        blip = el.find('.//' + A + 'blip')
        if blip is None:
            continue
        media_part = rmap.get(blip.get(r_embed))
        if not media_part or media_part not in z.namelist():
            continue
        if not media_part.lower().endswith(('.png', '.jpg', '.jpeg')):
            continue
        box = inh.xfrm(el)
        if box is None:
            continue
        x, y, w, h = box
        if h <= 0:
            continue
        placed_h_pt = h / 12700.0
        src_rect = el.find('./' + P + 'blipFill/' + A + 'srcRect')
        crop_t = int(src_rect.get('t', 0)) / 100000.0 if src_rect is not None else 0.0
        crop_b = int(src_rect.get('b', 0)) / 100000.0 if src_rect is not None else 0.0
        crop_l = int(src_rect.get('l', 0)) / 100000.0 if src_rect is not None else 0.0
        crop_r = int(src_rect.get('r', 0)) / 100000.0 if src_rect is not None else 0.0
        try:
            with tempfile.NamedTemporaryFile(suffix='.png') as tmp:
                tmp.write(z.read(media_part))
                tmp.flush()
                with Image.open(tmp.name) as im:
                    iw, ih = im.size
                    if crop_t or crop_b or crop_l or crop_r:
                        im = im.crop((int(iw * crop_l), int(ih * crop_t),
                                      int(iw * (1.0 - crop_r)), int(ih * (1.0 - crop_b))))
                    if im.mode in ('RGBA', 'LA'):
                        bg = Image.new('RGB', im.size, (255, 255, 255))
                        bg.paste(im, mask=im.split()[-1])
                        im = bg
                    elif im.mode != 'RGB':
                        im = im.convert('RGB')
                    eff_h_px = im.size[1]
                    if eff_h_px <= 0:
                        continue
                    im.save(tmp.name, format='PNG')
                out = subprocess.check_output(
                    [tess, tmp.name, 'stdout', '--psm', '11', 'tsv'],
                    stderr=subprocess.DEVNULL, text=True, timeout=15,
                )
        except Exception:
            continue
        tiny, small = [], []
        for line in out.splitlines()[1:]:
            cols = line.split('\t')
            if len(cols) < 12:
                continue
            try:
                conf = float(cols[10])
                wh = int(cols[9])
            except ValueError:
                continue
            word = cols[11].strip()
            if wh <= 0 or len(word) < 2 or not re.search(r'[A-Za-z0-9]', word):
                continue
            est_pt = (wh / eff_h_px) * placed_h_pt / 0.72
            if conf >= 75 and est_pt < MIN_IMG_HARD_PT:
                tiny.append((est_pt, word))
            elif conf >= 70 and MIN_IMG_HARD_PT <= est_pt < MIN_IMG_NOTE_PT:
                small.append((est_pt, word))
        if tiny:
            tiny.sort()
            sample = ', '.join('%r (~%.1f pt)' % (wd, pt) for pt, wd in tiny[:4])
            problems.append('tiny text baked into image %r: %s (<%.0f pt on slide; move labels to native text or enlarge)'
                            % (name, sample, MIN_IMG_HARD_PT))
        elif small:
            small.sort()
            sample = ', '.join('%r (~%.1f pt)' % (wd, pt) for pt, wd in small[:4])
            notes.append('note: small text in image %r: %s (%.0f-%.0f pt est. on slide; verify readability)'
                         % (name, sample, MIN_IMG_HARD_PT, MIN_IMG_NOTE_PT))
    return problems, notes


def main():
    import argparse
    ap = argparse.ArgumentParser(add_help=False)
    ap.add_argument('--skip', action='append', choices=SKIPPABLE_CHECKS, default=[])
    ap.add_argument('deck', nargs='?')
    ap.add_argument('slides', nargs='*', type=int)
    a = ap.parse_args()
    if not a.deck:
        sys.exit(__doc__)
    z = zipfile.ZipFile(a.deck)
    parts = slide_parts(z)
    wanted = a.slides or list(range(1, len(parts) + 1))
    missing = [n for n in wanted if not 1 <= n <= len(parts)]
    if missing:
        sys.exit('no slide %s: the deck has %d slides' % (', '.join(map(str, missing)), len(parts)))
    skip = set(a.skip)
    bad = 0
    for n in wanted:
        info, problems = audit(z, n, parts[n - 1], skip=skip)
        print('slide %d: %s' % (n, '; '.join(info)))
        for p in problems:
            print('   !! ' + p)
        bad += len(problems)
    cp, cn = consistency(z, parts)
    print('\ndeck-wide consistency of scientific notation and citations:')
    for p_ in cp:
        print('   !! ' + p_)
    for n_ in cn:
        print('   note: ' + n_)
    bad += len(cp)
    print('\n%d problem(s)' % bad)
    sys.exit(1 if bad else 0)


main()
