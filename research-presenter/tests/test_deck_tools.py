"""Offline tests: PowerPoint is faked and the decks are minimal packages."""
from pathlib import Path
import contextlib
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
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

    SCHOOL = 'https://school-my.sharepoint.com/personal/me/Documents/'
    OTHER_ORG = 'https://other-my.sharepoint.com/personal/me/Documents/'
    OTHER_USER = 'https://school-my.sharepoint.com/personal/colleague/Documents/'
    PERSONAL = 'https://d.docs.live.net/abc123/'

    def cloud(self, prefix, rel='talk folder/talk.pptx'):
        return Fake(self.deck, prefix + rel)

    def test_registered_account_maps_by_the_whole_path(self):
        accounts = [(self.SCHOOL, self.deck.parent.parent)]
        for rel in ('talk folder/talk.pptx', 'talk%20folder/talk.pptx'):
            self.assertEqual(di.find_open(self.cloud(self.SCHOOL, rel), self.deck, accounts), 'talk.pptx')

    def test_same_path_in_another_account_is_refused(self):
        accounts = [(self.SCHOOL, self.deck.parent.parent)]
        for prefix in (self.OTHER_ORG, self.OTHER_USER, self.PERSONAL):
            with self.assertRaises(di.Refused):
                di.find_open(self.cloud(prefix), self.deck, accounts)

    def test_account_registered_to_another_folder_is_refused(self):
        base = self.deck.parent.parent
        (base / 'personal' / 'talk folder').mkdir(parents=True)
        make(base / 'personal' / 'talk folder' / 'talk.pptx')
        accounts = [(self.SCHOOL, base), (self.PERSONAL, base / 'personal')]
        with self.assertRaises(di.Refused):
            di.find_open(self.cloud(self.PERSONAL), self.deck, accounts)

    def test_unknown_ambiguous_or_partial_matches_are_refused(self):
        base = self.deck.parent.parent
        cases = [(self.cloud(self.SCHOOL), []),
                 (self.cloud(self.SCHOOL), [(self.SCHOOL, base), (self.SCHOOL, base / 'elsewhere')]),
                 (self.cloud(self.SCHOOL, 'Project_B/talk folder/talk.pptx'), [(self.SCHOOL, base)]),
                 (self.cloud(self.SCHOOL, 'talk.pptx'), [(self.SCHOOL, base)])]
        for ppt, accounts in cases:
            with self.assertRaises(di.Refused):
                di.find_open(ppt, self.deck, accounts)

    def test_account_file_is_read_and_incomplete_prefixes_are_refused(self):
        base = self.deck.parent.parent
        config = base / 'accounts.json'

        def write(prefix):
            config.write_text(json.dumps({'accounts': [{'url_prefix': prefix, 'local_root': str(base)}]}))

        with mock.patch.object(di, 'ACCOUNTS_FILE', config):
            with self.assertRaises(di.Refused):                     # no file yet
                di.find_open(self.cloud(self.SCHOOL), self.deck)
            write(self.SCHOOL)
            self.assertEqual(di.find_open(self.cloud(self.SCHOOL), self.deck), 'talk.pptx')
            for prefix in ('https://school-my.sharepoint.com/', 'https://school-my.sharepoint.com/personal/',
                           self.SCHOOL.rstrip('/'), 'https://d.docs.live.net/'):
                write(prefix)
                with self.assertRaises(di.Refused):
                    di.find_open(self.cloud(self.SCHOOL), self.deck)
            config.write_text('not json')
            with self.assertRaises(di.Refused):
                di.find_open(self.cloud(self.SCHOOL), self.deck)

    def test_same_parent_and_name_in_another_project_is_not_touched(self):
        twin = self.deck.parent.parent / 'Project_B' / 'talk folder'
        twin.mkdir(parents=True)
        make(twin / 'talk.pptx')
        ppt = Fake(self.deck, str(twin / 'talk.pptx'))
        with self.assertRaises(di.Refused):
            self.begin(ppt)
        self.assertEqual(ppt.closed, [])

    def assert_untouched(self):
        self.assertEqual(self.deck.read_bytes(), self.old)
        self.assertEqual([p.name for p in self.deck.parent.iterdir()], ['talk.pptx'])

    def test_failure_or_interruption_during_write_leaves_the_deck(self):
        self.begin(Fake())
        for target, error, seen in (('os.replace', OSError('disk'), di.Refused),
                                    ('shutil.copyfile', KeyboardInterrupt(), KeyboardInterrupt)):
            with mock.patch('%s' % target, side_effect=error), self.assertRaises(seen):
                self.install(Fake())
            self.assert_untouched()

    def test_edit_arriving_while_staging_is_kept(self):
        self.begin(Fake())
        deck = self.deck

        class EditsLate(Fake):
            calls = 0

            def presentations(self):
                self.calls += 1
                if self.calls == 2:
                    make(deck, (1, 2, 3))
                return []

        with self.assertRaises(di.Refused):
            self.install(EditsLate())
        self.assertNotIn(self.deck.read_bytes(), (self.old, self.new.read_bytes()))

    def test_deck_reopened_while_staging_is_refused(self):
        self.begin(Fake())
        deck = self.deck

        class OpensLate(Fake):
            calls = 0

            def presentations(self):
                self.calls += 1
                return [(deck.name, str(deck))] if self.calls > 1 else []

        with self.assertRaises(di.Refused):
            self.install(OpensLate())
        self.assert_untouched()

    def test_each_begin_allows_one_install(self):
        self.begin(Fake())
        self.install(Fake(), reopen=False)
        with self.assertRaises(di.Refused):
            self.install(Fake(), reopen=False)

    def test_permissions_are_kept(self):
        os.chmod(self.deck, 0o640)
        self.begin(Fake())
        self.install(Fake(), reopen=False)
        self.assertEqual(self.deck.stat().st_mode & 0o777, 0o640)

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

    def backups(self):
        return sorted(self.work.glob('*.backup-*.pptx'))

    def test_only_the_latest_backup_and_no_used_candidate_remain(self):
        for round_ in range(3):
            backup, _ = self.begin(Fake())
            new = self.work / 'new.pptx'
            make(new, tuple(range(1, round_ + 3)))
            di.install(self.deck, new, self.work, Fake(), reopen=False)
            self.assertEqual(self.backups(), [backup])
            self.assertFalse(new.exists())

    def test_refused_install_deletes_nothing(self):
        first, _ = self.begin(Fake())
        second, _ = self.begin(Fake())
        new = self.work / 'new.pptx'
        make(new, (1, 2))
        with self.assertRaises(di.Refused):
            di.install(self.deck, new, self.work, Fake(self.deck))
        self.assertEqual(self.backups(), sorted([first, second]))
        self.assertTrue(new.exists())

    def test_changes_since_last_install_are_listed(self):
        self.begin(Fake())
        self.assertIsNone(di.changed_since_install(self.deck, self.work))
        self.install(Fake(), reopen=False)
        self.assertEqual(di.changed_since_install(self.deck, self.work), [])
        make(self.deck, (1, 2), small=(2,))
        self.assertEqual(di.changed_since_install(self.deck, self.work), ['ppt/slides/slide2.xml'])

    def test_finish_leaves_only_the_deck(self):
        self.begin(Fake())
        self.install(Fake(), reopen=False)
        (self.work / 'one.pptx').write_bytes(b'x')
        di.finish(self.deck, self.work, Fake(self.deck))
        self.assertFalse(self.work.exists())
        self.assertEqual(self.deck.read_bytes(), self.new.read_bytes())

    def test_finish_refuses_open_copy_damaged_deck_and_foreign_directory(self):
        backup, _ = self.begin(Fake())
        with self.assertRaises(di.Refused):
            di.finish(self.deck, self.work, Fake(backup))
        self.deck.write_bytes(b'broken')
        with self.assertRaises(di.Refused):
            di.finish(self.deck, self.work, Fake())
        self.assertTrue(backup.exists())
        (self.work / di.MARKER).unlink()
        self.deck.write_bytes(self.old)
        with self.assertRaises(di.Refused):
            di.finish(self.deck, self.work, Fake())
        self.assertTrue(backup.exists())

    def test_begin_refuses_a_directory_holding_other_files(self):
        self.work.mkdir()
        (self.work / 'keep.txt').write_text('mine')
        with self.assertRaises(di.Refused):
            self.begin(Fake())

    def test_unconfirmed_navigation_is_reported(self):
        self.begin(Fake())
        ppt = Fake()
        ppt.shown = 1
        self.assertIn('not 2', self.install(ppt, slide=2))

    def test_work_inside_deck_folder_is_refused(self):
        with self.assertRaises(di.Refused):
            di.begin(self.deck, self.deck.parent / 'w', Fake(), settle=0)

    def _write_script(self, name, body):
        path = self.deck.parent.parent / name
        path.write_text(body)
        return path

    def _make_slide_script(self, name, small=False):
        small_xml = (
            '<p:sp><p:nvSpPr><p:cNvPr id="2" name="t"/></p:nvSpPr><p:spPr><a:xfrm><a:off x="500000" y="2000000"/>'
            '<a:ext cx="1000000" cy="500000"/></a:xfrm></p:spPr><p:txBody><a:p><a:r><a:rPr sz="800"/>'
            '<a:t>tiny</a:t></a:r></a:p></p:txBody></p:sp>'
            if small else ''
        )
        return self._write_script(name, f'''import sys, zipfile
src, dst, *rest = sys.argv[1:]
NS = ('xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
      'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
      'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"')
with zipfile.ZipFile(dst, 'w') as z:
    ids = '<p:sldId id="257" r:id="rId1"/><p:sldId id="258" r:id="rId2"/>'
    z.writestr('ppt/presentation.xml', '<p:presentation %s><p:sldIdLst>%s</p:sldIdLst></p:presentation>' % (NS, ids))
    rels = '<Relationship Id="rId1" Target="slides/slide1.xml"/><Relationship Id="rId2" Target="slides/slide2.xml"/>'
    z.writestr('ppt/_rels/presentation.xml.rels',
               '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">%s</Relationships>' % rels)
    z.writestr('ppt/slides/slide1.xml', '<p:sld %s><p:cSld><p:spTree></p:spTree></p:cSld></p:sld>' % NS)
    z.writestr('ppt/slides/slide2.xml', '<p:sld %s><p:cSld><p:spTree>%s</p:spTree></p:cSld></p:sld>' % (NS, {small_xml!r}))
if rest:
    print('args=' + ','.join(rest))
else:
    print('src=' + src)
''')

    def test_apply_runs_full_pipeline_and_cleans_up(self):
        script = self._make_slide_script('edit_ok.py', small=False)
        ppt = Fake(self.deck)
        warning, out = di.apply(self.deck, script, self.work, ppt, slide=2, settle_close=0, settle_open=0, timeout=0)
        self.assertIsNone(warning)
        self.assertIn('talk.pptx', out)
        self.assertEqual(ppt.closed, ['talk.pptx'])
        self.assertEqual(ppt.opened, [self.deck])
        self.assertFalse(self.work.exists())
        with zipfile.ZipFile(self.deck) as z:
            self.assertIn('ppt/slides/slide2.xml', z.namelist())

    def test_apply_missing_script_refuses_before_closing_ppt(self):
        ppt = Fake(self.deck)
        missing = self.deck.parent.parent / 'does_not_exist.py'
        with self.assertRaises(di.Refused):
            di.apply(self.deck, missing, self.work, ppt, settle_close=0, settle_open=0, timeout=0)
        self.assertEqual(ppt.closed, [])
        self.assertFalse(self.work.exists())

    def test_apply_script_failure_refuses_before_closing_ppt(self):
        script = self._write_script('edit_fail.py', 'import sys\nprint("boom", file=sys.stderr)\nsys.exit(3)\n')
        ppt = Fake(self.deck)
        with self.assertRaises(di.Refused) as ctx:
            di.apply(self.deck, script, self.work, ppt, settle_close=0, settle_open=0, timeout=0)
        self.assertIn('boom', str(ctx.exception))
        self.assertEqual(ppt.closed, [])
        self.assertEqual(self.deck.read_bytes(), self.old)
        self.assertFalse(self.work.exists())

    def test_apply_audit_failure_refuses_before_closing_ppt_and_allows_retry(self):
        bad = self._make_slide_script('edit_bad.py', small=True)
        good = self._make_slide_script('edit_good.py', small=False)
        ppt = Fake(self.deck)
        with self.assertRaises(di.Refused) as ctx:
            di.apply(self.deck, bad, self.work, ppt, slide=2, reopen=False, settle_close=0, settle_open=0, timeout=0)
        self.assertIn('8.0 pt', str(ctx.exception))
        self.assertEqual(ppt.closed, [])
        self.assertEqual(self.deck.read_bytes(), self.old)
        self.assertFalse(self.work.exists())
        warning, _ = di.apply(self.deck, good, self.work, ppt, slide=2, reopen=False,
                              settle_close=0, settle_open=0, timeout=0)
        self.assertIsNone(warning)
        self.assertEqual(ppt.closed, ['talk.pptx'])
        self.assertFalse(self.work.exists())
        with zipfile.ZipFile(self.deck) as z:
            self.assertIn('ppt/slides/slide2.xml', z.namelist())

    def test_apply_skip_image_ocr_still_enforces_xml_hard_rules(self):
        bad = self._make_slide_script('edit_bad_skip.py', small=True)
        ppt = Fake(self.deck)
        with self.assertRaises(di.Refused) as ctx:
            di.apply(self.deck, bad, self.work, ppt, slide=2, reopen=False,
                     settle_close=0, settle_open=0, timeout=0, skip=('image-ocr',))
        self.assertIn('8.0 pt', str(ctx.exception))
        self.assertEqual(ppt.closed, [])
        self.assertFalse(self.work.exists())

    def test_apply_reruns_script_when_close_saving_changes_deck(self):
        script = self._write_script('edit_copy_add.py', '''import sys, zipfile
src, dst = sys.argv[1], sys.argv[2]
with zipfile.ZipFile(src, 'r') as zi, zipfile.ZipFile(dst, 'w') as zo:
    for item in zi.infolist():
        data = zi.read(item.filename)
        if item.filename == 'ppt/slides/slide1.xml':
            data = data.replace(b'</p:spTree>', b'<p:sp><p:nvSpPr><p:cNvPr id="9" name="from-script"/></p:nvSpPr></p:sp></p:spTree>')
        zo.writestr(item, data)
print('ran-on=' + src)
''')
        deck = self.deck

        class SavesOnClose(Fake):
            def close_saving(self, name):
                with zipfile.ZipFile(deck, 'a') as z:
                    z.writestr('ppt/notes.txt', 'unsaved-edit')
                super().close_saving(name)

        ppt = SavesOnClose(self.deck)
        warning, out = di.apply(self.deck, script, self.work, ppt, slide=1, reopen=False,
                                settle_close=0, settle_open=0, timeout=0)
        self.assertIsNone(warning)
        self.assertIn('.backup-', out)
        with zipfile.ZipFile(self.deck) as z:
            self.assertIn('ppt/notes.txt', z.namelist())
            self.assertIn(b'from-script', z.read('ppt/slides/slide1.xml'))

    def test_apply_unconfirmed_reopen_keeps_work(self):
        script = self._make_slide_script('edit_reopen.py', small=False)
        ppt = Fake()
        ppt.shown = 1
        buf = io.StringIO()
        with mock.patch.object(di, 'SETTLE_AFTER_CLOSE', 0), \
                mock.patch.object(di, 'SETTLE_BEFORE_OPEN', 0), \
                mock.patch.object(di, 'OPEN_TIMEOUT', 0), \
                contextlib.redirect_stdout(buf):
            rc = di.main(['apply', str(self.deck), '--script', str(script), '--work', str(self.work), '--slide', '2'], ppt=ppt)
        self.assertEqual(rc, 2)
        self.assertIn('work directory kept', buf.getvalue())
        self.assertTrue(self.work.exists())

    def test_apply_keep_work_and_script_args(self):
        script = self._make_slide_script('edit_args.py', small=False)
        buf = io.StringIO()
        with mock.patch.object(di, 'SETTLE_AFTER_CLOSE', 0), \
                mock.patch.object(di, 'SETTLE_BEFORE_OPEN', 0), \
                mock.patch.object(di, 'OPEN_TIMEOUT', 0), \
                contextlib.redirect_stdout(buf):
            rc = di.main(
                ['apply', str(self.deck), '--script', str(script), '--work', str(self.work),
                 '--no-reopen', '--keep-work', '--', 'foo', 'bar'],
                ppt=Fake(),
            )
        self.assertEqual(rc, 0)
        self.assertIn('args=foo,bar', buf.getvalue())
        self.assertIn('work directory kept', buf.getvalue())
        self.assertTrue(self.work.exists())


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
