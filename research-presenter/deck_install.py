#!/usr/bin/env python3
"""Safe edit cycle for a deck that may be open in PowerPoint for Mac.

usage:
  python3 deck_install.py apply  DECK.pptx --script EDIT.py --work DIR [--slide N | --no-reopen] [--skip CHECK] [--keep-work] [-- ARGS...]
  python3 deck_install.py finish DECK.pptx --work DIR

apply    preflights EDIT.py + audit_deck.py on a read-only copy before touching PowerPoint;
         only after preflight passes does it close this deck (saving) if open, back up the
         saved file into DIR, apply the edit (re-running if close-saving changed the file),
         atomically replace DECK, wait, reopen on slide N, and delete DIR. Keeps DIR on any
         post-close error or exit code 2 so retries are safe.
finish   deletes DIR with everything in it, backup included (for --keep-work or after an
         error / exit 2 is settled). Refuses while a file inside DIR is open in PowerPoint.

The last check and the replacement are separate steps, so a write by someone else in the
instant between them (for example a OneDrive sync) cannot be ruled out; the backup stays.

DIR is a scratch directory outside the deck's folder, used for this one deck: it must be
new, empty or already made by begin. Put every intermediate file there. Backups are never
overwritten.
Exit code: 0 done; 1 refused or failed (read the message); 2 installed, but reopening or
navigation could not be confirmed.
"""
import argparse
from collections import Counter
import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unicodedata
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import unquote

SETTLE_AFTER_CLOSE = 3      # seconds for PowerPoint / OneDrive to finish writing
SETTLE_BEFORE_OPEN = 15     # seconds before reopening, so no stale in-memory copy wins
OPEN_TIMEOUT = 30
MARKER = '.deck-work.json'  # marks a DIR that begin owns, so finish may delete it
ACCOUNTS_FILE = Path.home() / '.config' / 'research-presenter' / 'onedrive-accounts.json'
ACCOUNT_PREFIX = re.compile(r'https://(?:[\w-]+-my\.sharepoint\.com/personal/[^/]+/Documents|d\.docs\.live\.net/[^/]+)/')


class Refused(Exception):
    pass


class PowerPoint:
    """The few AppleScript calls needed. Values go in as argv, never into the script text."""

    @staticmethod
    def _run(body, *args):
        script = 'on run argv\n%s\nend run' % body
        r = subprocess.run(['osascript', '-e', script, *args], capture_output=True, text=True, timeout=60)
        if r.returncode:
            raise Refused('PowerPoint did not answer: %s' % r.stderr.strip())
        return r.stdout.rstrip('\n')

    def presentations(self):
        """[(name, full name)] of open presentations; empty if PowerPoint is not running."""
        out = self._run('''if application "Microsoft PowerPoint" is not running then return ""
set listing to ""
tell application "Microsoft PowerPoint"
  repeat with i from 1 to (count of presentations)
    set listing to listing & (name of presentation i) & tab & (full name of presentation i) & linefeed
  end repeat
end tell
return listing''')
        return [tuple(line.split('\t', 1)) for line in out.splitlines() if '\t' in line]

    def close_saving(self, name):
        self._run('tell application "Microsoft PowerPoint" to close presentation (item 1 of argv) saving yes', name)

    def open(self, path):
        r = subprocess.run(['open', '-a', 'Microsoft PowerPoint', str(path)], capture_output=True, text=True, timeout=60)
        if r.returncode:
            raise Refused('could not open the deck: %s' % r.stderr.strip())

    def go_to_slide(self, name, number):
        """Show slide `number` of this presentation and return the slide index actually shown."""
        out = self._run('''tell application "Microsoft PowerPoint"
  activate
  set w to document window 1 of presentation (item 1 of argv)
  go to slide (view of w) number ((item 2 of argv) as integer)
  delay 1
  return slide index of slide of view of w
end tell''', name, str(number))
        return int(out)


def load_accounts(path):
    """[(URL prefix, local sync root)] from the local account file; [] if there is none.

    The file is machine configuration and is never committed:
    {"accounts": [{"url_prefix": "https://TENANT-my.sharepoint.com/personal/USER/Documents/",
                   "local_root": "/Users/NAME/Library/CloudStorage/OneDrive-ORG"}]}
    A personal OneDrive prefix is "https://d.docs.live.net/ID/". Add a pair only after the
    user has confirmed that this account syncs to this folder.
    """
    if not path.is_file():
        return []
    try:
        pairs = [(a['url_prefix'], Path(a['local_root'])) for a in json.loads(path.read_text())['accounts']]
        valid = all(ACCOUNT_PREFIX.fullmatch(prefix) and root.is_absolute() for prefix, root in pairs)
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise Refused('cannot read the account file %s: %s' % (path, e))
    if not valid:
        raise Refused('the account file %s needs one complete account URL prefix and an absolute folder per entry' % path)
    return pairs


