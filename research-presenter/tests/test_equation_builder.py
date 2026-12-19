"""Offline regression tests for equation_builder.py."""
from pathlib import Path
import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import xml.etree.ElementTree as ET
import zipfile

ROOT = Path(__file__).resolve().parents[1]

def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod

eb = _load("equation_builder")

M = f"{{{eb.NS_M}}}"
A = f"{{{eb.NS_A}}}"
A14 = f"{{{eb.NS_A14}}}"
MC = f"{{{eb.NS_MC}}}"
P = f"{{{eb.NS_P}}}"


def _minimal_pptx(path: Path, *, with_timing: bool = False) -> None:
    ns = (
        f'xmlns:a="{eb.NS_A}" xmlns:p="{eb.NS_P}" xmlns:r="{eb.NS_R}" '
        f'xmlns:mc="{eb.NS_MC}" xmlns:a14="{eb.NS_A14}" xmlns:m="{eb.NS_M}"'
    )
    timing = (
        '<p:timing><p:tnLst><p:par><p:cTn id="1" dur="indefinite" nodeType="tmRoot">'
        '<p:childTnLst><p:seq concurrent="1" nextAc="seek"><p:cTn id="2" dur="indefinite" nodeType="mainSeq">'
        '<p:childTnLst><p:par><p:cTn id="3" fill="hold"><p:stCondLst><p:cond delay="indefinite"/></p:stCondLst>'
        '<p:childTnLst><p:par><p:cTn id="4" presetID="10" presetClass="entr" presetSubtype="0" '
        'fill="hold" nodeType="clickEffect"><p:stCondLst><p:cond delay="0"/></p:stCondLst>'
        '<p:childTnLst><p:set><p:cBhvr><p:cTn id="5" dur="1" fill="hold"><p:stCondLst><p:cond delay="0"/>'
        '</p:stCondLst></p:cTn><p:tgtEl><p:spTgt spid="2"/></p:tgtEl></p:cBhvr></p:set>'
        '</p:childTnLst></p:cTn></p:par></p:childTnLst></p:cTn></p:par></p:childTnLst></p:cTn></p:seq>'
        '</p:childTnLst></p:cTn></p:par></p:tnLst></p:timing>'
        if with_timing
        else ""
    )
    slide_xml = (
        f"<p:sld {ns}><p:cSld><p:spTree>"
        "<p:nvGrpSpPr><p:cNvPr id=\"1\" name=\"\"/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>"
        "<p:grpSpPr/>"
        '<p:sp><p:nvSpPr><p:cNvPr id="2" name="ExistingBox"/><p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr>'
        '<p:spPr><a:xfrm><a:off x="600000" y="1600000"/><a:ext cx="3000000" cy="600000"/></a:xfrm>'
        '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr>'
        '<p:txBody><a:bodyPr/><a:lstStyle/><a:p><a:r><a:rPr sz="2000">'
        '<a:solidFill><a:srgbClr val="000000"/></a:solidFill>'
        '<a:latin typeface="Arial"/></a:rPr><a:t>Keep me</a:t></a:r></a:p></p:txBody></p:sp>'
        f"</p:spTree></p:cSld>{timing}</p:sld>"
    )
    with zipfile.ZipFile(path, "w") as z:
        z.writestr(
            "ppt/presentation.xml",
            f'<p:presentation {ns}><p:sldIdLst><p:sldId id="256" r:id="rId1"/></p:sldIdLst></p:presentation>',
        )
        z.writestr(
            "ppt/_rels/presentation.xml.rels",
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Target="slides/slide1.xml"/></Relationships>',
        )
        z.writestr("ppt/slides/slide1.xml", slide_xml)


