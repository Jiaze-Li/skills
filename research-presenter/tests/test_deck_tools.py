"""Offline tests: PowerPoint is faked and the decks are minimal packages."""
from pathlib import Path
import importlib.util
import subprocess
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('deck_install', ROOT / 'deck_install.py')
di = importlib.util.module_from_spec(spec)
spec.loader.exec_module(di)

NS = ('xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
      'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
      'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"')


def make(path, order=(1,), small=()):
    """order: slide file numbers in presentation order; small: file numbers holding 8 pt text."""
    with zipfile.ZipFile(path, 'w') as z:
        ids = ''.join('<p:sldId id="%d" r:id="rId%d"/>' % (256 + n, n) for n in order)
        z.writestr('ppt/presentation.xml', '<p:presentation %s><p:sldIdLst>%s</p:sldIdLst></p:presentation>' % (NS, ids))
        rels = ''.join('<Relationship Id="rId%d" Target="slides/slide%d.xml"/>' % (n, n) for n in order)
        z.writestr('ppt/_rels/presentation.xml.rels',
                   '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">%s</Relationships>' % rels)
        for n in order:
            body = ''
            if n in small:
                body = ('<p:sp><p:nvSpPr><p:cNvPr id="2" name="t"/></p:nvSpPr><p:spPr><a:xfrm><a:off x="500000" y="2000000"/>'
                        '<a:ext cx="1000000" cy="500000"/></a:xfrm></p:spPr><p:txBody><a:p><a:r><a:rPr sz="800"/>'
                        '<a:t>tiny</a:t></a:r></a:p></p:txBody></p:sp>')
            z.writestr('ppt/slides/slide%d.xml' % n, '<p:sld %s><p:cSld><p:spTree>%s</p:spTree></p:cSld></p:sld>' % (NS, body))


class Fake:
    def __init__(self, deck=None, full=None, closes=True):
        self.items = [(deck.name, full or str(deck))] if deck else []
        self.closes, self.closed, self.opened, self.shown = closes, [], [], None

    def presentations(self):
        return list(self.items)

    def close_saving(self, name):
        self.closed.append(name)
        if self.closes:
            self.items = [i for i in self.items if i[0] != name]

    def open(self, path):
        self.opened.append(path)
        self.items.append((path.name, str(path)))

    def go_to_slide(self, name, number):
        return self.shown or number


class InstallTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name).resolve()
        (base / 'talk folder').mkdir()
        self.deck, self.new, self.work = base / 'talk folder' / 'talk.pptx', base / 'new.pptx', base / 'work'
        make(self.deck, (1,))
        make(self.new, (1, 2))
        self.old = self.deck.read_bytes()

    def begin(self, ppt):
        return di.begin(self.deck, self.work, ppt, settle=0)

    def install(self, ppt, **kw):
        return di.install(self.deck, self.new, self.work, ppt, settle=0, timeout=0, **kw)

    def test_full_cycle_closes_backs_up_installs_and_reopens(self):
        ppt = Fake(self.deck)
        backup, was_open = self.begin(ppt)
        self.assertTrue(was_open)
        self.assertEqual(ppt.closed, ['talk.pptx'])
        self.assertEqual(backup.read_bytes(), self.old)
        self.assertIsNone(self.install(ppt, slide=2))
        self.assertEqual(self.deck.read_bytes(), self.new.read_bytes())
        self.assertEqual(ppt.opened, [self.deck])
        self.assertEqual(sorted(p.name for p in self.deck.parent.iterdir()), ['talk.pptx'])

    def test_sharepoint_url_is_recognised(self):
        ppt = Fake(self.deck, 'https://x.sharepoint.com/personal/u/Documents/talk%20folder/talk.pptx')
        self.assertTrue(self.begin(ppt)[1])

    def test_same_name_from_elsewhere_is_not_touched(self):
        ppt = Fake(self.deck, '/somewhere/else/talk.pptx')
        with self.assertRaises(di.Refused):
            self.begin(ppt)
        self.assertEqual(ppt.closed, [])

    def test_failed_close_stops(self):
        with self.assertRaises(di.Refused):
            self.begin(Fake(self.deck, closes=False))
        self.assertFalse(self.work.exists())

    def test_refuses_without_begin(self):
        with self.assertRaises(di.Refused):
            self.install(Fake())

    def test_refuses_when_deck_changed_since_begin(self):
        self.begin(Fake())
        make(self.deck, (1, 2, 3))
        edited = self.deck.read_bytes()
        with self.assertRaises(di.Refused):
            self.install(Fake())
        self.assertEqual(self.deck.read_bytes(), edited)

    def test_refuses_when_deck_reopened(self):
        self.begin(Fake())
        with self.assertRaises(di.Refused):
            self.install(Fake(self.deck))
        self.assertEqual(self.deck.read_bytes(), self.old)

    def test_refuses_broken_new_file(self):
        self.begin(Fake())
        with zipfile.ZipFile(self.new, 'a') as z:
            z.writestr('ppt/slides/slide9.xml', '<broken>')
        with self.assertRaises(di.Refused):
            self.install(Fake())
        self.assertEqual(self.deck.read_bytes(), self.old)

    def test_backups_are_never_overwritten_and_roll_back_works(self):
        first, _ = self.begin(Fake())
        self.install(Fake(), reopen=False)
        second, _ = self.begin(Fake())
        self.assertNotEqual(first, second)
        di.install(self.deck, first, self.work, Fake(), reopen=False)
        self.assertEqual(self.deck.read_bytes(), self.old)

    def test_unconfirmed_navigation_is_reported(self):
        self.begin(Fake())
        ppt = Fake()
        ppt.shown = 1
        self.assertIn('not 2', self.install(ppt, slide=2))

    def test_work_inside_deck_folder_is_refused(self):
        with self.assertRaises(di.Refused):
            di.begin(self.deck, self.deck.parent / 'w', Fake(), settle=0)


class AuditOrderTests(unittest.TestCase):
    def run_audit(self, *args):
        return subprocess.run([sys.executable, str(ROOT / 'audit_deck.py'), *args], capture_output=True, text=True)

    def test_slide_number_follows_presentation_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            deck = str(Path(tmp) / 'd.pptx')
            make(deck, order=(2, 1), small=(2,))
            self.assertIn('8.0 pt', self.run_audit(deck, '1').stdout)
            self.assertNotIn('8.0 pt', self.run_audit(deck, '2').stdout)
            missing = self.run_audit(deck, '3')
            self.assertNotEqual(missing.returncode, 0)
            self.assertIn('2 slides', missing.stderr)


if __name__ == '__main__':
    unittest.main()