def is_same_file(full, deck, accounts):
    """True only if the path or URL PowerPoint reports is confirmed to be this very file."""
    if full.startswith(('http://', 'https://')):
        matches = [(root, full[len(prefix):]) for prefix, root in accounts if full.startswith(prefix)]
        if len(matches) != 1:                           # unknown account, or more than one possible folder
            return False
        root, rest = matches[0]
        found = [root / rel for rel in dict.fromkeys([rest, unquote(rest)])
                 if rel and not rel.startswith('/') and '..' not in rel.split('/') and (root / rel).is_file()]
        return bool(found) and all(os.path.samefile(p, deck) for p in found)
    if full.startswith('/'):
        local = Path(full)
    elif ':' in full:                                   # HFS form, "Volume:folder:file"
        local = Path('/Volumes', *full.split(':'))
    else:
        return False
    return local.is_file() and os.path.samefile(local, deck)


def find_open(ppt, deck, accounts=None):
    """Name of the open presentation that is this deck, or None.

    A local path must be the same file. A OneDrive URL must start with exactly one account
    prefix from the local account file, and the rest of it must lead, inside that account's
    folder, to this file. A same-named presentation that cannot be confirmed is never
    touched, and nothing is written.
    """
    for name, full in ppt.presentations():
        if unicodedata.normalize('NFC', name) != unicodedata.normalize('NFC', deck.name):
            continue
        if accounts is None:
            accounts = load_accounts(ACCOUNTS_FILE) if full.startswith(('http://', 'https://')) else []
        if is_same_file(full, deck, accounts):
            return name
        hint = (' For a OneDrive URL, the account must be registered in %s after the user confirms it.' % ACCOUNTS_FILE
                if full.startswith(('http://', 'https://')) else '')
        raise Refused('a presentation named %r is open but cannot be confirmed as this deck (%s); '
                      'not touching it.%s' % (name, full, hint))
    return None


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_package(path):
    """Refuse a file that is not a readable pptx with well-formed XML parts."""
    try:
        with zipfile.ZipFile(path) as z:
            bad = z.testzip()
            if bad:
                raise Refused('%s is damaged at %s' % (path, bad))
            if 'ppt/presentation.xml' not in z.namelist():
                raise Refused('%s is not a presentation' % path)
            for part in z.namelist():
                if part.endswith(('.xml', '.rels')):
                    try:
                        ET.fromstring(z.read(part))
                    except ET.ParseError as e:
                        raise Refused('%s: %s is not well-formed XML (%s)' % (path, part, e))
    except (zipfile.BadZipFile, OSError) as e:
        raise Refused('cannot read %s: %s' % (path, e))


def _state_file(work, deck):
    return work / ('state-%s.json' % hashlib.sha256(str(deck).encode()).hexdigest()[:12])


def _resolve(deck, work):
    deck, work = Path(deck).resolve(), Path(work).resolve()
    if not deck.is_file():
        raise Refused('no such deck: %s' % deck)
    if work == deck.parent or deck.parent in work.parents:
        raise Refused('--work must be outside the deck folder')
    return deck, work


def _owner(work):
    """The deck that work directory belongs to, or None if begin did not make it."""
    marker = work / MARKER
    if not marker.is_file():
        return None
    try:
        return json.loads(marker.read_text())['deck']
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise Refused('cannot read %s: %s' % (marker, e))


def _check_work(deck, work):
    if not work.exists():
        return
    owner = _owner(work)
    if owner is None and any(work.iterdir()):
        raise Refused('--work must be a new or empty directory, or one made by begin: %s' % work)
    if owner not in (None, str(deck)):
        raise Refused('--work %s belongs to another deck: %s' % (work, owner))


def _parts(path):
    with zipfile.ZipFile(path) as z:
        return {n: hashlib.sha256(z.read(n)).hexdigest() for n in z.namelist()}


def _installed_file(work):
    return work / 'installed-parts.json'


