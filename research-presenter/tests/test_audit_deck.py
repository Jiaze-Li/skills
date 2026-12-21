"""audit_deck: inherited sizes, grey text, build entries and series checks, on slides of template.pptx."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import equation_builder as eb  # noqa: E402


def box(sid, text, rpr='sz="2000"', y=2000000, lst='', fit='', x=500000, cx=3000000):
    return ('<p:sp><p:nvSpPr><p:cNvPr id="%d" name="Box %d"/><p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr>'
            '<p:spPr><a:xfrm><a:off x="%d" y="%d"/><a:ext cx="%d" cy="500000"/></a:xfrm></p:spPr>'
            '<p:txBody><a:bodyPr>%s</a:bodyPr><a:lstStyle>%s</a:lstStyle><a:p><a:r><a:rPr %s/><a:t>%s</a:t></a:r></a:p></p:txBody></p:sp>'
            % (sid, sid, x, y, cx, fit, lst, rpr, text))


def grey_box(sid, text, fill):
    return ('<p:sp><p:nvSpPr><p:cNvPr id="%d" name="Grey %d"/><p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr>'
            '<p:spPr><a:xfrm><a:off x="500000" y="2000000"/><a:ext cx="3000000" cy="500000"/></a:xfrm></p:spPr>'
            '<p:txBody><a:bodyPr/><a:lstStyle/><a:p><a:r><a:rPr sz="2000"><a:solidFill>%s</a:solidFill></a:rPr>'
            '<a:t>%s</a:t></a:r></a:p></p:txBody></p:sp>' % (sid, sid, fill, text))


def picture(sid, x, y, w, h):
    return ('<p:pic><p:nvPicPr><p:cNvPr id="%d" name="Pic %d"/><p:cNvPicPr/><p:nvPr/></p:nvPicPr><p:blipFill/>'
            '<p:spPr><a:xfrm><a:off x="%d" y="%d"/><a:ext cx="%d" cy="%d"/></a:xfrm><a:prstGeom prst="rect"/></p:spPr></p:pic>'
            % (sid, sid, x, y, w, h))


def run_audit(shapes='', timing='', slide=4):
    """Add shapes (and a p:timing) to slide 4 of the template and audit that slide."""
    def mutate(xml):
        xml = xml.decode()
        xml = xml.replace('</p:spTree>', shapes + '</p:spTree>', 1)
        if timing:
            xml = xml.replace('</p:clrMapOvr>', '</p:clrMapOvr>' + timing, 1)
        return xml.encode()
    with tempfile.TemporaryDirectory() as d:
        dst = Path(d) / 'deck.pptx'
        eb.patch_slide_in_pptx(ROOT / 'template.pptx', dst, slide, mutate)
        out = subprocess.run([sys.executable, str(ROOT / 'audit_deck.py'), str(dst), str(slide)],
                             capture_output=True, text=True)
    return out.returncode, out.stdout


class CitationTests(unittest.TestCase):
    def test_paper_across_runs_with_body_text(self):
        def run(text, attrs):
            return ('<a:r><a:rPr sz="1200" %s><a:latin typeface="Arial"/></a:rPr>'
                    '<a:t>%s</a:t></a:r>' % (attrs, text))
        paper = (run('Sala &amp; Gambardella, ', '') + run('Phys. Rev. ', 'i="1"')
                 + run('Research', 'i="1"') + run(' 4', 'b="1"') + run(', 033037 (2022).', ''))
        shape = box(50, 'Measured value').replace('</a:p>', paper + '</a:p>')
        code, out = run_audit(shape)
        self.assertEqual(code, 0, out)
        code, out = run_audit(shape.replace('i="1"', 'i="0"').replace('b="1"', 'b="0"'))
        self.assertIn('italicize journal', out)
        self.assertIn('bold volume', out)

    def test_inconsistent_sources(self):
        code, out = run_audit(box(50, 'G. Sala &amp; P. Gambardella, PRR 4, 033037, 2022.')
                              + box(51, 'response-letter Fig. R7b, e. doi.org/10.1103/test'))
        self.assertEqual(code, 1, out)
        for error in ('without initials', 'Phys. Rev. Research', 'year in parentheses',
                      '12 pt Arial', 'Response Letter Fig. R7b,e', 'link the DOI'):
            self.assertIn(error, out)

    def test_common_physics_text_is_not_a_citation(self):
        code, out = run_audit(box(50, 'At 10 K, see Fig. 3 and Eq. 1 for the fit.'))
        self.assertEqual(code, 0, out)


class TemplateTests(unittest.TestCase):
    def test_template_is_clean_with_inherited_sizes_and_theme_fonts(self):
        out = subprocess.run([sys.executable, str(ROOT / 'audit_deck.py'), str(ROOT / 'template.pptx')],
                             capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stdout)
        self.assertNotIn('without explicit size', out.stdout)
        self.assertNotIn('+mj-lt', out.stdout)            # theme font resolved to Arial
        self.assertIn("title 'Outline'", out.stdout)     # placeholder title found through its layout


class InheritedSizeTests(unittest.TestCase):
    def test_text_box_without_size_inherits_the_deck_default(self):
        code, out = run_audit(box(50, 'plain label', rpr='lang="en-US"'))
        self.assertEqual(code, 0, out)
        self.assertIn('18.0 pt (inherited) text', out)

    def test_size_from_the_shape_list_style_is_used(self):
        lst = '<a:lvl1pPr><a:defRPr sz="1000"/></a:lvl1pPr>'
        code, out = run_audit(box(50, 'tiny label', rpr='lang="en-US"', lst=lst))
        self.assertEqual(code, 1)
        self.assertIn('text 10.0 pt (inherited)', out)

    def test_autofit_shrink_counts(self):
        code, out = run_audit(box(50, 'shrunk text', fit='<a:normAutofit fontScale="50000"/>'))
        self.assertEqual(code, 1)
        self.assertIn('10.0 pt (autofit-shrunk)', out)


class GreyTests(unittest.TestCase):
    def test_grey_variants_are_problems(self):
        for fill in ('<a:srgbClr val="7F7F7F"/>',
                     '<a:schemeClr val="tx1"><a:lumMod val="50000"/><a:lumOff val="50000"/></a:schemeClr>',
                     '<a:schemeClr val="bg1"><a:lumMod val="65000"/></a:schemeClr>'):
            code, out = run_audit(grey_box(50, 'citation', fill))
            self.assertEqual(code, 1, fill)
            self.assertIn('grey text', out)

    def test_black_near_black_and_colours_are_fine(self):
        for fill in ('<a:srgbClr val="000000"/>', '<a:srgbClr val="E97132"/>',
                     '<a:schemeClr val="tx1"><a:lumMod val="95000"/><a:lumOff val="5000"/></a:schemeClr>',
                     '<a:schemeClr val="tx2"/>'):
            code, out = run_audit(grey_box(50, 'citation', fill))
            self.assertNotIn('grey text', out, fill)


BOX = box(50, 'Key step')


def timing(effect_attrs, bld):
    return ('<p:timing><p:tnLst><p:par><p:cTn id="1" dur="indefinite" restart="never" nodeType="tmRoot"><p:childTnLst>'
            '<p:seq concurrent="1" nextAc="seek"><p:cTn id="2" dur="indefinite" nodeType="mainSeq"><p:childTnLst>'
            '<p:par><p:cTn id="3" fill="hold"><p:stCondLst><p:cond delay="indefinite"/></p:stCondLst><p:childTnLst>'
            '<p:par><p:cTn id="4" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst><p:childTnLst>'
            '<p:par><p:cTn id="5" presetID="1" presetClass="entr" presetSubtype="0" fill="hold" %s nodeType="clickEffect">'
            '<p:stCondLst><p:cond delay="0"/></p:stCondLst><p:childTnLst><p:set><p:cBhvr><p:cTn id="6" dur="1" fill="hold">'
            '<p:stCondLst><p:cond delay="0"/></p:stCondLst></p:cTn><p:tgtEl><p:spTgt spid="50"/></p:tgtEl>'
            '<p:attrNameLst><p:attrName>style.visibility</p:attrName></p:attrNameLst></p:cBhvr><p:to><p:strVal val="visible"/></p:to>'
            '</p:set></p:childTnLst></p:cTn></p:par></p:childTnLst></p:cTn></p:par></p:childTnLst></p:cTn></p:par>'
            '</p:childTnLst></p:cTn></p:seq></p:childTnLst></p:cTn></p:par></p:tnLst>%s</p:timing>' % (effect_attrs, bld))


class BuildEntryTests(unittest.TestCase):
    def test_grouped_effect_without_build_entry_is_a_problem(self):
        code, out = run_audit(BOX, timing('grpId="0"', ''))
        self.assertEqual(code, 1)
        self.assertIn('no matching p:bldP', out)

    def test_matching_entry_or_no_group_id_is_fine(self):
        for attrs, bld in (('grpId="0"', '<p:bldLst><p:bldP spid="50" grpId="0" animBg="1"/></p:bldLst>'),
                           ('', '')):                     # PowerPoint itself writes some effects without grpId
            code, out = run_audit(BOX, timing(attrs, bld))
            self.assertEqual(code, 0, out)
            self.assertIn('1 click(s), 1 effect(s)', out)


class TypedMathTests(unittest.TestCase):
    def test_typed_subscript_and_greek_math_in_plain_text_are_flagged(self):
        for txt in ('T_int: transparency', 'σ_OH: conductivity', 'λ_SL: conversion', 't2g–eg mixing at EF', '1.3 (ħ/2e) S/cm'):
            code, out = run_audit(box(50, txt))
            self.assertEqual(code, 1, txt)
            self.assertIn('math symbols typed as plain text', out)

    def test_prose_inside_equation_is_flagged(self):
        with tempfile.TemporaryDirectory() as d:
            dst = Path(d) / 'deck.pptx'
            def mutate(xml):
                out, _ = eb.append_equation_to_slide_xml(
                    xml, [eb.sub('σ', eb.op('OH')), eb.text_run(': conductivity')],
                    x=500000, y=2000000, cx=3000000, cy=500000, size_pt=14.0, color='000000')
                return out
            eb.patch_slide_in_pptx(ROOT / 'template.pptx', dst, 4, mutate)
            out = subprocess.run([sys.executable, str(ROOT / 'audit_deck.py'), str(dst), '4'],
                                 capture_output=True, text=True)
            self.assertEqual(out.returncode, 1, out.stdout)
            self.assertIn('prose text inside equation', out.stdout)

    def test_unprefixed_jc_val_is_flagged(self):
        with tempfile.TemporaryDirectory() as d:
            dst = Path(d) / 'deck.pptx'
            def mutate(xml):
                out, _ = eb.append_equation_to_slide_xml(
                    xml, [eb.sub('H', eb.op('k'))],
                    x=500000, y=2000000, cx=1000000, cy=500000, size_pt=20.0, color='000000')
                return out.decode().replace('m:val="center"', 'val="center"').encode()
            eb.patch_slide_in_pptx(ROOT / 'template.pptx', dst, 4, mutate)
            out = subprocess.run([sys.executable, str(ROOT / 'audit_deck.py'), str(dst), '4'],
                                 capture_output=True, text=True)
            self.assertEqual(out.returncode, 1, out.stdout)
            self.assertIn('m:jc missing m:val', out.stdout)


class WipeDirectionTests(unittest.TestCase):
    def wipe(self, subtype, filt):
        t = timing('presetID="22" grpId="0"', '<p:bldLst><p:bldP spid="50" grpId="0" animBg="1"/></p:bldLst>')
        t = t.replace('presetID="1" ', '').replace('presetSubtype="0"', 'presetSubtype="%s"' % subtype)
        return t.replace('</p:set>', '</p:set><p:animEffect transition="in" filter="%s"><p:cBhvr><p:cTn id="7" dur="500"/>'
                         '<p:tgtEl><p:spTgt spid="50"/></p:tgtEl></p:cBhvr></p:animEffect>' % filt)

    def test_powerpoint_pairs_pass_and_a_contradicting_filter_is_a_problem(self):
        for sub, filt in (('1', 'wipe(up)'), ('8', 'wipe(left)')):
            code, out = run_audit(BOX, self.wipe(sub, filt))
            self.assertEqual(code, 0, out)
        code, out = run_audit(BOX, self.wipe('1', 'wipe(down)'))
        self.assertEqual(code, 1)
        self.assertIn('plays in the wrong direction', out)


class SeriesTests(unittest.TestCase):
    W, H, Y = 2500000, 2000000, 2500000

    def row(self, widths, gaps, x0=600000):
        out, x = [], x0
        for i, w in enumerate(widths):
            out.append(picture(60 + i, x, self.Y, w, self.H))
            x += w + (gaps[i] if i < len(gaps) else 0)
        return ''.join(out)

    def test_equal_row_has_no_note(self):
        code, out = run_audit(self.row([self.W] * 3, [300000, 300000]))
        self.assertNotIn('row of', out)

    def test_unequal_sizes_and_gaps_are_notes_not_problems(self):
        code, out = run_audit(self.row([self.W, self.W, int(self.W * 1.06)], [300000, 500000]))
        self.assertEqual(code, 0, out)
        self.assertIn('row of 3 pictures with unequal sizes', out)
        self.assertIn('row of 3 pictures with unequal gaps', out)

    def test_a_wide_gap_splits_the_row_and_unlike_sizes_are_not_a_series(self):
        code, out = run_audit(self.row([self.W, self.W, self.W], [300000, 2000000]))
        self.assertNotIn('row of', out)
        code, out = run_audit(self.row([self.W, int(self.W * 1.5), self.W], [300000, 300000]))
        self.assertNotIn('row of', out)


class ImageTextTests(unittest.TestCase):
    def test_tiny_baked_text_in_image_is_a_problem(self):
        import shutil
        import zipfile
        if not shutil.which('tesseract'):
            self.skipTest('tesseract not installed')
        try:
            from PIL import Image, ImageDraw, ImageFont
        except ImportError:
            self.skipTest('PIL not installed')

        def make_deck(dst, text_px):
            with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as tf:
                img_path = Path(tf.name)
            try:
                im = Image.new('RGB', (900, 600), (255, 255, 255))
                draw = ImageDraw.Draw(im)
                try:
                    font = ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial.ttf', text_px)
                except OSError:
                    font = ImageFont.load_default()
                draw.text((80, 220), 'Sample label', fill=(0, 0, 0), font=font)
                im.save(img_path, format='PNG')
                img_bytes = img_path.read_bytes()
            finally:
                img_path.unlink(missing_ok=True)

            pic_xml = (
                '<p:pic><p:nvPicPr><p:cNvPr id="70" name="TestImg"/><p:cNvPicPr/><p:nvPr/></p:nvPicPr>'
                '<p:blipFill><a:blip r:embed="rId99"/><a:stretch><a:fillRect/></a:stretch></p:blipFill>'
                '<p:spPr><a:xfrm><a:off x="500000" y="2000000"/><a:ext cx="4572000" cy="3048000"/></a:xfrm>'
                '<a:prstGeom prst="rect"/></p:spPr></p:pic>'
            )
            with zipfile.ZipFile(ROOT / 'template.pptx', 'r') as zin, zipfile.ZipFile(dst, 'w') as zout:
                for item in zin.infolist():
                    data = zin.read(item.filename)
                    if item.filename == 'ppt/slides/slide30.xml':
                        data = data.decode().replace('</p:spTree>', pic_xml + '</p:spTree>', 1).encode()
                    elif item.filename == 'ppt/slides/_rels/slide30.xml.rels':
                        rel = '<Relationship Id="rId99" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="../media/test_img.png"/>'
                        data = data.decode().replace('</Relationships>', rel + '</Relationships>', 1).encode()
                    zout.writestr(item, data)
                zout.writestr('ppt/media/test_img.png', img_bytes)

        with tempfile.TemporaryDirectory() as d:
            tiny_deck = Path(d) / 'tiny.pptx'
            make_deck(tiny_deck, 20)   # 20 px / 600 px * 240 pt / 0.72 ≈ 8.0-9.0 pt
            out = subprocess.run([sys.executable, str(ROOT / 'audit_deck.py'), str(tiny_deck), '4'],
                                 capture_output=True, text=True)
            self.assertEqual(out.returncode, 1, out.stdout)
            self.assertIn('tiny text baked into image', out.stdout)

            big_deck = Path(d) / 'big.pptx'
            make_deck(big_deck, 64)    # ~25+ pt on slide
            out2 = subprocess.run([sys.executable, str(ROOT / 'audit_deck.py'), str(big_deck), '4'],
                                  capture_output=True, text=True)
            self.assertEqual(out2.returncode, 0, out2.stdout)
            self.assertNotIn('tiny text baked into image', out2.stdout)


class DiagramHardGateTests(unittest.TestCase):
    def test_thin_arrow_flagged_and_builder_arrow_passes(self):
        import diagram_builder as db
        with tempfile.TemporaryDirectory() as d:
            dst = Path(d) / 'arr.pptx'
            eb.patch_slide_in_pptx(
                ROOT / 'template.pptx', dst, 4,
                lambda xml: db.append_arrow(xml, 1000000, 2000000, 3000000, 2000000, role='callout')[0],
            )
            out = subprocess.run([sys.executable, str(ROOT / 'audit_deck.py'), str(dst), '4'],
                                 capture_output=True, text=True)
            self.assertEqual(out.returncode, 0, out.stdout)

            # Thin arrow (0.75 pt) must fail
            dst_thin = Path(d) / 'thin.pptx'
            thin_cxn = (
                '<p:cxnSp><p:nvCxnSpPr><p:cNvPr id="88" name="ThinArrow"/><p:cNvCxnSpPr/><p:nvPr/></p:nvCxnSpPr>'
                '<p:spPr><a:xfrm><a:off x="1000000" y="2000000"/><a:ext cx="1500000" cy="0"/></a:xfrm>'
                '<a:prstGeom prst="straightConnector1"><a:avLst/></a:prstGeom>'
                '<a:ln w="9525"><a:solidFill><a:srgbClr val="E97132"/></a:solidFill>'
                '<a:tailEnd type="triangle"/></a:ln></p:spPr></p:cxnSp>'
            )
            eb.patch_slide_in_pptx(
                ROOT / 'template.pptx', dst_thin, 4,
                lambda xml: xml.decode().replace('</p:spTree>', thin_cxn + '</p:spTree>', 1).encode(),
            )
            out2 = subprocess.run([sys.executable, str(ROOT / 'audit_deck.py'), str(dst_thin), '4'],
                                  capture_output=True, text=True)
            self.assertEqual(out2.returncode, 1, out2.stdout)
            self.assertIn('ThinArrow', out2.stdout)

    def test_overlapping_equation_and_mixed_text_flagged(self):
        with tempfile.TemporaryDirectory() as d:
            dst = Path(d) / 'ov.pptx'
            def mutate(xml):
                xml, _ = eb.append_equation_to_slide_xml(
                    xml, [eb.sub('H', eb.op('DL'))],
                    x=1000000, y=3000000, cx=3000000, cy=500000, size_pt=20.0)
                xml, _ = eb.append_mixed_to_slide_xml(
                    xml, [eb.prose('Below line', size_pt=20.0)],
                    x=1000000, y=3200000, cx=3000000, cy=400000, size_pt=20.0)
                return xml
            eb.patch_slide_in_pptx(ROOT / 'template.pptx', dst, 4, mutate)
            out = subprocess.run([sys.executable, str(ROOT / 'audit_deck.py'), str(dst), '4'],
                                 capture_output=True, text=True)
            self.assertEqual(out.returncode, 1, out.stdout)
            self.assertIn('overlapping boxes', out.stdout)

    def test_builder_rejects_small_body_label(self):
        import diagram_builder as db
        with self.assertRaises(ValueError):
            db.append_label(b'<p:sld xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
                            b'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"><p:cSld><p:spTree/></p:cSld></p:sld>',
                            'Too small', 0, 0, 1000000, 300000, role='body', size_pt=16.0)

    def test_tall_fraction_overlap_caught_even_if_xml_cy_is_small(self):
        with tempfile.TemporaryDirectory() as d:
            dst = Path(d) / 'frac_ov.pptx'
            def mutate(xml):
                xml, _ = eb.append_equation_to_slide_xml(
                    xml, [eb.frac('a', 'b')],
                    x=1000000, y=3000000, cx=3000000, cy=250000, size_pt=20.0)
                xml, _ = eb.append_mixed_to_slide_xml(
                    xml, [eb.prose('Next line', size_pt=18.0)],
                    x=1000000, y=3400000, cx=3000000, cy=300000, size_pt=18.0)
                return xml
            eb.patch_slide_in_pptx(ROOT / 'template.pptx', dst, 4, mutate)
            out = subprocess.run([sys.executable, str(ROOT / 'audit_deck.py'), str(dst), '4'],
                                 capture_output=True, text=True)
            self.assertEqual(out.returncode, 1, out.stdout)
            self.assertIn('overlapping boxes', out.stdout)

    def test_stack_vertical_refuses_overflow(self):
        import diagram_builder as db
        slots = db.stack_vertical(5000000, 6200000, [400000, 300000, 300000], gap=60000)
        self.assertEqual(len(slots), 3)
        with self.assertRaises(ValueError):
            db.stack_vertical(5000000, 5800000, [400000, 300000, 300000], gap=60000)

    def test_dead_zone_15_to_19_pt_explicit_text_is_flagged(self):
        code, out = run_audit(box(50, 'Mid size', rpr='sz="1600"'))
        self.assertEqual(code, 1, out)
        self.assertIn('dead zone 15-19 pt', out)
        code, out = run_audit(box(50, 'Remark', rpr='sz="1400"'))
        self.assertEqual(code, 0, out)
        code, out = run_audit(box(50, 'Body', rpr='sz="2000"'))
        self.assertEqual(code, 0, out)

    def test_dashed_arrow_passes_audit(self):
        import diagram_builder as db
        with tempfile.TemporaryDirectory() as d:
            dst = Path(d) / 'dash.pptx'
            eb.patch_slide_in_pptx(
                ROOT / 'template.pptx', dst, 4,
                lambda xml: db.append_arrow(xml, 1000000, 2000000, 3000000, 2600000, role='callout', dashed=True)[0],
            )
            out = subprocess.run([sys.executable, str(ROOT / 'audit_deck.py'), str(dst), '4'],
                                 capture_output=True, text=True)
            self.assertEqual(out.returncode, 0, out.stdout)

    def test_stacked_fraction_width_uses_max_not_sum(self):
        with tempfile.TemporaryDirectory() as d:
            dst = Path(d) / 'frac_w.pptx'
            def mutate(xml):
                line = [
                    'A', eb.delim('H'), eb.op(' = '),
                    eb.frac(
                        eb.group(eb.sub('R', eb.op('AHE')), eb.sub('H', eb.op('DL'))),
                        eb.group(eb.op('2'), eb.delim('H', eb.op('+'), eb.sub('H', 'k'))),
                    ),
                    eb.op(' + '), eb.sub('R', eb.op('ONE')), 'H', eb.op(' + '), eb.sub('R', eb.op('ther')),
                ]
                xml, _ = eb.append_equation_to_slide_xml(
                    xml, line, x=6650000, y=5000000, cx=4850000, cy=600000, size_pt=20.0, role='body')
                return xml
            eb.patch_slide_in_pptx(ROOT / 'template.pptx', dst, 4, mutate)
            out = subprocess.run([sys.executable, str(ROOT / 'audit_deck.py'), str(dst), '4'],
                                 capture_output=True, text=True)
            self.assertEqual(out.returncode, 0, out.stdout)
            self.assertNotIn('may overflow the right edge', out.stdout)

    def test_cramped_vertical_gap_between_boxes_is_flagged(self):
        with tempfile.TemporaryDirectory() as d:
            dst_cramped = Path(d) / 'cramped.pptx'
            def mutate_cramped(xml):
                xml, _ = eb.append_equation_to_slide_xml(
                    xml, [eb.sub('H', eb.op('DL'))],
                    x=1000000, y=3000000, cx=3000000, cy=400000, size_pt=20.0, role='body')
                xml, _ = eb.append_mixed_to_slide_xml(
                    xml, [eb.prose('Below line', size_pt=20.0)],
                    x=1000000, y=3460000, cx=3000000, cy=360000, size_pt=20.0, role='body')
                return xml
            eb.patch_slide_in_pptx(ROOT / 'template.pptx', dst_cramped, 4, mutate_cramped)
            out = subprocess.run([sys.executable, str(ROOT / 'audit_deck.py'), str(dst_cramped), '4'],
                                 capture_output=True, text=True)
            self.assertEqual(out.returncode, 1, out.stdout)
            self.assertIn('cramped boxes', out.stdout)

            dst_ok = Path(d) / 'ok_gap.pptx'
            def mutate_ok(xml):
                xml, _ = eb.append_equation_to_slide_xml(
                    xml, [eb.sub('H', eb.op('DL'))],
                    x=1000000, y=3000000, cx=3000000, cy=400000, size_pt=20.0, role='body')
                xml, _ = eb.append_mixed_to_slide_xml(
                    xml, [eb.prose('Below line', size_pt=20.0)],
                    x=1000000, y=3560000, cx=3000000, cy=360000, size_pt=20.0, role='body')
                return xml
            eb.patch_slide_in_pptx(ROOT / 'template.pptx', dst_ok, 4, mutate_ok)
            out2 = subprocess.run([sys.executable, str(ROOT / 'audit_deck.py'), str(dst_ok), '4'],
                                  capture_output=True, text=True)
            self.assertEqual(out2.returncode, 0, out2.stdout)
            self.assertNotIn('cramped boxes', out2.stdout)

    def test_nary_undovr_is_taller_than_subsup(self):
        with tempfile.TemporaryDirectory() as d:
            def make_nary(dst, lim_loc):
                def mutate(xml):
                    xml, _ = eb.append_equation_to_slide_xml(
                        xml, [eb.summation('x', lower='i', lim_loc=lim_loc)],
                        x=1000000, y=3000000, cx=3000000, cy=400000, size_pt=20.0, role='body')
                    # Gap: 3750000 - 3000000 = 750000 EMU -> subSup (2.2*20*12700=558800) leaves 191200 OK;
                    # undOvr (3.0*20*12700=762000) leaves negative -> flagged!
                    xml, _ = eb.append_mixed_to_slide_xml(
                        xml, [eb.prose('Below', size_pt=20.0)],
                        x=1000000, y=3750000, cx=3000000, cy=360000, size_pt=20.0, role='body')
                    return xml
                eb.patch_slide_in_pptx(ROOT / 'template.pptx', dst, 4, mutate)

            d_und = Path(d) / 'undovr.pptx'
            make_nary(d_und, 'undOvr')
            out_und = subprocess.run([sys.executable, str(ROOT / 'audit_deck.py'), str(d_und), '4'],
                                     capture_output=True, text=True)
            self.assertEqual(out_und.returncode, 1, out_und.stdout)
            self.assertIn('cramped boxes', out_und.stdout)

            d_sub = Path(d) / 'subsup.pptx'
            make_nary(d_sub, 'subSup')
            out_sub = subprocess.run([sys.executable, str(ROOT / 'audit_deck.py'), str(d_sub), '4'],
                                     capture_output=True, text=True)
            self.assertEqual(out_sub.returncode, 0, out_sub.stdout)


if __name__ == '__main__':
    unittest.main()
