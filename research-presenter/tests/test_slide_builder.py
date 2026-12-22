"""slide_builder, mathtext and layouts: a finished slide always passes the audit; wrong input is refused while building."""
from pathlib import Path
import sys
import tempfile
import unittest

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import animation_builder as ab  # noqa: E402
import audit_deck  # noqa: E402
import deck_install  # noqa: E402
import layouts  # noqa: E402
import mathtext  # noqa: E402
import slide_builder as sb  # noqa: E402

A, M, A14, MC, P = sb.A, sb.M, sb.A14, sb.MC, sb.P


class TypedMathTests(unittest.TestCase):
    def test_math_is_recognised(self):
        for t in ('σ_xy = 5 S/cm', 'E = ρ j', 'j = sigma E', 'V3w ~ I^3', 'Eyω', 'n = 10²⁰ cm⁻³', 'μ0H = 2 T', 'χ⁽³⁾ ∝ α',
                  'k·p model', 'E_{y}', 'f0 = 1/(exp(x)+1)', 'Δρ/ρ', 'βxyz', 'R² = 0.99', 'T = 300 K', 'T < 50 K', '𝐸 field',
                  'x=0.3 doping', 't2g–eg', '10^-2', 'θ–2θ scan', 'ħ/2e'):
            self.assertTrue(mathtext.typed_math(t), t)

    def test_words_units_and_formulas_are_not(self):
        for t in ('H₂O', 'SrTiO₃ spacer', 'β-Ga₂O₃ film', 'α-W', '5 μΩ cm', '10 S/cm', 'about 3 cm⁻³', '5 nm Pt', '~3× lower',
                  '0.12 ± 0.03', 'In-plane Pt · 300 K', 'SHC ≈ −7', 'A/m', 'I agree', '5 nm Pt / 2 nm Co',
                  'Fig. 2a,b (2021)', 'see run_3w.py', 'μm-scale', 'La₀.₇Sr₀.₃MnO₃', 'd–p hopping', '15 kΩ',
                  'Q1 / RELIABILITY', 'p-type', 'current (mA)', 'M–H loops', 'Sala & Gambardella, Phys. Rev. Research 4, 033037 (2022)'):
            self.assertEqual(mathtext.typed_math(t), [], t)


class MarkupTests(unittest.TestCase):
    def test_latex_errors_are_refused(self):
        for src in (r'\foo', 'x_', '{a', r'\int', 'a}', 'a_b_c', ''):
            with self.assertRaises(ValueError, msg=src):
                mathtext.parse_latex(src)

    def test_bold_colour_and_math_combine(self):
        (segs,) = mathtext.parse_markup('a **b** {orange|c $E_x$} d')
        self.assertEqual([(s[0], s[2], s[3]) for s in segs],
                         [('text', False, None), ('text', True, None), ('text', False, None), ('text', False, 'orange'),
                          ('math', False, 'orange'), ('text', False, None)])

    def test_unclosed_marks_and_typed_math_are_refused(self):
        for t in ('**a', '{orange|a', '$E_x', 'field E_x', '{pink|a}'):
            with self.assertRaises(ValueError, msg=t):
                mathtext.parse_markup(t)
        self.assertEqual(mathtext.parse_markup('at `T = 300 K`')[0][1][1], 'T = 300 K')


class SlideTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.d = Path(self.dir.name)
        self.wide, self.tall = self.d / 'wide.png', self.d / 'tall.png'
        Image.new('RGB', (1200, 700), '#dde6ee').save(self.wide)
        Image.new('RGB', (700, 700), '#dde6ee').save(self.tall)
        self.deck = sb.Deck(ROOT / 'template.pptx')

    def new(self, title='A title'):
        return self.deck.new_slide('01 / TEST', title)

    def assert_clean(self):
        out = self.d / 'out.pptx'
        self.deck.save(out)
        slides, deck_problems, _ = audit_deck.audit_file(out, range(6, len(self.deck.prs.slides) + 1), skip=['image-ocr'])
        self.assertEqual({k: v[1] for k, v in slides.items()}, {k: [] for k in slides})
        self.assertEqual(deck_problems, [])

    def test_inline_and_display_equations_use_the_structure_powerpoint_saves(self):
        s = self.new()
        s.text('The field $E_x$ matters', 1.27, 5, 20)
        s.text(r'$\sigma=\frac{a}{b}$', 1.27, 8, 20, style='equation')
        inline, display = list(s.root.iter(MC + 'AlternateContent'))
        self.assertEqual(inline.find('.//' + A14 + 'm')[0].tag, M + 'oMath')
        self.assertEqual(display.find('.//' + A14 + 'm')[0].tag, M + 'oMathPara')
        self.assertIsNone(inline.find(MC + 'Fallback').find('.//' + A14 + 'm'))
        self.assertIn('-25000', [r.get('baseline') for r in inline.find(MC + 'Fallback').iter(A + 'rPr')])
        self.assert_clean()

    def test_what_does_not_fit_or_belong_is_refused(self):
        s = self.new()
        for call in (lambda: s.text('word ' * 60, 1.27, 5, 8, 2), lambda: s.text('$abcdefghijklmnopqrstuvwxyz$', 1.27, 5, 3),
                     lambda: s.text('low', 1.27, 17.5, 8), lambda: s.title('long title ' * 12)):
            with self.assertRaises(sb.FitError):
                call()
        for call in (lambda: s.text('x y', 1.27, 5, 8, style='huge'), lambda: s.rect(1, 5, 2, 2, fill='FF00FF')):
            with self.assertRaises(ValueError):
                call()

    def test_equation_in_the_title(self):
        s = self.new(r'Torque follows $E_x$')
        self.assert_clean()
        self.assertEqual(len(list(s.root.iter(MC + 'AlternateContent'))), 1)

    def test_every_layout_is_clean_and_animates(self):
        s = self.new()
        f = layouts.figure_takeaway(s, self.wide, ['Point with $E_x$', 'Second point'], 'One message', 'Li et al.')
        s.animate(ab.Sequence().click(ab.fade(f['figure'])).click(*[ab.wipe(i) for i in f['points']])
                  .click([ab.fade(i) for i in f['key']]))
        layouts.compare(self.new(), dict(heading='Left', figure=self.wide, condition='Vary Pt', caption='Falls', source='Li et al.'),
                        dict(heading='Right', figure=self.tall, caption='Rises', source='Wu et al.'), 'One message')
        layouts.derivation(self.new(), [(r'$j=\sigma E$', 'Linear'), (r'$\sigma=\frac{ne^2\tau}{m}$', r'Drude, $\tau$ fixed'),
                                        (r'$\sum_n\int_{BZ}\frac{d^3k}{(2\pi)^3}f_n\Omega_n$', None)], 'One message')
        layouts.figure_params(self.new(), self.tall, 'Fit', r'$y=y_0+a\tanh(t/\lambda)$',
                              [('Length', r'$\lambda=5.0\pm0.7$ nm'), ('Offset', r'$y_0=0.0\pm0.4$')], 'One message', 'Li et al.')
        layouts.summary(self.new(), [('Claim one', 'Evidence'), ('Claim two', 'Evidence $E_x$')], 'One message')
        self.assert_clean()

    def test_compare_gives_both_figures_the_same_height(self):
        s = self.new()
        layouts.compare(s, dict(heading='L', figure=self.wide), dict(heading='R', figure=self.tall))
        hs = [int(p.find('.//' + A + 'ext[@cy]').get('cy')) for p in s.root.iter(P + 'pic')]
        self.assertAlmostEqual(hs[0], hs[1], delta=2000)

    def test_too_much_content_is_refused(self):
        with self.assertRaises(sb.FitError):
            layouts.summary(self.new(), [('Claim', 'evidence ' * 12)] * 9, 'Key')

    def test_only_the_inserted_slide_counts_as_changed(self):
        self.deck.new_slide('01 / TEST', 'Inserted', after=2)
        out = self.d / 'ins.pptx'
        self.deck.save(out)
        self.assertEqual(deck_install._changed_slides(ROOT / 'template.pptx', out), [3])

    def test_install_gate_blocks_new_problems_only(self):
        old, ok, bad = (self.d / n for n in ('old.pptx', 'ok.pptx', 'bad.pptx'))
        def raw(slide, text, y):                 # text as a hand edit would leave it
            slide.text('x y z', 1.27, y, 9)
            for t in slide.root.iter(A + 't'):
                if t.text == 'x y z':
                    t.text = text
        raw(self.deck.slide(4), 'by hand E_x', 6)
        self.deck.save(old)
        deck = sb.Deck(old)
        deck.slide(4).text('clean addition', 1.27, 9, 9)
        deck.save(ok)
        deck_install._run_audit_gate(old, ok)
        deck = sb.Deck(old)
        raw(deck.slide(4), 'new k_y', 9)
        deck.save(bad)
        with self.assertRaisesRegex(deck_install.Refused, 'k_y') as c:
            deck_install._run_audit_gate(old, bad)
        self.assertNotIn('E_x', str(c.exception))
        deck_install._run_audit_gate(old, bad, skip=('typed-math',))


if __name__ == '__main__':
    unittest.main()