def changed_since_install(deck, work):
    """Parts of the saved deck that differ from the last install; None if there was none."""
    deck, work = _resolve(deck, work)
    record = _installed_file(work)
    if not record.is_file():
        return None
    old, new = json.loads(record.read_text()), _parts(deck)
    return sorted(n for n in old.keys() | new.keys() if old.get(n) != new.get(n))


def _prune(deck, new, work, keep):
    """After a confirmed write the deck holds NEW, and one earlier state is enough."""
    pattern = '%s.backup-*.pptx' % glob.escape(deck.stem)
    for old in work.glob(pattern):
        if old != keep:
            old.unlink()
    if work in new.parents and new != keep and new.exists():
        new.unlink()


def finish(deck, work, ppt):
    """Delete the work directory, recovery copy included; the deck is what remains."""
    deck, work = _resolve(deck, work)
    if not work.exists():
        return
    if _owner(work) != str(deck):
        raise Refused('%s was not made by begin for this deck; nothing was deleted' % work)
    check_package(deck)                                 # never drop the backup of a damaged deck
    for name, full in ppt.presentations():
        if full.startswith(('http://', 'https://')):
            continue
        local = Path(full) if full.startswith('/') else Path('/Volumes', *full.split(':'))
        if work in local.resolve().parents:
            raise Refused('%r is open from the work directory; close it first. Nothing was deleted' % name)
    shutil.rmtree(work)


def begin(deck, work, ppt, settle=SETTLE_AFTER_CLOSE):
    deck, work = _resolve(deck, work)
    _check_work(deck, work)
    name = find_open(ppt, deck)
    if name:
        ppt.close_saving(name)
        if find_open(ppt, deck):
            raise Refused('the deck is still open after closing; nothing was changed')
        time.sleep(settle)
    check_package(deck)
    work.mkdir(parents=True, exist_ok=True)
    (work / MARKER).write_text(json.dumps({'deck': str(deck)}))
    stamp, n = time.strftime('%Y%m%d-%H%M%S'), 0
    while True:
        backup = work / ('%s.backup-%s-%d.pptx' % (deck.stem, stamp, n))
        if not backup.exists():
            break
        n += 1
    shutil.copyfile(deck, backup)
    sha = digest(backup)
    if sha != digest(deck):
        raise Refused('the deck changed while it was being backed up; run begin again')
    _state_file(work, deck).write_text(json.dumps({'deck': str(deck), 'sha256': sha, 'backup': str(backup)}))
    return backup, bool(name)


def _must_be_untouched(deck, state, ppt):
    if find_open(ppt, deck):
        raise Refused('the deck is open in PowerPoint again; it may be being edited. Run begin again and rebuild')
    if digest(deck) != state['sha256']:
        raise Refused('the deck on disk changed since begin; keep those edits: run begin again and rebuild')


def replace_atomically(deck, new, state, ppt):
    """Write NEW beside the deck, verify it, check the deck again, then swap it in.

    Until the swap the deck is untouched, so a failure or an interruption leaves it as it was.
    """
    fd, name = tempfile.mkstemp(prefix='.%s.' % deck.stem, suffix='.installing', dir=deck.parent)
    os.close(fd)
    staged = Path(name)
    try:
        # cp -p carries permissions and extended attributes over; then only the content changes
        subprocess.run(['cp', '-p', str(deck), str(staged)], check=True, capture_output=True, timeout=120)
        shutil.copyfile(new, staged)
        with open(staged, 'rb+') as handle:
            os.fsync(handle.fileno())
        os.utime(staged)
        check_package(staged)
        if digest(staged) != digest(new):
            raise Refused('the staged copy differs from NEW; the deck was not changed')
        _must_be_untouched(deck, state, ppt)
        os.replace(staged, deck)
    except (OSError, subprocess.SubprocessError) as e:
        raise Refused('install failed, the deck was not changed: %s' % e)
    finally:
        if staged.exists():
            staged.unlink()


