"""Test helper: run slide_builder calls on raw slide XML."""
from pathlib import Path
import sys
from types import SimpleNamespace

from lxml import etree

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import slide_builder as sb  # noqa: E402


def edit(xml, fn):
    """fn(slide) on the slide in ``xml`` (bytes). Returns (new bytes, what fn returned)."""
    root = etree.fromstring(xml)
    out = fn(sb.Slide(SimpleNamespace(_element=root)))
    return etree.tostring(root, encoding='utf-8', xml_declaration=True), out


def equation(xml, markup, x, y, w, **kw):
    """Add ``markup`` at EMU coordinates. Returns (bytes, shape id)."""
    return edit(xml, lambda s: s.text(markup, x / 360000, y / 360000, w / 360000, **kw))
