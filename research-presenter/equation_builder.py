"""Composable native PowerPoint (OMML) equation builder.

Builds valid, editable Office Math Markup Language (OMML) expressions and
PowerPoint ``mc:AlternateContent`` (``a14:m`` Choice + plain-text Fallback)
shapes, using ``lxml`` for namespace-preserving slide XML edits.

Design boundary:
- The caller/agent chooses mathematical meaning, notation, layout, and colors.
- This module performs deterministic OMML/XML construction and safe slide-tree
  insertion without mutating unrelated shapes, relationships, or animations.

Nodes (each also takes ``size_pt=`` and a 6-hex ``color=``, with or without ``#``;
a bare string is a math-italic run)::

    r(t, sty="i")                  # "i" | "p" | "b" | "bi"
    op(t)                          # upright math: operators, numbers, word labels
    text_run(t)                    # normal prose text (m:nor)
    prose(t, bold=False, color=None, size_pt=None)  # Arial run for mixed paragraphs
    vec(t, italic=True)            # bold vector; italic=False for bold upright
    group(*items)
    sub(base, sub)   sup(base, sup)   subsup(base, sub, sup)
    frac(num, den, kind="bar")     # "bar" | "skw" | "lin" | "noBar"
    integral(body, lower=None, upper=None, lim_loc="subSup")
    summation(body, lower=None, upper=None, lim_loc="undOvr")
    delim(*items, beg="(", end=")", sep=None, grow=True)
    hat(base)   bar(base, pos="top")   vec_arrow(base)

Slides::

    append_equation_to_slide_xml(xml, *lines, x=, y=, cx=, cy=, para_align="ctr",
        omath_align="center", size_pt=24.0, color="000000", font="Cambria Math",
        name="Equation", shape_id=None, fallback_text=None) -> (bytes, shape_id)
        # each line is one positional argument (a list of nodes): line1, line2 -- not [line1, line2]
        # para_align: l | ctr | r | just;  omath_align: left | center | right | centerGroup
    append_mixed_to_slide_xml(xml, *paragraphs, x=, y=, cx=, cy=, para_align="l",
        size_pt=20.0, color="000000", font="Arial", math_font="Cambria Math",
        name="MixedText", shape_id=None, fallback_text=None) -> (bytes, shape_id)
        # each paragraph is a sequence of str / prose(...) / [MathNode, ...] inline equations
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

import sys
from pathlib import Path
from lxml import etree as LET

_SKILL_DIR = str(Path(__file__).resolve().parent)
if _SKILL_DIR not in sys.path:
    sys.path.insert(0, _SKILL_DIR)
import tokens  # noqa: E402

NS_A = "http://schemas.openxmlformats.org/drawingml/2006/main"
NS_A14 = "http://schemas.microsoft.com/office/drawing/2010/main"
NS_M = "http://schemas.openxmlformats.org/officeDocument/2006/math"
NS_MC = "http://schemas.openxmlformats.org/markup-compatibility/2006"
NS_P = "http://schemas.openxmlformats.org/presentationml/2006/main"
NS_R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"

_VALID_STYLES = {"i", "p", "b", "bi"}
_VALID_PARA_ALIGN = {"l", "ctr", "r", "just"}
_VALID_OMATH_JC = {"left", "center", "right", "centerGroup"}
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

    def to_plain_text(self) -> str:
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
    normal_text: bool = False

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
        if self.sty != "i" or self.normal_text:
            m_rpr = ET.SubElement(r_el, _m("rPr"))
            if self.normal_text:
                ET.SubElement(m_rpr, _m("nor"))
            if self.sty != "i":
                ET.SubElement(m_rpr, _m("sty"), {_m("val"): self.sty})
        bold = self.sty in ("b", "bi")
        italic = self.sty in ("i", "bi")
        r_el.append(_make_a_rpr(eff, bold=bold, italic=italic))
        t_el = ET.SubElement(r_el, _m("t"))
        if self.text.startswith(" ") or self.text.endswith(" "):
            t_el.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
        t_el.text = self.text
        return [r_el]

    def to_plain_text(self) -> str:
        return self.text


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

    def to_plain_text(self) -> str:
        return "".join(item.to_plain_text() for item in self.items)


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

    def to_plain_text(self) -> str:
        return f"{self.base.to_plain_text()}_{self.sub_expr.to_plain_text()}"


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

    def to_plain_text(self) -> str:
        return f"{self.base.to_plain_text()}^{self.sup_expr.to_plain_text()}"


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

    def to_plain_text(self) -> str:
        return (
            f"{self.base.to_plain_text()}"
            f"_{self.sub_expr.to_plain_text()}"
            f"^{self.sup_expr.to_plain_text()}"
        )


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

    def to_plain_text(self) -> str:
        return f"({self.num.to_plain_text()})/({self.den.to_plain_text()})"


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

    def to_plain_text(self) -> str:
        parts = [self.symbol]
        if self.sub_expr is not None:
            parts.append(f"_{self.sub_expr.to_plain_text()}")
        if self.sup_expr is not None:
            parts.append(f"^{self.sup_expr.to_plain_text()}")
        parts.append(f" {self.body.to_plain_text()}")
        return "".join(parts)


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

    def to_plain_text(self) -> str:
        sep = self.sep or ","
        inner = sep.join(item.to_plain_text() for item in self.elements)
        return f"{self.beg}{inner}{self.end}"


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

    def to_plain_text(self) -> str:
        return f"{self.base.to_plain_text()}{self.chr_char}"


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

    def to_plain_text(self) -> str:
        return f"{self.base.to_plain_text()}\u0304"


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


def text_run(text_str: str, *, size_pt: float | None = None, color: str | None = None) -> Run:
    """Upright normal-text run inside an equation."""
    return Run(text_str, sty="p", size_pt=size_pt, color=color, normal_text=True)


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


def build_omath_para(
    *lines: MathNode | Sequence[MathNode | str],
    align: str = "center",
    size_pt: float = 24.0,
    color: str = "000000",
    font: str = "Cambria Math",
) -> ET.Element:
    """Build an ``<m:oMathPara>`` wrapping one or more ``<m:oMath>`` equations."""
    if align not in _VALID_OMATH_JC:
        raise ValueError(f"invalid m:jc align {align!r}; expected one of {sorted(_VALID_OMATH_JC)}")
    if not lines:
        raise ValueError("build_omath_para requires at least one line")
    para = ET.Element(_m("oMathPara"))
    pr = ET.SubElement(para, _m("oMathParaPr"))
    ET.SubElement(pr, _m("jc"), {_m("val"): align})
    for line in lines:
        if isinstance(line, (MathNode, str)):
            om = build_omath(line, size_pt=size_pt, color=color, font=font)
        elif isinstance(line, Sequence):
            om = build_omath(*line, size_pt=size_pt, color=color, font=font)
        else:
            raise TypeError(f"unsupported equation line type: {type(line).__name__}")
        para.append(om)
    return para


def build_equation_paragraph(
    *lines: MathNode | Sequence[MathNode | str],
    para_align: str = "ctr",
    omath_align: str = "center",
    size_pt: float = 24.0,
    color: str = "000000",
    font: str = "Cambria Math",
) -> ET.Element:
    """Build an ``<a:p>`` containing an ``<a14:m><m:oMathPara>...</m:oMathPara></a14:m>``."""
    if para_align not in _VALID_PARA_ALIGN:
        raise ValueError(
            f"invalid a:pPr algn {para_align!r}; expected one of {sorted(_VALID_PARA_ALIGN)}"
        )
    p_el = ET.Element(_a("p"))
    ET.SubElement(p_el, _a("pPr"), {"algn": para_align})
    a14_m = ET.SubElement(p_el, _a14("m"))
    a14_m.append(
        build_omath_para(
            *lines,
            align=omath_align,
            size_pt=size_pt,
            color=color,
            font=font,
        )
    )
    end_pr = ET.SubElement(p_el, _a("endParaRPr"), {"lang": "en-US", "sz": str(validate_size_pt(size_pt))})
    fill = ET.SubElement(end_pr, _a("solidFill"))
    ET.SubElement(fill, _a("srgbClr"), {"val": normalize_color(color)})
    return p_el


def _plain_text_for_lines(lines: Sequence[MathNode | Sequence[MathNode | str]]) -> str:
    rendered: list[str] = []
    for line in lines:
        if isinstance(line, (MathNode, str)):
            rendered.append(_coerce_node(line).to_plain_text())
        elif isinstance(line, Sequence):
            rendered.append("".join(_coerce_node(item).to_plain_text() for item in line))
        else:
            raise TypeError(f"unsupported equation line type: {type(line).__name__}")
    return "\n".join(rendered)


def _make_base_sp(
    *,
    shape_id: int,
    name: str,
    x: int,
    y: int,
    cx: int,
    cy: int,
) -> tuple[ET.Element, ET.Element]:
    sp = ET.Element(_p("sp"))
    nv = ET.SubElement(sp, _p("nvSpPr"))
    ET.SubElement(nv, _p("cNvPr"), {"id": str(shape_id), "name": name})
    ET.SubElement(nv, _p("cNvSpPr"), {"txBox": "1"})
    ET.SubElement(nv, _p("nvPr"))
    sp_pr = ET.SubElement(sp, _p("spPr"))
    xfrm = ET.SubElement(sp_pr, _a("xfrm"))
    ET.SubElement(xfrm, _a("off"), {"x": str(x), "y": str(y)})
    ET.SubElement(xfrm, _a("ext"), {"cx": str(cx), "cy": str(cy)})
    prst = ET.SubElement(sp_pr, _a("prstGeom"), {"prst": "rect"})
    ET.SubElement(prst, _a("avLst"))
    ET.SubElement(sp_pr, _a("noFill"))
    tx_body = ET.SubElement(sp, _p("txBody"))
    ET.SubElement(tx_body, _a("bodyPr"), {"wrap": "none"})
    ET.SubElement(tx_body, _a("lstStyle"))
    return sp, tx_body


def build_equation_shape(
    *lines: MathNode | Sequence[MathNode | str],
    shape_id: int,
    name: str = "Equation",
    x: int,
    y: int,
    cx: int,
    cy: int,
    para_align: str = "ctr",
    omath_align: str = "center",
    size_pt: float = 24.0,
    color: str = "000000",
    font: str = "Cambria Math",
    fallback_text: str | None = None,
) -> ET.Element:
    """Build a ``mc:AlternateContent`` native PowerPoint equation shape.

    Choice holds the editable ``a14:m`` OMML equation; Fallback holds a plain
    text box with the same ``shape_id`` and geometry.
    """
    if shape_id <= 0:
        raise ValueError(f"shape_id must be positive, got {shape_id}")
    norm_color = normalize_color(color)
    ac = ET.Element(_mc("AlternateContent"))

    choice = ET.SubElement(ac, _mc("Choice"), {"Requires": "a14"})
    sp_choice, tx_choice = _make_base_sp(
        shape_id=shape_id, name=name, x=x, y=y, cx=cx, cy=cy
    )
    tx_choice.append(
        build_equation_paragraph(
            *lines,
            para_align=para_align,
            omath_align=omath_align,
            size_pt=size_pt,
            color=norm_color,
            font=font,
        )
    )
    choice.append(sp_choice)

    fallback = ET.SubElement(ac, _mc("Fallback"))
    sp_fb, tx_fb = _make_base_sp(
        shape_id=shape_id, name=name, x=x, y=y, cx=cx, cy=cy
    )
    fb_text = fallback_text if fallback_text is not None else _plain_text_for_lines(lines)
    for fb_line in fb_text.split("\n"):
        p_fb = ET.SubElement(tx_fb, _a("p"))
        ET.SubElement(p_fb, _a("pPr"), {"algn": para_align})
        r_fb = ET.SubElement(p_fb, _a("r"))
        r_fb.append(_make_a_rpr(EqStyle(size_pt=size_pt, color=norm_color, font="Arial")))
        t_fb = ET.SubElement(r_fb, _a("t"))
        t_fb.text = fb_line
    fallback.append(sp_fb)

    return ac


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


def _to_lxml_if_needed(slide_root, shape_el):
    if isinstance(slide_root, LET._Element) and not isinstance(shape_el, LET._Element):
        return LET.fromstring(ET.tostring(shape_el, encoding="utf-8"))
    return shape_el


def _sync_choice_requires(node, slide_root) -> None:
    """Ensure ``mc:Choice/@Requires`` matches the in-scope prefix for ``NS_A14``."""
    if not isinstance(slide_root, LET._Element):
        return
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
    node = _to_lxml_if_needed(slide_root, shape_el)
    _sync_choice_requires(node, slide_root)
    ext_lst = sp_tree.find(_p("extLst"))
    if ext_lst is not None:
        idx = list(sp_tree).index(ext_lst)
        sp_tree.insert(idx, node)
    else:
        sp_tree.append(node)
    return node


def append_equation_to_slide_xml(
    slide_xml: bytes,
    *lines: MathNode | Sequence[MathNode | str],
    name: str = "Equation",
    x: int,
    y: int,
    cx: int,
    cy: int,
    shape_id: int | None = None,
    para_align: str = "ctr",
    omath_align: str = "center",
    size_pt: float = 24.0,
    color: str = "000000",
    font: str = "Cambria Math",
    fallback_text: str | None = None,
    role: str | None = None,
) -> tuple[bytes, int]:
    """Parse ``slide_xml`` preserving namespaces, append a native equation shape, and return ``(xml_bytes, shape_id)``."""
    if role is not None:
        tokens.validate_size_for_role(size_pt, role)
    root = LET.fromstring(slide_xml)
    used = existing_shape_ids(root)
    if shape_id is not None:
        if shape_id in used:
            raise ValueError(f"shape_id {shape_id} already exists on slide")
        sid = shape_id
    else:
        sid = max(used, default=1) + 1
    eq_shape = build_equation_shape(
        *lines,
        shape_id=sid,
        name=name,
        x=x,
        y=y,
        cx=cx,
        cy=cy,
        para_align=para_align,
        omath_align=omath_align,
        size_pt=size_pt,
        color=color,
        font=font,
        fallback_text=fallback_text,
    )
    insert_shape(root, eq_shape)
    return LET.tostring(root, encoding="utf-8", xml_declaration=True), sid


@dataclass(frozen=True)
class ProseRun:
    """Styled Arial text run for ``append_mixed_to_slide_xml``."""
    text: str
    bold: bool = False
    color: str | None = None
    size_pt: float | None = None


def prose(
    text: str,
    *,
    bold: bool = False,
    color: str | None = None,
    size_pt: float | None = None,
) -> ProseRun:
    """Return a styled Arial run for use inside ``append_mixed_to_slide_xml``."""
    return ProseRun(text=text, bold=bold, color=color, size_pt=size_pt)


def build_mixed_shape(
    *paragraphs: Sequence[str | ProseRun | Sequence[MathNode | str]],
    shape_id: int,
    name: str = "MixedText",
    x: int,
    y: int,
    cx: int,
    cy: int,
    para_align: str = "l",
    size_pt: float = 20.0,
    color: str = "000000",
    font: str = "Arial",
    math_font: str = "Cambria Math",
    fallback_text: str | None = None,
) -> ET.Element:
    """Build a ``mc:AlternateContent`` shape mixing Arial prose runs and inline OMML equations."""
    if shape_id <= 0:
        raise ValueError(f"shape_id must be positive, got {shape_id}")
    if para_align not in _VALID_PARA_ALIGN:
        raise ValueError(f"para_align must be one of {sorted(_VALID_PARA_ALIGN)}, got {para_align!r}")
    if not paragraphs:
        raise ValueError("at least one paragraph is required")
    norm_color = normalize_color(color)

    ac = ET.Element(_mc("AlternateContent"))
    choice = ET.SubElement(ac, _mc("Choice"), {"Requires": "a14"})
    sp_choice, tx_choice = _make_base_sp(shape_id=shape_id, name=name, x=x, y=y, cx=cx, cy=cy)
    tx_choice.find(_a("bodyPr")).attrib.update({"wrap": "square", "lIns": "0", "tIns": "0", "rIns": "0", "bIns": "0"})

    fb_lines: list[str] = []
    for para in paragraphs:
        p = ET.SubElement(tx_choice, _a("p"))
        ET.SubElement(p, _a("pPr"), {"algn": para_align})
        fb_parts: list[str] = []
        for seg in para:
            if isinstance(seg, str):
                seg = ProseRun(text=seg)
            if isinstance(seg, ProseRun):
                r = ET.SubElement(p, _a("r"))
                r_color = normalize_color(seg.color) if seg.color is not None else norm_color
                r_size = seg.size_pt if seg.size_pt is not None else size_pt
                r_pr = _make_a_rpr(EqStyle(size_pt=r_size, color=r_color, font=font))
                if seg.bold:
                    r_pr.set("b", "1")
                r.append(r_pr)
                t = ET.SubElement(r, _a("t"))
                t.text = seg.text
                fb_parts.append(seg.text)
            elif isinstance(seg, Sequence):
                m_el = ET.SubElement(p, _a14("m"))
                m_el.append(
                    build_omath_para(
                        seg, align="left", size_pt=size_pt, color=norm_color, font=math_font
                    )
                )
                fb_parts.append(_plain_text_for_lines([seg]))
            else:
                raise TypeError(f"unsupported paragraph segment: {type(seg).__name__}")
        ET.SubElement(p, _a("endParaRPr"), {"lang": "en-US", "sz": str(int(round(size_pt * 100)))})
        fb_lines.append("".join(fb_parts))
    choice.append(sp_choice)
    if sp_choice.find(f".//{_a14('m')}") is None:
        return sp_choice

    fallback = ET.SubElement(ac, _mc("Fallback"))
    sp_fb, tx_fb = _make_base_sp(shape_id=shape_id, name=name, x=x, y=y, cx=cx, cy=cy)
    tx_fb.find(_a("bodyPr")).attrib.update({"wrap": "square", "lIns": "0", "tIns": "0", "rIns": "0", "bIns": "0"})
    fb_text = fallback_text if fallback_text is not None else "\n".join(fb_lines)
    for fb_line in fb_text.split("\n"):
        p_fb = ET.SubElement(tx_fb, _a("p"))
        ET.SubElement(p_fb, _a("pPr"), {"algn": para_align})
        r_fb = ET.SubElement(p_fb, _a("r"))
        r_fb.append(_make_a_rpr(EqStyle(size_pt=size_pt, color=norm_color, font=font)))
        t_fb = ET.SubElement(r_fb, _a("t"))
        t_fb.text = fb_line
    fallback.append(sp_fb)
    return ac


def append_mixed_to_slide_xml(
    slide_xml: bytes,
    *paragraphs: Sequence[str | ProseRun | Sequence[MathNode | str]],
    name: str = "MixedText",
    x: int,
    y: int,
    cx: int,
    cy: int,
    shape_id: int | None = None,
    para_align: str = "l",
    size_pt: float = 20.0,
    color: str = "000000",
    font: str = "Arial",
    math_font: str = "Cambria Math",
    fallback_text: str | None = None,
    role: str | None = None,
) -> tuple[bytes, int]:
    """Parse ``slide_xml``, append a mixed Arial + inline OMML equation shape, and return ``(xml_bytes, shape_id)``."""
    if role is not None:
        tokens.validate_size_for_role(size_pt, role)
    root = LET.fromstring(slide_xml)
    used = existing_shape_ids(root)
    if shape_id is not None:
        if shape_id in used:
            raise ValueError(f"shape_id {shape_id} already exists on slide")
        sid = shape_id
    else:
        sid = max(used, default=1) + 1
    mixed_shape = build_mixed_shape(
        *paragraphs,
        shape_id=sid,
        name=name,
        x=x,
        y=y,
        cx=cx,
        cy=cy,
        para_align=para_align,
        size_pt=size_pt,
        color=color,
        font=font,
        math_font=math_font,
        fallback_text=fallback_text,
    )
    insert_shape(root, mixed_shape)
    return LET.tostring(root, encoding="utf-8", xml_declaration=True), sid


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