def _slide_digests(path):
    """Ordered (1-based number, slide id, sha256 of its XML and media)."""
    p_ns = '{http://schemas.openxmlformats.org/presentationml/2006/main}'
    r_ns = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'
    out = []
    with zipfile.ZipFile(path) as z:
        names = set(z.namelist())
        if 'ppt/presentation.xml' not in names or 'ppt/_rels/presentation.xml.rels' not in names:
            return out
        pres = ET.fromstring(z.read('ppt/presentation.xml'))
        rels = ET.fromstring(z.read('ppt/_rels/presentation.xml.rels'))
        rmap = {r.get('Id'): r.get('Target', '') for r in rels}
        for i, sld in enumerate(pres.iter(p_ns + 'sldId'), 1):
            tgt = rmap.get(sld.get(r_ns + 'id'), '')
            if not tgt:
                continue
            part = 'ppt/' + tgt.lstrip('/')
            if part not in names:
                continue
            h = hashlib.sha256()
            h.update(ET.canonicalize(z.read(part).decode()).encode())    # a re-serialised but equal slide is unchanged
            srels_part = 'ppt/slides/_rels/' + Path(part).name + '.rels'
            if srels_part in names:
                srels = ET.fromstring(z.read(srels_part))
                for sr in sorted(srels, key=lambda e: e.get('Id', '')):
                    st = sr.get('Target', '')
                    if 'media/' in st:
                        mpart = 'ppt/' + st.replace('../', '').lstrip('/')
                        if mpart in names:
                            h.update(z.read(mpart))
            out.append((i, sld.get('id'), h.hexdigest()))    # file names may be renumbered on save, the id is not
    return out


def _changed_slides(backup, new):
    old_by_id = {sid: dg for _, sid, dg in _slide_digests(backup)}
    return [i for i, sid, dg in _slide_digests(new) if old_by_id.get(sid) != dg]


def _run_audit_gate(backup, new, skip=()):
    """Refuse defects this edit introduces. Problems the slide already had (Jack's own text) only get fixed on request."""
    changed = _changed_slides(backup, new)
    if not changed:
        return
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import audit_deck
    old_num = {sid: i for i, sid, _ in _slide_digests(backup)}
    new_id = {i: sid for i, sid, _ in _slide_digests(new)}
    before = [old_num[new_id[n]] for n in changed if new_id[n] in old_num]
    slides, deck_problems, _ = audit_deck.audit_file(new, changed, skip)
    old_slides, old_deck, _ = audit_deck.audit_file(backup, before or [1], skip)
    lines = []
    for n, (_, problems) in slides.items():
        known = Counter(old_slides[old_num[new_id[n]]][1]) if new_id[n] in old_num else Counter()
        lines += ['slide %d: %s' % (n, p) for p in (Counter(problems) - known).elements()]
    unnumbered = lambda p: re.sub(r'slide \d+|\[[\d, ]+\]', '', p)       # inserting a slide renumbers old findings
    old = Counter(map(unnumbered, old_deck))
    for p in deck_problems:
        if old[unnumbered(p)]:
            old[unnumbered(p)] -= 1
        else:
            lines.append(p)
    if lines:
        raise Refused('the edit introduces %d problem(s) on slide(s) %s (heuristic checks may be waived with --skip %s):\n%s'
                      % (len(lines), changed, ' / '.join(audit_deck.SKIPPABLE_CHECKS), '\n'.join(lines)))


def install(deck, new, work, ppt, slide=1, reopen=True, settle=SETTLE_BEFORE_OPEN, timeout=OPEN_TIMEOUT, skip=()):
    """Return None when everything is confirmed, else a message about the unconfirmed reopen."""
    deck, work = _resolve(deck, work)
    new = Path(new).resolve()
    state_file = _state_file(work, deck)
    if not state_file.is_file():
        raise Refused('run begin for this deck first (each begin allows one install)')
    state = json.loads(state_file.read_text())
    if new == deck:
        raise Refused('NEW must be a separate file')
    check_package(new)
    _must_be_untouched(deck, state, ppt)
    _run_audit_gate(Path(state['backup']), new, skip=skip)
    wanted = digest(new)
    replace_atomically(deck, new, state, ppt)
    state_file.unlink()
    if digest(deck) != wanted:
        return 'something else rewrote the deck right after the install; compare it with %s' % state['backup']
    _installed_file(work).write_text(json.dumps(_parts(deck)))
    _prune(deck, new, work, Path(state['backup']))
    if not reopen:
        return None
    try:
        time.sleep(settle)
        ppt.open(deck)
        end = time.monotonic() + timeout
        name = find_open(ppt, deck)
        while not name and time.monotonic() < end:
            time.sleep(1)
            name = find_open(ppt, deck)
        if not name:
            return 'the deck did not show up as open; look for a repair or file-access prompt'
        shown = ppt.go_to_slide(name, slide)
        if shown != slide:
            return 'PowerPoint shows slide %d, not %d' % (shown, slide)
    except (Refused, ValueError, subprocess.TimeoutExpired) as e:
        return str(e)
    return None


