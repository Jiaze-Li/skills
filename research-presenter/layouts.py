#!/usr/bin/env python3
"""Five ready slide arrangements on the common grid. Each returns shape ids by part, for animation.

    figure_takeaway(s, figure, points, key=None, source=None, share=0.6)
        One figure leads; 1-4 short points beside it.
    compare(s, left, right, key=None, source=None)
        Two figures at equal height. Each side: dict(heading=, figure=, condition=None,
        caption=None, source=None); a side's source sits under its own figure.
    derivation(s, steps, key=None, source=None)
        2-5 steps (equation markup, reason) down one column, reasons aligned beside them.
    figure_params(s, figure, heading, equation, params, key=None, source=None, share=0.52)
        Data with its fit: figure, model equation, then (name, value markup) rows.
    summary(s, points, key=None, source=None)
        2-5 rows of (claim, evidence).

Choose by what the audience must compare, and vary the arrangement across neighbouring slides. When
the idea needs something else, use Slide directly with the same grid (columns(), body_zone()).
Content that does not fit raises FitError: cut words or split the slide.
"""
import tokens
from slide_builder import FitError


def columns(*shares):
    """(x, width) of columns that fill the content width in the given proportions."""
    free = tokens.WIDTH - tokens.GUTTER * (len(shares) - 1)
    x, out = tokens.LEFT, []
    for s in shares:
        w = free * s / sum(shares)
        out.append((round(x, 3), round(w, 3)))
        x += w + tokens.GUTTER
    return out


def body_zone(key):
    """(top, bottom) left for content, with or without a key sentence."""
    return tokens.TOP, (tokens.KEY_Y - 0.4 if key else tokens.BOTTOM)


def _finish(s, ids, key, source):
    if key:
        ids['key'] = s.key(key)
    if source:
        ids['source'] = s.source(source)
    return ids


def _spread(heights, top, bottom, what, low=0.35, high=1.3):
    """y of each row: even gaps, block centred when the gaps would grow too wide."""
    room = bottom - top - sum(heights)
    gap = room / (len(heights) - 1) if len(heights) > 1 else 0
    if room < 0 or (len(heights) > 1 and gap < low):
        raise FitError(f'{what}: {len(heights)} rows need more than the {bottom - top:.1f} cm available; cut or split')
    gap = min(gap, high)
    y = top + (bottom - top - sum(heights) - gap * (len(heights) - 1)) / 2
    out = []
    for h in heights:
        out.append(y)
        y += h + gap
    return out


def figure_takeaway(s, figure, points, key=None, source=None, share=0.6):
    top, bottom = body_zone(key)
    (fx, fw), (tx, tw) = columns(share, 1 - share)
    fid, (_, py, _, ph) = s.picture(figure, fx, top, fw, bottom - top, anchor='ctr')
    hs = [s.height(p, tw) for p in points]
    if sum(hs) + 0.35 * (len(hs) - 1) <= ph:
        top, bottom = py, py + ph                      # centre the points on the figure itself
    ids = [s.text(p, tx, y, tw, h) for p, h, y in zip(points, hs, _spread(hs, top, bottom, 'points'))]
    return _finish(s, {'figure': fid, 'points': ids}, key, source)


def compare(s, left, right, key=None, source=None):
    from PIL import Image
    top, bottom = body_zone(key)
    cols, sides = columns(1, 1), (left, right)
    def tallest(part, style):
        return max([s.height(d[part], w, style) for d, (_, w) in zip(sides, cols) if d.get(part)] or [0])
    h_head, h_cond, h_cap = tallest('heading', 'heading'), tallest('condition', 'body'), tallest('caption', 'body')
    fy = top + h_head + (h_cond + 0.1 if h_cond else 0) + 0.3
    room = bottom - fy - (h_cap + 0.4 if h_cap else 0)
    if room < 4:
        raise FitError('compare: the texts leave less than 4 cm for the figures; shorten them')
    def ratio(path):
        with Image.open(path) as im:
            return im.size[0] / im.size[1]
    fh = min([room] + [w / ratio(d['figure']) for d, (_, w) in zip(sides, cols)])   # equal heights on both sides
    fy += (room - fh) / 2
    out = {}
    for name, d, (x, w) in zip(('left', 'right'), sides, cols):
        ids = [s.text(d['heading'], x, top, w, h_head, 'heading')]
        if d.get('condition'):
            ids.append(s.text(d['condition'], x, top + h_head + 0.1, w, h_cond))
        ids.append(s.picture(d['figure'], x, fy, w, fh)[0])
        if d.get('caption'):
            ids.append(s.text(d['caption'], x, fy + fh + 0.4, w, h_cap))
        if d.get('source'):
            ids.append(s.text(d['source'], x, tokens.SOURCE_Y, w, tokens.SOURCE_H, 'note', name='Source'))
        out[name] = ids
    return _finish(s, out, key, source)


def derivation(s, steps, key=None, source=None):
    top, bottom = body_zone(key)
    (ex, ew), (rx, rw) = columns(0.62, 0.38)
    hs = [max(s.height(e, ew, 'equation'), s.height(r, rw) if r else 0) for e, r in steps]
    rows = []
    for (e, r), h, y in zip(steps, hs, _spread(hs, top, bottom, 'steps', high=1.6)):
        ids = [s.text(e, ex, y, ew, h, 'equation', anchor='ctr')]
        if r:
            ids.append(s.text(r, rx, y, rw, h, anchor='ctr'))
        rows.append(ids)
    return _finish(s, {'steps': rows}, key, source)


def figure_params(s, figure, heading, equation, params, key=None, source=None, share=0.52):
    top, bottom = body_zone(key)
    (fx, fw), (tx, tw) = columns(share, 1 - share)
    fid, _ = s.picture(figure, fx, top, fw, bottom - top, anchor='ctr')
    nw = tw * 0.42
    vx, vw = tx + nw + 0.4, tw - nw - 0.4
    h_head, h_eq = s.height(heading, tw, 'heading'), s.height(equation, tw, 'equation')
    hs = [max(s.height(n, nw), s.height(v, vw)) + 0.5 for n, v in params]
    ys = _spread([h_head, h_eq + 0.3] + hs, top, bottom, 'parameters', low=0.2, high=0.8)
    ids = {'figure': fid, 'heading': s.text(heading, tx, ys[0], tw, h_head, 'heading'),
           'equation': s.text(equation, tx, ys[1], tw, h_eq + 0.3, 'equation', anchor='ctr'), 'params': []}
    for (n, v), h, y in zip(params, hs, ys[2:]):
        ids['params'].append([s.rule(tx, y, tw), s.text(n, tx, y + 0.25, nw, h - 0.25, anchor='ctr'),
                              s.text(v, vx, y + 0.25, vw, h - 0.25, anchor='ctr')])
    return _finish(s, ids, key, source)


def summary(s, points, key=None, source=None):
    top, bottom = body_zone(key)
    (cx, cw), (ex, ew) = columns(0.46, 0.54)
    hs = [max(s.height(c, cw, 'heading'), s.height(e, ew)) + 0.7 for c, e in points]
    rows = []
    for i, ((c, e), h, y) in enumerate(zip(points, hs, _spread(hs, top, bottom, 'summary'))):
        rows.append(([s.rule(tokens.LEFT, y, tokens.WIDTH)] if i else []) +
                    [s.text(c, cx, y + 0.35, cw, h - 0.35, 'heading', anchor='ctr'),
                     s.text(e, ex, y + 0.35, ew, h - 0.35, anchor='ctr')])
    return _finish(s, {'rows': rows}, key, source)


if __name__ == '__main__':
    print(__doc__.strip())
