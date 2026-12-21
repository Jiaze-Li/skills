#!/usr/bin/env python3
"""Deterministic builder for native PowerPoint shapes, arrows, and labels.

Locks visual defaults in code so callers only express intent (coordinates + role):
- ``arrow``: native vector line with triangle arrowhead (callout 2.25 pt, flow 3.0 pt).
- ``label``: Arial text enforcing section-1 size bounds (body >= 20 pt, remark 12-14 pt).
- ``rect``: flat filled rectangle without outline.

Run ``python3 diagram_builder.py`` to print this summary.
"""
import xml.etree.ElementTree as ET
from lxml import etree
import tokens

P_NS = 'http://schemas.openxmlformats.org/presentationml/2006/main'
A_NS = 'http://schemas.openxmlformats.org/drawingml/2006/main'
ns = {'p': P_NS, 'a': A_NS}

EMU_PER_PT = tokens.EMU_PER_PT
ARROW_WIDTH_PT = tokens.ARROW_WIDTH_PT
MIN_BODY_PT = tokens.MIN_BODY_PT
MIN_REMARK_PT, MAX_REMARK_PT = tokens.MIN_REMARK_PT, tokens.MAX_REMARK_PT
DEFAULT_COLORS = tokens.COLORS


def _next_id(root):
    ids = [int(el.get('id')) for el in root.findall('.//p:cNvPr', ns) if (el.get('id') or '').isdigit()]
    return max(ids, default=1) + 1


def _hex(color):
    c = DEFAULT_COLORS.get(color.lower(), color.lstrip('#').upper())
    if len(c) != 6 or any(ch not in '0123456789ABCDEF' for ch in c):
        raise ValueError(f'invalid 6-hex color: {color!r}')
    return c


def append_rect(xml_bytes, x, y, cx, cy, fill='EAF1F6', name='Rect'):
    """Append a flat outline-free rectangle."""
    root = etree.fromstring(xml_bytes)
    sid = _next_id(root)
    fhex = _hex(fill)
    el = etree.fromstring(
        f'<p:sp xmlns:p="{P_NS}" xmlns:a="{A_NS}">'
        f'<p:nvSpPr><p:cNvPr id="{sid}" name="{name}"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>'
        f'<p:spPr><a:xfrm><a:off x="{int(x)}" y="{int(y)}"/><a:ext cx="{int(cx)}" cy="{int(cy)}"/></a:xfrm>'
        f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom>'
        f'<a:solidFill><a:srgbClr val="{fhex}"/></a:solidFill><a:ln><a:noFill/></a:ln></p:spPr>'
        f'<p:txBody><a:bodyPr/><a:lstStyle/><a:p><a:endParaRPr lang="en-US"/></a:p></p:txBody></p:sp>'
    )
    root.find('.//p:spTree', ns).append(el)
    return etree.tostring(root, xml_declaration=True, encoding='UTF-8', standalone=True), sid


def append_arrow(xml_bytes, x1, y1, x2, y2, role='callout', color='orange', width_pt=None, dashed=False, name='Arrow'):
    """Append a native vector straight arrow with enforced minimum line width."""
    if role not in ARROW_WIDTH_PT:
        raise ValueError(f'unknown arrow role {role!r}; choose from {sorted(ARROW_WIDTH_PT)}')
    w_pt = ARROW_WIDTH_PT[role] if width_pt is None else float(width_pt)
    if w_pt < tokens.MIN_ARROW_PT:
        raise ValueError(f'arrow width {w_pt} pt is below minimum {tokens.MIN_ARROW_PT} pt')
    w_emu = int(round(w_pt * EMU_PER_PT))
    chex = _hex(color)
    dash_xml = '<a:prstDash val="dash"/>' if dashed else ''

    dx, dy = int(x2) - int(x1), int(y2) - int(y1)
    x, y = min(int(x1), int(x2)), min(int(y1), int(y2))
    cx, cy = abs(dx), abs(dy)
    flip_h = ' flipH="1"' if dx < 0 else ''
    flip_v = ' flipV="1"' if dy < 0 else ''

    root = etree.fromstring(xml_bytes)
    sid = _next_id(root)
    el = etree.fromstring(
        f'<p:cxnSp xmlns:p="{P_NS}" xmlns:a="{A_NS}">'
        f'<p:nvCxnSpPr><p:cNvPr id="{sid}" name="{name}"/><p:cNvCxnSpPr/><p:nvPr/></p:nvCxnSpPr>'
        f'<p:spPr><a:xfrm{flip_h}{flip_v}><a:off x="{x}" y="{y}"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
        f'<a:prstGeom prst="straightConnector1"><a:avLst/></a:prstGeom>'
        f'<a:ln w="{w_emu}" cap="flat"><a:solidFill><a:srgbClr val="{chex}"/></a:solidFill>'
        f'{dash_xml}<a:tailEnd type="triangle" w="med" len="med"/></a:ln></p:spPr>'
        f'<p:style><a:lnRef idx="1"><a:schemeClr val="accent1"/></a:lnRef>'
        f'<a:fillRef idx="0"><a:schemeClr val="accent1"/></a:fillRef>'
        f'<a:effectRef idx="0"><a:schemeClr val="accent1"/></a:effectRef>'
        f'<a:fontRef idx="minor"><a:schemeClr val="tx1"/></a:fontRef></p:style>'
        f'</p:cxnSp>'
    )
    root.find('.//p:spTree', ns).append(el)
    return etree.tostring(root, xml_declaration=True, encoding='UTF-8', standalone=True), sid