def _run_edit_script(script, src, dst, script_args):
    res = subprocess.run(
        [sys.executable, str(script), str(src), str(dst), *script_args],
        capture_output=True, text=True, timeout=300,
    )
    if res.returncode != 0:
        detail = (res.stdout + '\n' + res.stderr).strip()
        raise Refused('edit script failed (exit %d)%s' % (res.returncode, (':\n' + detail) if detail else ''))
    if not dst.is_file():
        raise Refused('edit script did not create %s' % dst)
    return res.stdout.strip()


def apply(deck, script, work, ppt, slide=1, reopen=True,
          settle_close=SETTLE_AFTER_CLOSE, settle_open=SETTLE_BEFORE_OPEN,
          timeout=OPEN_TIMEOUT, skip=(), keep_work=False, script_args=()):
    """Preflight on a read-only copy before closing PowerPoint, then install and clean up.

    Returns (warning, script_stdout). Failures during preflight never close PowerPoint or
    create DIR; failures after close (or unconfirmed reopen) keep DIR intact.
    """
    script = Path(script).resolve()
    if not script.is_file():
        raise Refused('no such script: %s' % script)
    deck_path, work_path = _resolve(deck, work)
    _check_work(deck_path, work_path)
    with tempfile.TemporaryDirectory() as pre_dir:
        pre_src = Path(pre_dir) / deck_path.name
        pre_dst = Path(pre_dir) / ('%s.candidate.pptx' % deck_path.stem)
        shutil.copyfile(deck_path, pre_src)
        pre_sha = digest(pre_src)
        script_out = _run_edit_script(script, pre_src, pre_dst, script_args)
        check_package(pre_dst)
        _run_audit_gate(pre_src, pre_dst, skip=skip)

        backup, _ = begin(deck_path, work_path, ppt, settle=settle_close)
        new = work_path / ('%s.candidate.pptx' % deck_path.stem)
        if new.exists():
            new.unlink()
        if digest(backup) == pre_sha:
            shutil.copyfile(pre_dst, new)
        else:
            script_out = _run_edit_script(script, backup, new, script_args)
    warning = install(deck_path, new, work_path, ppt, slide=slide, reopen=reopen,
                      settle=settle_open, timeout=timeout, skip=skip)
    if warning is None and not keep_work:
        finish(deck_path, work_path, ppt)
    return warning, script_out


def main(argv=None, ppt=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    for cmd in ('apply', 'finish'):
        p = sub.add_parser(cmd)
        p.add_argument('deck')
        p.add_argument('--work', required=True)
        if cmd == 'apply':
            p.add_argument('--script', required=True, help='Python script taking SRC DST [ARGS...]')
            p.add_argument('--skip', action='append', choices=('image-ocr', 'spacing', 'typed-math'), default=[],
                           help='skip a named heuristic check (XML hard rules always run)')
            p.add_argument('--keep-work', action='store_true', help='keep DIR after a confirmed install')
            how = p.add_mutually_exclusive_group()
            how.add_argument('--slide', type=int, default=1)
            how.add_argument('--no-reopen', action='store_true')
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    if '--' in raw_argv:
        sep = raw_argv.index('--')
        raw_argv, extra_args = raw_argv[:sep], raw_argv[sep + 1:]
    else:
        extra_args = []
    a = ap.parse_args(raw_argv)
    if extra_args and a.cmd != 'apply':
        ap.error('extra arguments after -- are only supported with apply')
    ppt = ppt or PowerPoint()
    try:
        if a.cmd == 'finish':
            finish(a.deck, a.work, ppt)
            print('work directory deleted')
            return 0
        warning, script_out = apply(
            a.deck, a.script, a.work, ppt,
            slide=a.slide, reopen=not a.no_reopen,
            skip=tuple(a.skip), keep_work=a.keep_work, script_args=extra_args,
        )
    except (Refused, subprocess.TimeoutExpired) as e:
        print('REFUSED: %s' % e, file=sys.stderr)
        return 1
    if script_out:
        print(script_out)
    if warning:
        print('installed, but NOT confirmed in PowerPoint (work directory kept): %s' % warning)
        return 2
    print('installed' + ('' if a.no_reopen else '; reopened on slide %d' % a.slide)
          + ('; work directory kept' if a.keep_work else '; work directory deleted'))
    return 0


if __name__ == '__main__':
    sys.exit(main())