class EquationBuilderTests(unittest.TestCase):
    def test_representative_research_notations_and_style_propagation(self):
        # E_y^{3ω}
        e_y_3w = eb.subsup("E", "y", eb.group(eb.op("3"), "ω"))
        # Ω_{n,c} in orange
        omega_nc = eb.sub("Ω", eb.group("n", eb.op(","), "c"), color="#E97132")
        # Partial derivative fraction ∂f_n / ∂k_x
        partial_frac = eb.frac(
            eb.group(eb.op("∂"), eb.sub("f", "n")),
            eb.group(eb.op("∂"), eb.sub("k", "x")),
        )
        # Integral with nested sub/sup and vector
        integ = eb.integral(
            eb.group(eb.sub("f", eb.op("0")), "Ω", eb.op(" d"), eb.vec("k")),
            lower="BZ",
        )
        # Sum with limits
        total = eb.summation(
            eb.sub(eb.vec("j"), "n"),
            lower=eb.group("n", eb.op("="), eb.op("1")),
            upper=eb.op("∞"),
        )
        # Hat, bar, vec_arrow, delimiter
        decorated = eb.delim(
            eb.hat("H"),
            eb.bar("v"),
            eb.vec_arrow("r"),
            beg="[",
            end="]",
            sep=",",
        )

        om = eb.build_omath(
            e_y_3w,
            eb.op(" ∝ "),
            omega_nc,
            eb.op(" + "),
            partial_frac,
            eb.op(" + "),
            integ,
            eb.op(" + "),
            total,
            eb.op(" + "),
            decorated,
            size_pt=24,
            color="000000",
        )

        self.assertEqual(om.tag, f"{M}oMath")
        self.assertIsNotNone(om.find(f".//{M}sSubSup"))
        self.assertIsNotNone(om.find(f".//{M}f"))
        self.assertGreaterEqual(len(om.findall(f".//{M}nary")), 2)
        self.assertIsNotNone(om.find(f".//{M}d"))
        self.assertGreaterEqual(len(om.findall(f".//{M}acc")), 2)
        self.assertIsNotNone(om.find(f".//{M}bar"))

        # All runs carry explicit size 2400 and Cambria Math font
        for m_r in om.findall(f".//{M}r"):
            a_rpr = m_r.find(f"{A}rPr")
            self.assertIsNotNone(a_rpr)
            self.assertEqual(a_rpr.get("sz"), "2400")
            self.assertEqual(a_rpr.find(f"{A}latin").get("typeface"), "Cambria Math")

        # Term-level color override propagates to base AND subscript of Ω_{n,c}
        sub_el = om.findall(f".//{M}sSub")[0]
        colors = [c.get("val") for c in sub_el.findall(f".//{A}srgbClr")]
        self.assertTrue(colors)
        self.assertTrue(all(c == "E97132" for c in colors))

        # Vector bold-italic style present
        stys = [s.get(f"{M}val") for s in om.findall(f".//{M}sty")]
        self.assertIn("bi", stys)
        self.assertIn("p", stys)

    def test_alternate_content_packaging_and_slide_audit(self):
        eq_expr = [
            eb.sub(eb.vec("j"), "y"),
            eb.op(" = "),
            eb.integral(
                eb.group(
                    eb.frac(eb.op("∂"), eb.group(eb.op("∂"), eb.sub("k", "x"))),
                    eb.sub("f", eb.op("0")),
                    eb.op(" "),
                    eb.sub("Ω", eb.group("n", eb.op(","), "c")),
                ),
                lower="BZ",
            ),
            eb.op(" "),
            eb.sup(eb.vec("E"), eb.group(eb.op("3"), "ω")),
        ]

        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "src.pptx"
            dst = Path(td) / "dst.pptx"
            _minimal_pptx(src, with_timing=True)

            def mutator(slide_xml: bytes) -> bytes:
                out, sid = eb.append_equation_to_slide_xml(
                    slide_xml,
                    eq_expr,
                    name="EqMain",
                    x=1000000,
                    y=2500000,
                    cx=6000000,
                    cy=900000,
                    size_pt=24,
                    color="1F4E79",
                )
                self.assertEqual(sid, 3)
                return out

            eb.patch_slide_in_pptx(str(src), str(dst), 1, mutator)

            proc = subprocess.run(
                [sys.executable, str(ROOT / "audit_deck.py"), str(dst), "1"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stdout + proc.stderr)
            self.assertIn("0 problem(s)", proc.stdout)

            with zipfile.ZipFile(dst, "r") as z:

                root = ET.fromstring(z.read("ppt/slides/slide1.xml"))
                ac = root.find(f".//{MC}AlternateContent")
                self.assertIsNotNone(ac)
                choice = ac.find(f"{MC}Choice")
                fb = ac.find(f"{MC}Fallback")
                self.assertIsNotNone(choice)
                self.assertIsNotNone(fb)
                self.assertEqual(choice.get("Requires"), "a14")
                self.assertEqual(
                    choice.find(f".//{P}cNvPr").get("id"),
                    fb.find(f".//{P}cNvPr").get("id"),
                )
                self.assertIsNotNone(choice.find(f".//{A14}m/{M}oMathPara/{M}oMath"))
                # Existing timing target spid="2" preserved
                tgt = root.find(f".//{P}timing//{P}spTgt")
                self.assertIsNotNone(tgt)
                self.assertEqual(tgt.get("spid"), "2")

    def test_explicit_validation_errors(self):
        with self.assertRaises(ValueError):
            eb.build_equation_paragraph(eb.r("x"), para_align="c")
        with self.assertRaises(ValueError):
            eb.build_omath_para(eb.r("x"), align="ctr")
        with self.assertRaises(ValueError):
            eb.r("x", color="not-a-color")
        with self.assertRaises(ValueError):
            eb.r("x", size_pt=0)
        with self.assertRaises(TypeError):
            eb.sub("x", 123)  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            eb.delim()

    def test_patch_slide_in_pptx_rejects_same_file_and_aliases(self):
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "deck.pptx"
            _minimal_pptx(src)
            original = src.read_bytes()
            link = Path(td) / "alias.pptx"
            os.symlink(src, link)
            rel_alias = Path(td) / "." / "deck.pptx"

            for target in (src, link, rel_alias):
                with self.assertRaises(ValueError):
                    eb.patch_slide_in_pptx(str(src), str(target), 1, lambda b: b)
                self.assertEqual(src.read_bytes(), original)

    def test_append_equation_preserves_namespace_prefixes_and_ignorable(self):
        slide_xml = (
            b'<?xml version="1.0" encoding="utf-8"?>'
            b'<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
            b'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
            b'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
            b'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" '
            b'xmlns:p14="http://schemas.microsoft.com/office/powerpoint/2010/main" '
            b'mc:Ignorable="p14">'
            b'<p:cSld><p:spTree>'
            b'<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
            b'<p:grpSpPr/>'
            b'<mc:AlternateContent><mc:Choice Requires="p14">'
            b'<p14:creationId val="12345"/>'
            b'</mc:Choice></mc:AlternateContent>'
            b'</p:spTree></p:cSld></p:sld>'
        )
        out, sid = eb.append_equation_to_slide_xml(
            slide_xml,
            eb.sub("E", "y"),
            x=800000,
            y=2000000,
            cx=2000000,
            cy=600000,
        )
        self.assertEqual(sid, 2)
        text = out.decode("utf-8")
        self.assertIn('xmlns:p14="http://schemas.microsoft.com/office/powerpoint/2010/main"', text)
        self.assertIn('mc:Ignorable="p14"', text)
        self.assertIn('Requires="p14"', text)
        self.assertIn("<p14:creationId", text)

    def test_explicit_shape_id_conflict_is_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "src.pptx"
            _minimal_pptx(src)
            with zipfile.ZipFile(src, "r") as z:
                slide_xml = z.read("ppt/slides/slide1.xml")

            with self.assertRaises(ValueError):
                eb.append_equation_to_slide_xml(
                    slide_xml,
                    eb.r("x"),
                    shape_id=2,
                    x=800000,
                    y=2000000,
                    cx=2000000,
                    cy=600000,
                )

            root = ET.fromstring(slide_xml)
            dup_shape = eb.build_equation_shape(
                eb.r("x"),
                shape_id=2,
                x=800000,
                y=2000000,
                cx=2000000,
                cy=600000,
            )
            with self.assertRaises(ValueError):
                eb.insert_shape(root, dup_shape)

    def test_patch_slide_in_pptx_refuses_to_overwrite_existing_target(self):
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "src.pptx"
            dst = Path(td) / "existing_formal.pptx"
            _minimal_pptx(src)
            dst.write_bytes(b"precious-formal-deck")

            with self.assertRaises(FileExistsError):
                eb.patch_slide_in_pptx(str(src), str(dst), 1, lambda b: b)
            self.assertEqual(dst.read_bytes(), b"precious-formal-deck")

    def test_patch_slide_in_pptx_failing_mutator_leaves_no_candidate(self):
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "src.pptx"
            dst = Path(td) / "candidate.pptx"
            _minimal_pptx(src)

            def boom(_xml):
                raise ValueError("bad equation")

            with self.assertRaises(ValueError):
                eb.patch_slide_in_pptx(str(src), str(dst), 1, boom)
            self.assertFalse(dst.exists())
            # returning the (bytes, shape_id) tuple is rejected before any file is written
            with self.assertRaises(TypeError):
                eb.patch_slide_in_pptx(str(src), str(dst), 1, lambda b: (b, 2))
            self.assertFalse(dst.exists())
            eb.patch_slide_in_pptx(str(src), str(dst), 1, lambda b: b)
            self.assertTrue(zipfile.is_zipfile(dst))

    def test_patch_slide_in_pptx_removes_partial_candidate_on_write_error(self):
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "src.pptx"
            dst = Path(td) / "candidate.pptx"
            _minimal_pptx(src)
            with mock.patch.object(zipfile.ZipFile, "writestr", side_effect=OSError("disk full")):
                with self.assertRaises(OSError):
                    eb.patch_slide_in_pptx(str(src), str(dst), 1, lambda b: b)
            self.assertFalse(dst.exists())

    def test_math_alphanumeric_greek_is_rejected(self):
        # italic omega, bold capital omega, bold-italic omega, italic pi symbol variant
        for ch in ("\U0001D714", "\U0001D6C0", "\U0001D74E", "\U0001D71B"):
            with self.assertRaisesRegex(ValueError, "plain"):
                eb.r(ch)
            with self.assertRaisesRegex(ValueError, "plain"):
                eb.sub("E", "x" + ch)
        # plain Greek, Latin math letters and h-bar stay accepted
        for ok in ("\u03c9", "\u03a9", "\U0001D452", "\u0127"):
            eb.r(ok)

    def test_a14_custom_prefix_requires_and_extlst_insertion_order(self):
        slide_xml = (
            b'<?xml version="1.0" encoding="utf-8"?>'
            b'<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
            b'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
            b'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
            b'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" '
            b'xmlns:x14="http://schemas.microsoft.com/office/drawing/2010/main">'
            b'<p:cSld><p:spTree>'
            b'<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
            b'<p:grpSpPr/>'
            b'<p:extLst><p:ext uri="{00000000-0000-0000-0000-000000000000}"/></p:extLst>'
            b'</p:spTree></p:cSld></p:sld>'
        )
        out, _sid = eb.append_equation_to_slide_xml(
            slide_xml,
            eb.sub("E", "y"),
            x=800000,
            y=2000000,
            cx=2000000,
            cy=600000,
        )
        root = ET.fromstring(out)
        text = out.decode("utf-8")
        # Requires must reference the declared x14 prefix, not an undeclared a14
        self.assertIn('Requires="x14"', text)
        self.assertNotIn('Requires="a14"', text)
        # p:extLst must remain the last child of p:spTree
        sp_tree = root.find(f"{P}cSld/{P}spTree")
        children = list(sp_tree)
        self.assertEqual(children[-1].tag, f"{P}extLst")
        self.assertEqual(children[-2].tag, f"{MC}AlternateContent")

    def test_append_mixed_to_slide_xml_and_audit(self):
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "src.pptx"
            dst = Path(td) / "dst.pptx"
            _minimal_pptx(src)

            def mutator(xml: bytes) -> bytes:
                out, sid = eb.append_mixed_to_slide_xml(
                    xml,
                    [eb.prose("In-plane ", bold=True, color="1F3864"), [eb.sub("H", eb.op("k"))], " saturation"],
                    ["Second line with ", [eb.sub("t", eb.op("2g")), eb.op("–"), eb.sub("e", eb.op("g"))]],
                    x=800000,
                    y=2000000,
                    cx=5000000,
                    cy=900000,
                    size_pt=20.0,
                )
                self.assertEqual(sid, 3)
                return out

            eb.patch_slide_in_pptx(str(src), str(dst), 1, mutator)
            proc = subprocess.run(
                [sys.executable, str(ROOT / "audit_deck.py"), str(dst), "1"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stdout + proc.stderr)
            self.assertIn("0 problem(s)", proc.stdout)

            with zipfile.ZipFile(dst, "r") as z:
                root = ET.fromstring(z.read("ppt/slides/slide1.xml"))
                choice = root.find(f".//{MC}Choice")
                self.assertIsNotNone(choice)
                self.assertEqual(len(choice.findall(f".//{A14}m/{M}oMathPara/{M}oMath")), 2)
                for jc in choice.iter(f"{M}jc"):
                    self.assertIn(f"{M}val", jc.attrib)

    def test_append_mixed_prose_only_returns_plain_sp(self):
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "src.pptx"
            dst = Path(td) / "dst.pptx"
            _minimal_pptx(src)

            def mutator(xml: bytes) -> bytes:
                out, sid = eb.append_mixed_to_slide_xml(
                    xml,
                    [eb.prose("Heading", bold=True)],
                    ["Plain text only"],
                    x=800000, y=2000000, cx=4000000, cy=800000, size_pt=20.0,
                )
                self.assertEqual(sid, 3)
                return out

            eb.patch_slide_in_pptx(str(src), str(dst), 1, mutator)
            with zipfile.ZipFile(dst, "r") as z:
                root = ET.fromstring(z.read("ppt/slides/slide1.xml"))
                self.assertIsNone(root.find(f".//{MC}AlternateContent"))
            proc = subprocess.run([sys.executable, str(ROOT / "audit_deck.py"), str(dst), "1"],
                                  capture_output=True, text=True, check=False)
            self.assertEqual(proc.returncode, 0, msg=proc.stdout + proc.stderr)


if __name__ == "__main__":
    unittest.main()
