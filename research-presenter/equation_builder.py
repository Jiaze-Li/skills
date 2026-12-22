"""OMML layer below ``slide_builder``: equation nodes and safe slide/file edits.

Equations reach a slide only through ``slide_builder.Slide.text("$...$")``. This module
builds the OMML those equations are made of, inserts shapes without touching unrelated
ones, and patches one slide of a .pptx.

Nodes (each also takes ``size_pt=`` and a 6-hex ``color=``, with or without ``#``;
a bare string is a math-italic run)::

    r(t, sty="i")                  # "i" | "p" | "b" | "bi"
    op(t)                          # upright math: operators, numbers, word labels
    vec(t, italic=True)            # bold vector; italic=False for bold upright
    group(*items)
    sub(base, sub)   sup(base, sup)   subsup(base, sub, sup)
    frac(num, den, kind="bar")     # "bar" | "skw" | "lin" | "noBar"
    integral(body, lower=None, upper=None, lim_loc="subSup")
    summation(body, lower=None, upper=None, lim_loc="undOvr")
    delim(*items, beg="(", end=")", sep=None, grow=True)
    sqrt(base)   hat(base)   bar(base, pos="top")   vec_arrow(base)

Files::

    patch_slide_in_pptx(src, dst, slide_number, mutate)
        # 1-based slide_number in presentation order; mutate(bytes) -> bytes; dst must not exist

Greek must be plain (``ω``); Mathematical Alphanumeric Greek (``𝜔``) is rejected
because it can render blank in Mac Cambria Math.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
import os
from pathlib import Path
import re
import unicodedata
from typing import Iterable, Sequence
import xml.etree.ElementTree as ET
import zipfile

from lxml import etree as LET

NS_A = "http://schemas.openxmlformats.org/drawingml/2006/main"
NS_A14 = "http://schemas.microsoft.com/office/drawing/2010/main"
NS_M = "http://schemas.openxmlformats.org/officeDocument/2006/math"
NS_MC = "http://schemas.openxmlformats.org/markup-compatibility/2006"
NS_P = "http://schemas.openxmlformats.org/presentationml/2006/main"
NS_R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"

_VALID_STYLES = {"i", "p", "b", "bi"}
_VALID_FRAC_TYPES = {"bar", "skw", "lin", "noBar"}
_VALID_LIM_LOCS = {"subSup", "undOvr"}
_HEX_COLOR_RE = re.compile(r"^[0-9A-Fa-f]{6}$")
# Greek in the Mathematical Alphanumeric Symbols block (bold, italic, ... variants).
_MATH_ALNUM_GREEK_RE = re.compile("[\U0001D6A8-\U0001D7CB]")

# Register common PowerPoint/OMML prefixes so serialized XML stays clean and
# recognizable to PowerPoint and xml/lxml parsers.
for _prefix, _uri in (
    ("a", NS_A),
    ("a14", NS_A14),
    ("m", NS_M),
    ("mc", NS_MC),
    ("p", NS_P),
    ("r", NS_R),
):
    ET.register_namespace(_prefix, _uri)


def _m(tag: str) -> str:
    return f"{{{NS_M}}}{tag}"


def _a(tag: str) -> str:
    return f"{{{NS_A}}}{tag}"


def _a14(tag: str) -> str:
    return f"{{{NS_A14}}}{tag}"


def _mc(tag: str) -> str:
    return f"{{{NS_MC}}}{tag}"


def _p(tag: str) -> str:
    return f"{{{NS_P}}}{tag}"


def normalize_color(color: str) -> str:
    """Validate and normalize a 6-digit RGB hex color (without '#')."""
    if not isinstance(color, str):
        raise TypeError(f"color must be str, got {type(color).__name__}")
    cleaned = color.lstrip("#").strip()
    if not _HEX_COLOR_RE.match(cleaned):
        raise ValueError(f"invalid RGB hex color: {color!r}")
    return cleaned.upper()


def validate_size_pt(size_pt: float | int) -> int:
    """Convert point size to DrawingML hundredths of a point."""
    if isinstance(size_pt, bool) or not isinstance(size_pt, (int, float)):
        raise TypeError(f"size_pt must be numeric, got {type(size_pt).__name__}")
    if size_pt <= 0:
        raise ValueError(f"size_pt must be positive, got {size_pt}")
    return int(round(size_pt * 100))


@dataclass(frozen=True)
class EqStyle:
    """Default typography/color propagated down an equation tree."""

    size_pt: float = 24.0
    color: str = "000000"
    font: str = "Cambria Math"

    def resolve(
        self,
        *,
        size_pt: float | None = None,
        color: str | None = None,
        font: str | None = None,
    ) -> "EqStyle":
        return replace(
            self,
            size_pt=self.size_pt if size_pt is None else size_pt,
            color=self.color if color is None else normalize_color(color),
            font=self.font if font is None else font,
        )


class MathNode:
    """Base class for composable OMML expression nodes."""

    def to_elements(self, style: EqStyle) -> list[ET.Element]:
        raise NotImplementedError


def _make_a_rpr(style: EqStyle, *, bold: bool = False, italic: bool = False) -> ET.Element:
    sz = str(validate_size_pt(style.size_pt))
    color = normalize_color(style.color)
    rpr = ET.Element(_a("rPr"), {"lang": "en-US", "sz": sz, "dirty": "0"})
    if bold:
        rpr.set("b", "1")
    if italic:
        rpr.set("i", "1")
    fill = ET.SubElement(rpr, _a("solidFill"))
    ET.SubElement(fill, _a("srgbClr"), {"val": color})
    for child in ("latin", "ea", "cs"):
        ET.SubElement(rpr, _a(child), {"typeface": style.font})
    return rpr


def _make_ctrl_pr(style: EqStyle) -> ET.Element:
    ctrl = ET.Element(_m("ctrlPr"))
    ctrl.append(_make_a_rpr(style, italic=True))
    return ctrl


def _coerce_node(item: MathNode | str) -> MathNode:
    if isinstance(item, MathNode):
        return item
    if isinstance(item, str):
        return Run(item)
    raise TypeError(
        f"unsupported equation item type {type(item).__name__!r}; "
        "expected MathNode or str"
    )


def _append_box_content(box_el: ET.Element, node: MathNode, style: EqStyle) -> None:
    for child in node.to_elements(style):
        box_el.append(child)


@dataclass(frozen=True)
class Run(MathNode):
    """Single OMML math run (``m:r``).

    ``sty`` controls OMML math style:
    - ``"i"``: math italic (default for variables)
    - ``"p"``: plain/upright (operators, numbers, differential d, text)
    - ``"b"``: bold upright
    - ``"bi"``: bold italic (vectors)
    """

    text: str
    sty: str = "i"
    size_pt: float | None = None
    color: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.text, str):
            raise TypeError(f"Run text must be str, got {type(self.text).__name__}")
        bad = _MATH_ALNUM_GREEK_RE.search(self.text)
        if bad:
            raise ValueError(
                f"math-alphanumeric Greek U+{ord(bad.group()):04X} can render blank; "
                f"pass the plain letter {unicodedata.normalize('NFKC', bad.group())!r} "
                "and set italic/bold with r() or vec()"
            )
        if self.sty not in _VALID_STYLES:
            raise ValueError(f"invalid OMML style {self.sty!r}; expected one of {sorted(_VALID_STYLES)}")
        if self.color is not None:
            object.__setattr__(self, "color", normalize_color(self.color))
        if self.size_pt is not None:
            validate_size_pt(self.size_pt)

    def to_elements(self, style: EqStyle) -> list[ET.Element]:
        eff = style.resolve(size_pt=self.size_pt, color=self.color)
        r_el = ET.Element(_m("r"))
        if self.sty != "i":
            m_rpr = ET.SubElement(r_el, _m("rPr"))
            ET.SubElement(m_rpr, _m("sty"), {_m("val"): self.sty})
        bold = self.sty in ("b", "bi")
        italic = self.sty in ("i", "bi")
        r_el.append(_make_a_rpr(eff, bold=bold, italic=italic))
        t_el = ET.SubElement(r_el, _m("t"))
        if self.text.startswith(" ") or self.text.endswith(" "):
            t_el.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
        t_el.text = self.text
        return [r_el]


@dataclass(frozen=True)
class Group(MathNode):
    """Sequence of OMML nodes rendered inline together."""

    items: tuple[MathNode, ...]
    size_pt: float | None = None
    color: str | None = None

    def __post_init__(self) -> None:
        if self.color is not None:
            object.__setattr__(self, "color", normalize_color(self.color))
        if self.size_pt is not None:
            validate_size_pt(self.size_pt)

    def to_elements(self, style: EqStyle) -> list[ET.Element]:
        eff = style.resolve(size_pt=self.size_pt, color=self.color)
        out: list[ET.Element] = []
        for item in self.items:
            out.extend(item.to_elements(eff))
        return out


@dataclass(frozen=True)
class Subscript(MathNode):
    """OMML subscript (``m:sSub``)."""

    base: MathNode
    sub_expr: MathNode
    size_pt: float | None = None
    color: str | None = None

    def __post_init__(self) -> None:
        if self.color is not None:
            object.__setattr__(self, "color", normalize_color(self.color))
        if self.size_pt is not None:
            validate_size_pt(self.size_pt)

    def to_elements(self, style: EqStyle) -> list[ET.Element]:
        eff = style.resolve(size_pt=self.size_pt, color=self.color)
        el = ET.Element(_m("sSub"))
        pr = ET.SubElement(el, _m("sSubPr"))
        pr.append(_make_ctrl_pr(eff))
        e_el = ET.SubElement(el, _m("e"))
        _append_box_content(e_el, self.base, eff)
        s_el = ET.SubElement(el, _m("sub"))
        _append_box_content(s_el, self.sub_expr, eff)
        return [el]


@dataclass(frozen=True)
class Superscript(MathNode):
    """OMML superscript (``m:sSup``)."""

    base: MathNode
    sup_expr: MathNode
    size_pt: float | None = None
    color: str | None = None

    def __post_init__(self) -> None:
        if self.color is not None:
            object.__setattr__(self, "color", normalize_color(self.color))
        if self.size_pt is not None:
            validate_size_pt(self.size_pt)

    def to_elements(self, style: EqStyle) -> list[ET.Element]:
        eff = style.resolve(size_pt=self.size_pt, color=self.color)
        el = ET.Element(_m("sSup"))
        pr = ET.SubElement(el, _m("sSupPr"))
        pr.append(_make_ctrl_pr(eff))
        e_el = ET.SubElement(el, _m("e"))
        _append_box_content(e_el, self.base, eff)
        s_el = ET.SubElement(el, _m("sup"))
        _append_box_content(s_el, self.sup_expr, eff)
        return [el]


@dataclass(frozen=True)
class SubSuperscript(MathNode):
    """OMML combined subscript and superscript (``m:sSubSup``)."""

    base: MathNode
    sub_expr: MathNode
    sup_expr: MathNode
    size_pt: float | None = None
    color: str | None = None

    def __post_init__(self) -> None:
        if self.color is not None:
            object.__setattr__(self, "color", normalize_color(self.color))
        if self.size_pt is not None:
            validate_size_pt(self.size_pt)

    def to_elements(self, style: EqStyle) -> list[ET.Element]:
        eff = style.resolve(size_pt=self.size_pt, color=self.color)
        el = ET.Element(_m("sSubSup"))
        pr = ET.SubElement(el, _m("sSubSupPr"))
        pr.append(_make_ctrl_pr(eff))
        e_el = ET.SubElement(el, _m("e"))
        _append_box_content(e_el, self.base, eff)
        sub_el = ET.SubElement(el, _m("sub"))
        _append_box_content(sub_el, self.sub_expr, eff)
        sup_el = ET.SubElement(el, _m("sup"))
        _append_box_content(sup_el, self.sup_expr, eff)
        return [el]


@dataclass(frozen=True)
class Fraction(MathNode):
    """OMML fraction (``m:f``)."""

    num: MathNode
    den: MathNode
    kind: str = "bar"
    size_pt: float | None = None
    color: str | None = None

    def __post_init__(self) -> None:
        if self.kind not in _VALID_FRAC_TYPES:
            raise ValueError(f"invalid fraction kind {self.kind!r}; expected one of {sorted(_VALID_FRAC_TYPES)}")
        if self.color is not None:
            object.__setattr__(self, "color", normalize_color(self.color))
        if self.size_pt is not None:
            validate_size_pt(self.size_pt)

    def to_elements(self, style: EqStyle) -> list[ET.Element]:
        eff = style.resolve(size_pt=self.size_pt, color=self.color)
        el = ET.Element(_m("f"))
        pr = ET.SubElement(el, _m("fPr"))
        ET.SubElement(pr, _m("type"), {_m("val"): self.kind})
        pr.append(_make_ctrl_pr(eff))
        num_el = ET.SubElement(el, _m("num"))
        _append_box_content(num_el, self.num, eff)
        den_el = ET.SubElement(el, _m("den"))
        _append_box_content(den_el, self.den, eff)
        return [el]


@dataclass(frozen=True)
class Nary(MathNode):
    """OMML n-ary operator (``m:nary``), e.g. integral or summation."""

    symbol: str
    body: MathNode
    sub_expr: MathNode | None = None
    sup_expr: MathNode | None = None
    lim_loc: str = "subSup"
    size_pt: float | None = None
    color: str | None = None

    def __post_init__(self) -> None:
        if not self.symbol:
            raise ValueError("n-ary operator symbol cannot be empty")
        if self.lim_loc not in _VALID_LIM_LOCS:
            raise ValueError(f"invalid lim_loc {self.lim_loc!r}; expected one of {sorted(_VALID_LIM_LOCS)}")
        if self.color is not None:
            object.__setattr__(self, "color", normalize_color(self.color))
        if self.size_pt is not None:
            validate_size_pt(self.size_pt)

    def to_elements(self, style: EqStyle) -> list[ET.Element]:
        eff = style.resolve(size_pt=self.size_pt, color=self.color)
        el = ET.Element(_m("nary"))
        pr = ET.SubElement(el, _m("naryPr"))
        ET.SubElement(pr, _m("chr"), {_m("val"): self.symbol})
        ET.SubElement(pr, _m("limLoc"), {_m("val"): self.lim_loc})
        ET.SubElement(pr, _m("subHide"), {_m("val"): "0" if self.sub_expr is not None else "1"})
        ET.SubElement(pr, _m("supHide"), {_m("val"): "0" if self.sup_expr is not None else "1"})
        pr.append(_make_ctrl_pr(eff))
        sub_el = ET.SubElement(el, _m("sub"))
        if self.sub_expr is not None:
            _append_box_content(sub_el, self.sub_expr, eff)
        sup_el = ET.SubElement(el, _m("sup"))
        if self.sup_expr is not None:
            _append_box_content(sup_el, self.sup_expr, eff)
        e_el = ET.SubElement(el, _m("e"))
        _append_box_content(e_el, self.body, eff)
        return [el]


@dataclass(frozen=True)
class Delimiter(MathNode):
    """OMML stretchy delimiters (``m:d``)."""

    elements: tuple[MathNode, ...]
    beg: str = "("
    end: str = ")"
    sep: str | None = None
    grow: bool = True
    size_pt: float | None = None
    color: str | None = None

    def __post_init__(self) -> None:
        if self.color is not None:
            object.__setattr__(self, "color", normalize_color(self.color))
        if self.size_pt is not None:
            validate_size_pt(self.size_pt)

    def to_elements(self, style: EqStyle) -> list[ET.Element]:
        eff = style.resolve(size_pt=self.size_pt, color=self.color)
        el = ET.Element(_m("d"))
        pr = ET.SubElement(el, _m("dPr"))
        ET.SubElement(pr, _m("begChr"), {_m("val"): self.beg})
        if self.sep is not None:
            ET.SubElement(pr, _m("sepChr"), {_m("val"): self.sep})
        ET.SubElement(pr, _m("endChr"), {_m("val"): self.end})
        ET.SubElement(pr, _m("grow"), {_m("val"): "1" if self.grow else "0"})
        pr.append(_make_ctrl_pr(eff))
        for item in self.elements:
            e_el = ET.SubElement(el, _m("e"))
            _append_box_content(e_el, item, eff)
        return [el]


@dataclass(frozen=True)
class Radical(MathNode):
    """Square root (``m:rad``)."""

    base: MathNode | str
    size_pt: float | None = None
    color: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "base", _coerce_node(self.base))

    def to_elements(self, style: EqStyle) -> list[ET.Element]:
        eff = style.resolve(size_pt=self.size_pt, color=self.color)
        rad = ET.Element(_m("rad"))
        pr = ET.SubElement(rad, _m("radPr"))
        ET.SubElement(pr, _m("degHide"), {_m("val"): "1"})
        pr.append(_make_ctrl_pr(eff))
        ET.SubElement(rad, _m("deg"))
        _append_box_content(ET.SubElement(rad, _m("e")), self.base, eff)
        return [rad]


@dataclass(frozen=True)
class Accent(MathNode):
    """OMML accent (``m:acc``), e.g. hat or vector arrow."""

    base: MathNode
    chr_char: str
    size_pt: float | None = None
    color: str | None = None

    def __post_init__(self) -> None:
        if not self.chr_char:
            raise ValueError("accent character cannot be empty")
        if self.color is not None:
            object.__setattr__(self, "color", normalize_color(self.color))
        if self.size_pt is not None:
            validate_size_pt(self.size_pt)

    def to_elements(self, style: EqStyle) -> list[ET.Element]:
        eff = style.resolve(size_pt=self.size_pt, color=self.color)
        el = ET.Element(_m("acc"))
        pr = ET.SubElement(el, _m("accPr"))
        ET.SubElement(pr, _m("chr"), {_m("val"): self.chr_char})
        pr.append(_make_ctrl_pr(eff))
        e_el = ET.SubElement(el, _m("e"))
        _append_box_content(e_el, self.base, eff)
        return [el]


@dataclass(frozen=True)
class Bar(MathNode):
    """OMML overbar / underbar (``m:bar``)."""

    base: MathNode
    pos: str = "top"
    size_pt: float | None = None
    color: str | None = None

    def __post_init__(self) -> None:
        if self.pos not in ("top", "bot"):
            raise ValueError(f"invalid bar position {self.pos!r}; expected 'top' or 'bot'")
        if self.color is not None:
            object.__setattr__(self, "color", normalize_color(self.color))
        if self.size_pt is not None:
            validate_size_pt(self.size_pt)

    def to_elements(self, style: EqStyle) -> list[ET.Element]:
        eff = style.resolve(size_pt=self.size_pt, color=self.color)
        el = ET.Element(_m("bar"))
        pr = ET.SubElement(el, _m("barPr"))
        ET.SubElement(pr, _m("pos"), {_m("val"): self.pos})
        pr.append(_make_ctrl_pr(eff))
        e_el = ET.SubElement(el, _m("e"))
        _append_box_content(e_el, self.base, eff)
        return [el]


# ---------------------------------------------------------------------------
# Concise composable constructors
# ---------------------------------------------------------------------------

def r(
    text_str: str,
    *,
    sty: str = "i",
    size_pt: float | None = None,
    color: str | None = None,
) -> Run:
    """Math run (defaults to math italic)."""
    return Run(text_str, sty=sty, size_pt=size_pt, color=color)


def op(text_str: str, *, size_pt: float | None = None, color: str | None = None) -> Run:
    """Upright math operator, number, or punctuation run."""
    return Run(text_str, sty="p", size_pt=size_pt, color=color)


def vec(
    text_str: str,
    *,
    italic: bool = True,
    size_pt: float | None = None,
    color: str | None = None,
) -> Run:
    """Bold vector symbol (bold-italic by default, or bold-upright if italic=False)."""
    return Run(text_str, sty="bi" if italic else "b", size_pt=size_pt, color=color)


def group(*items: MathNode | str, size_pt: float | None = None, color: str | None = None) -> Group:
    """Group multiple nodes into a single expression."""
    return Group(tuple(_coerce_node(item) for item in items), size_pt=size_pt, color=color)


def sub(
    base: MathNode | str,
    sub_expr: MathNode | str,
    *,
    size_pt: float | None = None,
    color: str | None = None,
) -> Subscript:
    return Subscript(_coerce_node(base), _coerce_node(sub_expr), size_pt=size_pt, color=color)


def sup(
    base: MathNode | str,
    sup_expr: MathNode | str,
    *,
    size_pt: float | None = None,
    color: str | None = None,
) -> Superscript:
    return Superscript(_coerce_node(base), _coerce_node(sup_expr), size_pt=size_pt, color=color)


def subsup(
    base: MathNode | str,
    sub_expr: MathNode | str,
    sup_expr: MathNode | str,
    *,
    size_pt: float | None = None,
    color: str | None = None,
) -> SubSuperscript:
    return SubSuperscript(
        _coerce_node(base),
        _coerce_node(sub_expr),
        _coerce_node(sup_expr),
        size_pt=size_pt,
        color=color,
    )


def frac(
    num: MathNode | str,
    den: MathNode | str,
    *,
    kind: str = "bar",
    size_pt: float | None = None,
    color: str | None = None,
) -> Fraction:
    return Fraction(_coerce_node(num), _coerce_node(den), kind=kind, size_pt=size_pt, color=color)


def integral(
    body: MathNode | str,
    *,
    lower: MathNode | str | None = None,
    upper: MathNode | str | None = None,
    lim_loc: str = "subSup",
    size_pt: float | None = None,
    color: str | None = None,
) -> Nary:
    return Nary(
        "∫",
        _coerce_node(body),
        sub_expr=_coerce_node(lower) if lower is not None else None,
        sup_expr=_coerce_node(upper) if upper is not None else None,
        lim_loc=lim_loc,
        size_pt=size_pt,
        color=color,
    )


def summation(
    body: MathNode | str,
    *,
    lower: MathNode | str | None = None,
    upper: MathNode | str | None = None,
    lim_loc: str = "undOvr",
    size_pt: float | None = None,
    color: str | None = None,
) -> Nary:
    return Nary(
        "∑",
        _coerce_node(body),
        sub_expr=_coerce_node(lower) if lower is not None else None,
        sup_expr=_coerce_node(upper) if upper is not None else None,
        lim_loc=lim_loc,
        size_pt=size_pt,
        color=color,
    )


def delim(
    *items: MathNode | str,
    beg: str = "(",
    end: str = ")",
    sep: str | None = None,
    grow: bool = True,
    size_pt: float | None = None,
    color: str | None = None,
) -> Delimiter:
    if not items:
        raise ValueError("delim requires at least one body expression")
    return Delimiter(
        tuple(_coerce_node(item) for item in items),
        beg=beg,
        end=end,
        sep=sep,
        grow=grow,
        size_pt=size_pt,
        color=color,
    )


def sqrt(base: MathNode | str, *, size_pt: float | None = None, color: str | None = None) -> Radical:
    return Radical(base, size_pt=size_pt, color=color)


def hat(base: MathNode | str, *, size_pt: float | None = None, color: str | None = None) -> Accent:
    return Accent(_coerce_node(base), "\u0302", size_pt=size_pt, color=color)


def bar(
    base: MathNode | str,
    *,
    pos: str = "top",
    size_pt: float | None = None,
    color: str | None = None,
) -> Bar:
    return Bar(_coerce_node(base), pos=pos, size_pt=size_pt, color=color)


def vec_arrow(base: MathNode | str, *, size_pt: float | None = None, color: str | None = None) -> Accent:
    return Accent(_coerce_node(base), "\u20D7", size_pt=size_pt, color=color)


# ---------------------------------------------------------------------------
# PowerPoint OMML & AlternateContent packaging
# ---------------------------------------------------------------------------

def build_omath(
    *items: MathNode | str,
    size_pt: float = 24.0,
    color: str = "000000",
    font: str = "Cambria Math",
) -> ET.Element:
    """Build an ``<m:oMath>`` element from one or more expression nodes."""
    if not items:
        raise ValueError("build_omath requires at least one expression item")
    style = EqStyle(size_pt=size_pt, color=normalize_color(color), font=font)
    omath = ET.Element(_m("oMath"))
    for item in items:
        _append_box_content(omath, _coerce_node(item), style)
    return omath


# ---------------------------------------------------------------------------
# Slide XML & PPTX zip helpers
# ---------------------------------------------------------------------------

def existing_shape_ids(slide_root) -> set[int]:
    """Return all numeric ``p:cNvPr/@id`` values currently present on a slide."""
    ids: set[int] = set()
    for el in slide_root.iter(_p("cNvPr")):
        raw = el.get("id")
        if raw and raw.isdigit():
            ids.add(int(raw))
    return ids


def next_shape_id(slide_root) -> int:
    """Return the next unused ``cNvPr/@id`` on a slide."""
    ids = existing_shape_ids(slide_root)
    return max(ids, default=1) + 1


def _sync_choice_requires(node, slide_root) -> None:
    """Ensure ``mc:Choice/@Requires`` matches the in-scope prefix for ``NS_A14``."""
    a14_prefix = None
    for prefix, uri in slide_root.nsmap.items():
        if uri == NS_A14 and prefix:
            a14_prefix = prefix
            break
    if not a14_prefix or a14_prefix == "a14":
        return
    for choice in node.iter(_mc("Choice")):
        if choice.get("Requires") == "a14":
            choice.set("Requires", a14_prefix)


def insert_shape(slide_root, shape_el):
    """Insert ``shape_el`` at the end of ``p:cSld/p:spTree`` (before ``p:extLst``) after checking shape IDs."""
    sp_tree = slide_root.find(f"{_p('cSld')}/{_p('spTree')}")
    if sp_tree is None:
        raise ValueError("slide XML does not contain p:cSld/p:spTree")
    used = existing_shape_ids(slide_root)
    incoming = existing_shape_ids(shape_el)
    conflicts = sorted(used & incoming)
    if conflicts:
        raise ValueError(f"shape_id already exists on slide: {conflicts}")
    node = shape_el
    _sync_choice_requires(node, slide_root)
    ext_lst = sp_tree.find(_p("extLst"))
    if ext_lst is not None:
        idx = list(sp_tree).index(ext_lst)
        sp_tree.insert(idx, node)
    else:
        sp_tree.append(node)
    return node


def slide_part_names(pptx_path: str | os.PathLike[str]) -> list[str]:
    """Return slide part paths (e.g. ``ppt/slides/slide1.xml``) in presentation order."""
    with zipfile.ZipFile(pptx_path, "r") as z:
        rels = ET.fromstring(z.read("ppt/_rels/presentation.xml.rels"))
        targets = {rel.get("Id"): rel.get("Target") for rel in rels}
        pres = ET.fromstring(z.read("ppt/presentation.xml"))
        out: list[str] = []
        for sld_id in pres.iter(_p("sldId")):
            rid = sld_id.get(f"{{{NS_R}}}id")
            target = targets[rid]
            if target.startswith("/"):
                out.append(target.lstrip("/"))
            else:
                out.append(f"ppt/{target}")
        return out


def _is_same_path(src: Path, dst: Path) -> bool:
    src_res = src.resolve()
    dst_res = dst.resolve()
    if src_res == dst_res:
        return True
    if src_res.exists() and dst_res.exists():
        return os.path.samefile(src_res, dst_res)
    return False


def patch_slide_in_pptx(
    src_pptx: str | os.PathLike[str],
    dst_pptx: str | os.PathLike[str],
    slide_number: int,
    mutator,
) -> None:
    """Write ``dst_pptx`` as a new candidate file copying all parts from ``src_pptx`` except ``slide_number`` (1-based)."""
    src_path = Path(src_pptx)
    dst_path = Path(dst_pptx)
    if _is_same_path(src_path, dst_path):
        raise ValueError(
            "src_pptx and dst_pptx must be different files; "
            "write to a separate candidate file and install via deck_install.py"
        )
    parts = slide_part_names(src_path)
    if slide_number < 1 or slide_number > len(parts):
        raise IndexError(f"slide_number {slide_number} out of range 1..{len(parts)}")
    target_part = parts[slide_number - 1]
    with zipfile.ZipFile(src_path, "r") as zin:
        # Mutate before creating dst, so a rejected edit leaves no candidate behind.
        patched = mutator(zin.read(target_part))
        if not isinstance(patched, bytes):
            raise TypeError(f"mutator must return bytes, got {type(patched).__name__}")
        zout = zipfile.ZipFile(dst_path, "x")  # raises before the cleanup below if dst exists
        try:
            with zout:
                for info in zin.infolist():
                    data = patched if info.filename == target_part else zin.read(info.filename)
                    zout.writestr(info, data)
        except BaseException:
            dst_path.unlink(missing_ok=True)
            raise


if __name__ == "__main__":
    print(__doc__)
