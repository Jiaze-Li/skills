"""Build a slide's click animation (``p:timing``) from logical clicks.

You say what appears on each click; the module writes the PowerPoint timing tree:
click / after-previous / with-previous node types, the slot delays that make
sequential effects run one after another, ``grpId`` and the matching
``p:bldLst`` entries, and paragraph targets (``p:txEl/p:pRg``).

Effects (``spid`` is the target's ``p:cNvPr/@id``; equations are ordinary ``p:sp``)::

    appear(spid, paragraph=None, exit=False)
    fade(spid, dur_ms=500, paragraph=None, exit=False)
    wipe(spid, direction="down", dur_ms=500, paragraph=None)
        direction is where the wipe travels: "down" (from top, vertical chains),
        "right" (from left, horizontal series), "up", "left".
    paragraph=i reveals only paragraph i (0-based, empty paragraphs count) of a text shape.

Clicks::

    seq = Sequence()
    seq.click(wipe(4), wipe(5))            # one click: 4 wipes in, then 5 after it
    seq.click([fade(6), fade(7)], wipe(8)) # a list = run together; then 8 after them
    seq.auto(appear(9, paragraph=0))       # optional, first only: plays when the slide starts

Each positional argument of ``click``/``auto`` is one step; a step starts when the
previous step ends (after-previous), the effects inside a list start together
(with-previous). One ``click`` call is one mouse click.

Writing it::

    xml = set_timing(slide_xml_bytes, seq)        # checks every target exists; replace=True to
                                                  # overwrite an existing p:timing
    equation_builder.patch_slide_in_pptx(src, dst, n, lambda x: set_timing(x, seq))
    summarize(xml)  # -> [["auto"|"click", [[(spid, preset, paragraph), ...], ...]], ...]

Not covered (do these by hand, see choreography.md): motion paths, emphasis
effects, media/video triggers, exits other than fade/appear.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Sequence as Seq

from lxml import etree as LET

NS_P = "http://schemas.openxmlformats.org/presentationml/2006/main"
NS_MC = "http://schemas.openxmlformats.org/markup-compatibility/2006"


def _p(tag: str) -> str:
    return f"{{{NS_P}}}{tag}"


# Wipe travel direction -> PowerPoint presetSubtype (side it starts from) and the filter
# PowerPoint writes with it. The filter names the opposite side: "From Top" (travels down)
# is subtype 1 with filter wipe(up), as in decks saved by PowerPoint.
_WIPE_SUBTYPE = {"down": 1, "left": 2, "up": 4, "right": 8}
_WIPE_FILTER = {"down": "wipe(up)", "left": "wipe(right)", "up": "wipe(down)", "right": "wipe(left)"}
_FILTER_DIRECTION = {v: k for k, v in _WIPE_FILTER.items()}
_PRESETS = {"appear": 1, "fade": 10, "wipe": 22}


@dataclass(frozen=True)
class Effect:
    spid: int
    kind: str                     # appear | fade | wipe
    dur_ms: int = 500
    direction: str | None = None  # wipe only
    paragraph: int | None = None
    exit: bool = False

    def __post_init__(self):
        if self.kind not in _PRESETS:
            raise ValueError(f"unknown effect {self.kind!r}")
        if not isinstance(self.spid, int) or isinstance(self.spid, bool) or self.spid < 1:
            raise ValueError(f"spid must be a positive int, got {self.spid!r}")
        if self.kind == "wipe" and self.direction not in _WIPE_SUBTYPE:
            raise ValueError(f"wipe direction must be one of {sorted(_WIPE_SUBTYPE)}, got {self.direction!r}")
        if self.kind == "wipe" and self.exit:
            raise ValueError("exit wipe is not supported; use fade(..., exit=True)")
        if self.paragraph is not None and (not isinstance(self.paragraph, int) or self.paragraph < 0):
            raise ValueError(f"paragraph must be an int >= 0, got {self.paragraph!r}")
        if self.kind != "appear" and (not isinstance(self.dur_ms, int) or self.dur_ms < 1):
            raise ValueError(f"dur_ms must be a positive int, got {self.dur_ms!r}")

    @property
    def length(self) -> int:
        """Time the effect occupies before an after-previous effect may start (ms)."""
        return 0 if self.kind == "appear" else self.dur_ms


def appear(spid: int, *, paragraph: int | None = None, exit: bool = False) -> Effect:
    return Effect(spid, "appear", dur_ms=1, paragraph=paragraph, exit=exit)


def fade(spid: int, *, dur_ms: int = 500, paragraph: int | None = None, exit: bool = False) -> Effect:
    return Effect(spid, "fade", dur_ms=dur_ms, paragraph=paragraph, exit=exit)


def wipe(spid: int, direction: str = "down", *, dur_ms: int = 500, paragraph: int | None = None) -> Effect:
    return Effect(spid, "wipe", dur_ms=dur_ms, direction=direction, paragraph=paragraph)


Step = Effect | Seq[Effect]


def _norm_steps(steps: Iterable[Step]) -> list[list[Effect]]:
    out = []
    for s in steps:
        grp = [s] if isinstance(s, Effect) else list(s)
        if not grp or not all(isinstance(e, Effect) for e in grp):
            raise TypeError("each step is an Effect or a non-empty list of Effects")
        out.append(grp)
    if not out:
        raise ValueError("a click needs at least one effect")
    return out


class Sequence:
    """Ordered logical clicks of one slide."""

    def __init__(self):
        self.clicks: list[tuple[str, list[list[Effect]]]] = []

    def click(self, *steps: Step) -> "Sequence":
        self.clicks.append(("click", _norm_steps(steps)))
        return self

    def auto(self, *steps: Step) -> "Sequence":
        if self.clicks:
            raise ValueError("auto() must come before the first click()")
        self.clicks.append(("auto", _norm_steps(steps)))
        return self

    def effects(self) -> list[Effect]:
        return [e for _, steps in self.clicks for grp in steps for e in grp]


# ---------------------------------------------------------------------------
# XML construction
# ---------------------------------------------------------------------------

class _Ids:
    def __init__(self):
        self.n = 0

    def __call__(self) -> str:
        self.n += 1
        return str(self.n)


def _el(parent, tag, **attrs):
    e = LET.SubElement(parent, _p(tag)) if parent is not None else LET.Element(_p(tag), nsmap={"p": NS_P})
    for k, v in attrs.items():
        e.set(k, str(v))
    return e


def _cond(parent, delay):
    lst = _el(parent, "stCondLst")
    _el(lst, "cond", delay=delay)
    return lst


def _target(cbhvr, eff: Effect):
    tgt = _el(_el(cbhvr, "tgtEl"), "spTgt", spid=eff.spid)
    if eff.paragraph is not None:
        _el(_el(tgt, "txEl"), "pRg", st=eff.paragraph, end=eff.paragraph)


def _set_visibility(parent, ids, eff, value, delay):
    s = _el(parent, "set")
    cb = _el(s, "cBhvr")
    ctn = _el(cb, "cTn", id=ids(), dur=1, fill="hold")
    _cond(ctn, delay)
    _target(cb, eff)
    _el(_el(cb, "attrNameLst"), "attrName").text = "style.visibility"
    _el(_el(s, "to"), "strVal", val=value)


def _anim_effect(parent, ids, eff, transition):
    filt = "fade" if eff.kind == "fade" else _WIPE_FILTER[eff.direction]
    ae = _el(parent, "animEffect", transition=transition, filter=filt)
    cb = _el(ae, "cBhvr")
    _el(cb, "cTn", id=ids(), dur=eff.dur_ms)
    _target(cb, eff)


def _effect_par(parent, ids, eff: Effect, node_type: str, grp_id: int):
    par = _el(parent, "par")
    attrs = dict(id=ids(), presetID=_PRESETS[eff.kind], presetClass="exit" if eff.exit else "entr",
                 presetSubtype=_WIPE_SUBTYPE[eff.direction] if eff.kind == "wipe" else 0,
                 fill="hold", grpId=grp_id, nodeType=node_type)
    ctn = _el(par, "cTn", **attrs)
    _cond(ctn, 0)
    kids = _el(ctn, "childTnLst")
    if not eff.exit:
        _set_visibility(kids, ids, eff, "visible", 0)
        if eff.kind != "appear":
            _anim_effect(kids, ids, eff, "in")
    else:
        if eff.kind != "appear":
            _anim_effect(kids, ids, eff, "out")
        _set_visibility(kids, ids, eff, "hidden", max(eff.length - 1, 0))


def _grp_ids(effects: list[Effect]) -> dict[tuple[int, bool], int]:
    """Entrance build of a shape is grpId 0, its exit build the next free id."""
    out: dict[tuple[int, bool], int] = {}
    for e in effects:
        if not e.exit:
            out[(e.spid, False)] = 0
    for e in effects:
        if e.exit:
            out[(e.spid, True)] = 1 if (e.spid, False) in out else 0
    return out


def _shape_kinds(slide_root) -> dict[int, LET._Element]:
    """Visible shapes by id (mc:Fallback copies skipped)."""
    out = {}
    fallback = f"{{{NS_MC}}}Fallback"
    for nv in slide_root.iter(_p("cNvPr")):
        if not (nv.get("id") or "").isdigit() or any(a.tag == fallback for a in nv.iterancestors()):
            continue
        shape = nv.getparent().getparent()
        out[int(nv.get("id"))] = shape
    return out


def _paragraph_count(shape) -> int:
    body = shape.find(_p("txBody"))
    return 0 if body is None else len(body.findall("{http://schemas.openxmlformats.org/drawingml/2006/main}p"))


def build_timing(seq: Sequence, shapes: dict[int, LET._Element] | None = None):
    """Return the ``p:timing`` element for ``seq``.

    ``shapes`` (id -> shape element) enables target checks and ``p:bldLst``; without
    it every target is treated as a text-bearing shape.
    """
    if not seq.clicks:
        raise ValueError("empty sequence: remove p:timing instead")
    effects = seq.effects()
    build_mode: dict[int, str] = {}
    for e in effects:
        mode = "p" if e.paragraph is not None else "whole"
        if build_mode.setdefault(e.spid, mode) != mode:
            raise ValueError(f"shape {e.spid}: whole-shape and paragraph effects cannot be mixed")
        if shapes is not None:
            if e.spid not in shapes:
                raise ValueError(f"animation target {e.spid} is not a shape on this slide")
            if e.paragraph is not None:
                n = _paragraph_count(shapes[e.spid])
                if e.paragraph >= n:
                    raise ValueError(f"shape {e.spid} has {n} paragraph(s); paragraph {e.paragraph} does not exist")
    grp = _grp_ids(effects)
    ids = _Ids()

    timing = _el(None, "timing")
    root = _el(_el(_el(timing, "tnLst"), "par"), "cTn", id=ids(), dur="indefinite", restart="never", nodeType="tmRoot")
    seq_el = _el(_el(root, "childTnLst"), "seq", concurrent=1, nextAc="seek")
    main = _el(seq_el, "cTn", id=ids(), dur="indefinite", nodeType="mainSeq")
    main_kids = _el(main, "childTnLst")
    for kind, steps in seq.clicks:
        click_ctn = _el(_el(main_kids, "par"), "cTn", id=ids(), fill="hold")
        conds = _el(click_ctn, "stCondLst")
        _el(conds, "cond", delay="indefinite")
        if kind == "auto":
            _el(_el(conds, "cond", evt="onBegin", delay=0), "tn", val=main.get("id"))
        click_kids = _el(click_ctn, "childTnLst")
        t = 0
        for i, step in enumerate(steps):
            slot = _el(_el(click_kids, "par"), "cTn", id=ids(), fill="hold")
            _cond(slot, t)
            slot_kids = _el(slot, "childTnLst")
            for j, eff in enumerate(step):
                if j:
                    nt = "withEffect"
                elif i == 0 and kind == "click":
                    nt = "clickEffect"
                else:
                    nt = "afterEffect"
                _effect_par(slot_kids, ids, eff, nt, grp[(eff.spid, eff.exit)])
            t += max(e.length for e in step)
    prev = _el(_el(seq_el, "prevCondLst"), "cond", evt="onPrev", delay=0)
    _el(_el(prev, "tgtEl"), "sldTgt")
    nxt = _el(_el(seq_el, "nextCondLst"), "cond", evt="onNext", delay=0)
    _el(_el(nxt, "tgtEl"), "sldTgt")

    bld = []
    for (spid, _exit), gid in sorted(grp.items(), key=lambda kv: (kv[0][0], kv[1])):
        shape = shapes.get(spid) if shapes is not None else None
        if shape is not None and shape.tag != _p("sp"):
            continue  # pictures, groups and connectors carry no build entry
        if shape is not None and shape.find(_p("txBody")) is None:
            continue
        bld.append((spid, gid))
    if bld:
        lst = _el(timing, "bldLst")
        for spid, gid in bld:
            if build_mode[spid] == "p":
                _el(lst, "bldP", spid=spid, grpId=gid, build="p")
            else:
                _el(lst, "bldP", spid=spid, grpId=gid, animBg=1)
    return timing


def set_timing(slide_xml: bytes, seq: Sequence, *, replace: bool = False) -> bytes:
    """Return ``slide_xml`` with its ``p:timing`` set to ``seq`` (all else unchanged)."""
    root = LET.fromstring(slide_xml)
    old = root.find(_p("timing"))
    if old is not None and not replace:
        raise ValueError("slide already has p:timing; pass replace=True to rebuild its whole click sequence")
    timing = build_timing(seq, _shape_kinds(root))
    if old is not None:
        root.replace(old, timing)
    else:
        # p:sld order: cSld, clrMapOvr, transition, timing, extLst
        anchor = None
        for tag in ("transition", "clrMapOvr", "cSld"):
            anchor = root.find(_p(tag))
            if anchor is not None:
                break
        if anchor is None:
            raise ValueError("slide XML has no p:cSld")
        # mc:AlternateContent wrapping p:transition also precedes timing
        idx = list(root).index(anchor)
        while idx + 1 < len(root) and root[idx + 1].tag == f"{{{NS_MC}}}AlternateContent":
            idx += 1
        root.insert(idx + 1, timing)
    return LET.tostring(root, encoding="utf-8", xml_declaration=True, standalone=True)


def summarize(slide_xml: bytes) -> list:
    """Read the main sequence back: ``[[kind, [[(spid, preset, paragraph), ...] per step]] per click]``.

    ``preset`` is e.g. ``"wipe-down"`` (travel direction), ``"fade"``, ``"appear"``, with ``"-exit"`` for exits.
    """
    root = LET.fromstring(slide_xml)
    main = next((c for c in root.iter(_p("cTn")) if c.get("nodeType") == "mainSeq"), None)
    if main is None:
        return []
    out = []
    for click in main.find(_p("childTnLst")).findall(_p("par")):
        cond = click.find(f"{_p('cTn')}/{_p('stCondLst')}")
        kind = "auto" if cond is not None and any(c.get("evt") == "onBegin" for c in cond) else "click"
        steps = []
        for slot in click.find(f"{_p('cTn')}/{_p('childTnLst')}").findall(_p("par")):
            step = []
            for eff in slot.find(f"{_p('cTn')}/{_p('childTnLst')}").findall(_p("par")):
                ctn = eff.find(_p("cTn"))
                ae = ctn.find(f".//{_p('animEffect')}")
                name = ae.get("filter") if ae is not None else "appear"
                if name in _FILTER_DIRECTION:
                    name = "wipe-" + _FILTER_DIRECTION[name]   # travel direction, as passed to wipe()
                if ctn.get("presetClass") == "exit":
                    name += "-exit"
                tgt = ctn.find(f".//{_p('spTgt')}")
                prg = tgt.find(f"{_p('txEl')}/{_p('pRg')}")
                step.append((int(tgt.get("spid")), name, int(prg.get("st")) if prg is not None else None))
            steps.append(step)
        out.append([kind, steps])
    return out


if __name__ == "__main__":
    print(__doc__)
