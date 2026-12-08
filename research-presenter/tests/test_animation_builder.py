"""animation_builder: generated p:timing structure, and a template sample that audits clean."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

from lxml import etree as LET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import animation_builder as ab  # noqa: E402
import equation_builder as eb  # noqa: E402

P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
NS = ('xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
      'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
      'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"')


def text_sp(sid, paras=("text",)):
    ps = "".join('<a:p><a:r><a:rPr sz="2000"/><a:t>%s</a:t></a:r></a:p>' % t for t in paras)
    return ('<p:sp><p:nvSpPr><p:cNvPr id="%d" name="T%d"/><p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr>'
            '<p:spPr><a:xfrm><a:off x="500000" y="2000000"/><a:ext cx="1000000" cy="500000"/></a:xfrm></p:spPr>'
            '<p:txBody><a:bodyPr/><a:lstStyle/>%s</p:txBody></p:sp>' % (sid, sid, ps))


def pic(sid):
    return ('<p:pic><p:nvPicPr><p:cNvPr id="%d" name="P%d"/><p:cNvPicPr/><p:nvPr/></p:nvPicPr><p:blipFill/>'
            '<p:spPr><a:xfrm><a:off x="500000" y="3000000"/><a:ext cx="1000000" cy="500000"/></a:xfrm></p:spPr></p:pic>' % (sid, sid))


def slide(*shapes, tail='<p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr>'):
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><p:sld %s><p:cSld><p:spTree>'
            '<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr/>%s'
            '</p:spTree></p:cSld>%s</p:sld>' % (NS, "".join(shapes), tail)).encode()


def effect_nodes(xml):
    root = LET.fromstring(xml)
    return [c for c in root.iter(P + "cTn") if c.get("presetClass")]


class StructureTests(unittest.TestCase):
    def test_sequential_wipes_in_one_click_then_a_second_click(self):
        seq = ab.Sequence().click(ab.wipe(2), ab.wipe(3)).click(ab.fade(4))
        xml = ab.set_timing(slide(text_sp(2), text_sp(3), pic(4)), seq)
        nodes = effect_nodes(xml)
        self.assertEqual([n.get("nodeType") for n in nodes], ["clickEffect", "afterEffect", "clickEffect"])
        self.assertEqual([n.get("presetID") for n in nodes], ["22", "22", "10"])
        self.assertEqual(nodes[0].get("presetSubtype"), "1")          # "From Top" ...
        # ... paired with the filter PowerPoint itself writes for it (wipe(down) plays bottom-up)
        self.assertEqual(nodes[0].find(".//" + P + "animEffect").get("filter"), "wipe(up)")
        # the second wipe's slot starts when the first ends
        slots = [n.getparent().getparent().getparent() for n in nodes]
        delays = [s.find(P + "stCondLst/" + P + "cond").get("delay") for s in slots]
        self.assertEqual(delays, ["0", "500", "0"])
        self.assertEqual(ab.summarize(xml), [
            ["click", [[(2, "wipe-down", None)], [(3, "wipe-down", None)]]],
            ["click", [[(4, "fade", None)]]],
        ])
        root = LET.fromstring(xml)
        ids = [c.get("id") for c in root.iter(P + "cTn")]
        self.assertEqual(len(ids), len(set(ids)))
        # text shapes get a build entry; the picture does not
        self.assertEqual(sorted((b.get("spid"), b.get("grpId")) for b in root.iter(P + "bldP")), [("2", "0"), ("3", "0")])
        self.assertTrue(all(n.get("grpId") == "0" for n in nodes))

    def test_with_previous_group_and_custom_durations(self):
        seq = ab.Sequence().click([ab.wipe(2, "right", dur_ms=300), ab.fade(3, dur_ms=800)], ab.appear(4))
        xml = ab.set_timing(slide(text_sp(2), text_sp(3), pic(4)), seq)
        nodes = effect_nodes(xml)
        self.assertEqual([n.get("nodeType") for n in nodes], ["clickEffect", "withEffect", "afterEffect"])
        third_slot = nodes[2].getparent().getparent().getparent()
        self.assertEqual(third_slot.find(P + "stCondLst/" + P + "cond").get("delay"), "800")
        self.assertEqual(nodes[0].get("presetSubtype"), "8")
        self.assertEqual(nodes[0].find(".//" + P + "animEffect").get("filter"), "wipe(left)")

    def test_paragraph_reveal_and_auto_start(self):
        sp = text_sp(2, ("line 0", "", "line 2"))
        seq = ab.Sequence().auto(ab.appear(2, paragraph=0)).click(ab.wipe(2, paragraph=2))
        xml = ab.set_timing(slide(sp), seq)
        root = LET.fromstring(xml)
        first = root.find(".//" + P + "cTn[@nodeType='mainSeq']/" + P + "childTnLst/" + P + "par/" + P + "cTn")
        conds = first.find(P + "stCondLst")
        self.assertEqual([c.get("evt") for c in conds], [None, "onBegin"])
        self.assertEqual(conds[1].find(P + "tn").get("val"), "2")
        self.assertEqual([n.get("nodeType") for n in effect_nodes(xml)], ["afterEffect", "clickEffect"])
        self.assertEqual([(b.get("spid"), b.get("build")) for b in root.iter(P + "bldP")], [("2", "p")])
        self.assertEqual(ab.summarize(xml)[1], ["click", [[(2, "wipe-down", 2)]]])

    def test_exit_gets_its_own_build_group(self):
        seq = ab.Sequence().click(ab.fade(2)).click(ab.fade(2, exit=True))
        xml = ab.set_timing(slide(text_sp(2)), seq)
        nodes = effect_nodes(xml)
        self.assertEqual([(n.get("presetClass"), n.get("grpId")) for n in nodes], [("entr", "0"), ("exit", "1")])
        root = LET.fromstring(xml)
        self.assertEqual(sorted(b.get("grpId") for b in root.iter(P + "bldP")), ["0", "1"])
        self.assertEqual(ab.summarize(xml)[1], ["click", [[(2, "fade-exit", None)]]])

    def test_timing_goes_after_clrMapOvr_and_before_extLst_and_the_rest_is_kept(self):
        tail = ('<p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr>'
                '<p:extLst><p:ext uri="{X}"><p:dummy/></p:ext></p:extLst>')
        src = slide(text_sp(2), tail=tail)
        xml = ab.set_timing(src, ab.Sequence().click(ab.fade(2)))
        root = LET.fromstring(xml)
        self.assertEqual([c.tag.split("}")[1] for c in root], ["cSld", "clrMapOvr", "timing", "extLst"])
        self.assertEqual(LET.tostring(root.find(P + "cSld")), LET.tostring(LET.fromstring(src).find(P + "cSld")))

    def test_refusals(self):
        base = slide(text_sp(2, ("a", "b")), pic(3))
        cases = [
            (ab.Sequence().click(ab.fade(9)), "not a shape"),
            (ab.Sequence().click(ab.fade(2, paragraph=2)), "paragraph"),
            (ab.Sequence().click(ab.fade(2)).click(ab.fade(2, paragraph=0)), "mixed"),
        ]
        for seq, msg in cases:
            with self.assertRaisesRegex(ValueError, msg):
                ab.set_timing(base, seq)
        once = ab.set_timing(base, ab.Sequence().click(ab.fade(2)))
        with self.assertRaisesRegex(ValueError, "replace=True"):
            ab.set_timing(once, ab.Sequence().click(ab.fade(3)))
        again = ab.set_timing(once, ab.Sequence().click(ab.fade(3)), replace=True)
        self.assertEqual(ab.summarize(again), [["click", [[(3, "fade", None)]]]])
        for bad in (lambda: ab.wipe(2, "diagonal"), lambda: ab.fade(0), lambda: ab.fade(2, dur_ms=0),
                    lambda: ab.Sequence().click(), lambda: ab.Sequence().click(ab.fade(2)).auto(ab.fade(3))):
            with self.assertRaises((ValueError, TypeError)):
                bad()


class TemplateSampleTests(unittest.TestCase):
    """A content slide from template.pptx with two equations and two clicks, the first with two sequential wipes."""

    def test_sample_slide_audits_clean(self):
        with tempfile.TemporaryDirectory() as d:
            dst = Path(d) / "sample.pptx"
            build_sample(dst)
            with zipfile.ZipFile(dst) as z:
                part = eb.slide_part_names(dst)[3]
                xml = z.read(part)
            self.assertEqual([k for k, _ in ab.summarize(xml)], ["click", "click"])
            self.assertEqual(len(ab.summarize(xml)[0][1]), 2)
            out = subprocess.run([sys.executable, str(ROOT / "audit_deck.py"), str(dst), "4"],
                                 capture_output=True, text=True)
            self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
            self.assertIn("2 click(s), 3 effect(s)", out.stdout)


def build_sample(dst):
    """Slide 4 of the template plus a two-line derivation revealed top-down, then the key sentence."""
    line1 = [eb.sub("f", eb.op("0")), eb.op(" → "), eb.sup("f", eb.group(eb.op("("), "n", eb.op(")")))]
    line2 = [eb.sub("j", "y"), eb.op(" ∝ "), eb.sup("E", eb.op("3"))]

    def mutate(xml):
        xml, a = eb.append_equation_to_slide_xml(xml, line1, x=900000, y=2200000, cx=6000000, cy=700000, size_pt=24)
        xml, b = eb.append_equation_to_slide_xml(xml, line2, x=900000, y=3100000, cx=6000000, cy=700000, size_pt=24)
        seq = ab.Sequence().click(ab.wipe(a, "down"), ab.wipe(b, "down")).click(ab.fade(4))
        return ab.set_timing(xml, seq)

    eb.patch_slide_in_pptx(ROOT / "template.pptx", dst, 4, mutate)


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1].endswith(".pptx"):
        build_sample(sys.argv[1])  # python3 tests/test_animation_builder.py OUT.pptx: write the sample for inspection
    else:
        unittest.main()