def append_label(xml_bytes, text, x, y, cx, cy, role='body', size_pt=None,
                 bold=False, color='black', align='l', anchor='ctr', name='Label'):
    """Append an Arial text label with role-enforced font size bounds."""
    default_sz = MIN_BODY_PT if role == 'body' else (12.0 if role == 'remark' else 0.0)
    sz = tokens.validate_size_for_role(default_sz if size_pt is None else size_pt, role)

    sz_hu = int(round(sz * 100))
    chex = _hex(color)
    b_attr = ' b="1"' if bold else ''
    esc = lambda s: s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
    lines = str(text).split('\n')
    paras = ''.join(
        f'<a:p><a:pPr algn="{align}"><a:lnSpc><a:spcPct val="110000"/></a:lnSpc></a:pPr>'
        f'<a:r><a:rPr lang="en-US" sz="{sz_hu}"{b_attr}>'
        f'<a:solidFill><a:srgbClr val="{chex}"/></a:solidFill>'
        f'<a:latin typeface="Arial"/><a:ea typeface="Arial"/><a:cs typeface="Arial"/></a:rPr>'
        f'<a:t>{esc(ln)}</a:t></a:r></a:p>'
        for ln in lines
    )

    root = etree.fromstring(xml_bytes)
    sid = _next_id(root)
    el = etree.fromstring(
        f'<p:sp xmlns:p="{P_NS}" xmlns:a="{A_NS}">'
        f'<p:nvSpPr><p:cNvPr id="{sid}" name="{name}"/><p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr>'
        f'<p:spPr><a:xfrm><a:off x="{int(x)}" y="{int(y)}"/><a:ext cx="{int(cx)}" cy="{int(cy)}"/></a:xfrm>'
        f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:noFill/><a:ln><a:noFill/></a:ln></p:spPr>'
        f'<p:txBody><a:bodyPr wrap="square" lIns="0" rIns="0" tIns="0" bIns="0" anchor="{anchor}"/>'
        f'<a:lstStyle/>{paras}</p:txBody></p:sp>'
    )
    root.find('.//p:spTree', ns).append(el)
    return etree.tostring(root, xml_declaration=True, encoding='UTF-8', standalone=True), sid


def stack_vertical(y_top, y_bottom, item_heights, gap=None):
    """Return non-overlapping ``(y, h)`` slots stacked top-to-bottom; raise if they overflow."""
    g = tokens.MIN_GAP_EMU if gap is None else int(gap)
    total = sum(int(h) for h in item_heights) + max(0, len(item_heights) - 1) * g
    avail = int(y_bottom) - int(y_top)
    if total > avail:
        raise ValueError(f'stacked items need {total} EMU ({total/12700:.1f} pt) > available {avail} EMU ({avail/12700:.1f} pt)')
    slots, y = [], int(y_top)
    for h in item_heights:
        hi = int(h)
        slots.append((y, hi))
        y += hi + g
    return slots


def estimate_eq_height_emu(size_pt, has_fraction_or_nary=False, und_ovr=False):
    """Conservative vertical EMU height for one equation line."""
    if und_ovr:
        mult = 3.0
    elif has_fraction_or_nary:
        mult = tokens.TALL_EQ_MULT
    else:
        mult = 1.35
    return int(round(float(size_pt) * mult * EMU_PER_PT))


if __name__ == '__main__':
    print(__doc__.strip())
