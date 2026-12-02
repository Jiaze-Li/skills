#!/usr/bin/env python3
"""Safe edit cycle for a deck that may be open in PowerPoint for Mac.

usage:
  python3 deck_install.py begin   DECK.pptx --work DIR
  python3 deck_install.py install DECK.pptx NEW.pptx --work DIR [--slide N | --no-reopen]

begin    closes this deck (saving) if it is open, then backs up the saved file into DIR.
         Build the edited file from that backup, never from an older copy.
install  replaces DECK with NEW only if DECK is closed and unchanged since begin, waits,
         reopens it and goes to slide N. To roll back, install the backup the same way.

DIR is a scratch directory outside the deck's folder. Backups are never overwritten.
Exit code: 0 done; 1 refused or failed (read the message); 2 installed, but reopening or
navigation could not be confirmed.
"""
import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import time
import unicodedata
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import unquote

SETTLE_AFTER_CLOSE = 3      # seconds for PowerPoint / OneDrive to finish writing
SETTLE_BEFORE_OPEN = 15     # seconds before reopening, so no stale in-memory copy wins
OPEN_TIMEOUT = 30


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


def _nfc(text):
    return unicodedata.normalize('NFC', text)


def find_open(ppt, deck):
    """Name of the open presentation that is this deck, or None.

    PowerPoint reports a local path, or a SharePoint URL for OneDrive files, so the file
    name and its parent folder are compared. A same-named presentation that cannot be
    confirmed as this deck is never touched.
    """
    for name, full in ppt.presentations():
        if _nfc(name) != _nfc(deck.name):
            continue
        if full.startswith(('http://', 'https://')):
            parts = unquote(full).split('/')
        else:
            parts = full.replace(':', '/').split('/')
        if [_nfc(p) for p in parts[-2:]] == [_nfc(deck.parent.name), _nfc(deck.name)]:
            return name
        raise Refused('a presentation named %r is open from somewhere else (%s); not touching it' % (name, full))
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


def begin(deck, work, ppt, settle=SETTLE_AFTER_CLOSE):
    deck, work = _resolve(deck, work)
    name = find_open(ppt, deck)
    if name:
        ppt.close_saving(name)
        if find_open(ppt, deck):
            raise Refused('the deck is still open after closing; nothing was changed')
        time.sleep(settle)
    check_package(deck)
    work.mkdir(parents=True, exist_ok=True)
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


def install(deck, new, work, ppt, slide=1, reopen=True, settle=SETTLE_BEFORE_OPEN, timeout=OPEN_TIMEOUT):
    """Return None when everything is confirmed, else a message about the unconfirmed reopen."""
    deck, work = _resolve(deck, work)
    new = Path(new).resolve()
    state_file = _state_file(work, deck)
    if not state_file.is_file():
        raise Refused('run begin for this deck first')
    state = json.loads(state_file.read_text())
    if new == deck:
        raise Refused('NEW must be a separate file')
    check_package(new)
    if find_open(ppt, deck):
        raise Refused('the deck is open in PowerPoint again; it may be being edited. Run begin again and rebuild')
    if digest(deck) != state['sha256']:
        raise Refused('the deck on disk changed since begin; keep those edits: run begin again and rebuild')
    wanted = digest(new)
    try:
        shutil.copyfile(new, deck)
        if digest(deck) != wanted:
            raise OSError('the written file differs from NEW')
    except OSError as e:
        shutil.copyfile(state['backup'], deck)
        raise Refused('install failed (%s); the backup was restored: %s' % (e, state['backup']))
    state_file.write_text(json.dumps(dict(state, sha256=wanted)))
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


def main(argv=None, ppt=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    for cmd in ('begin', 'install'):
        p = sub.add_parser(cmd)
        p.add_argument('deck')
        if cmd == 'install':
            p.add_argument('new')
            how = p.add_mutually_exclusive_group()
            how.add_argument('--slide', type=int, default=1)
            how.add_argument('--no-reopen', action='store_true')
        p.add_argument('--work', required=True)
    a = ap.parse_args(argv)
    ppt = ppt or PowerPoint()
    try:
        if a.cmd == 'begin':
            backup, was_open = begin(a.deck, a.work, ppt)
            print('deck %s; backup: %s' % ('was open: saved and closed' if was_open else 'was not open', backup))
            return 0
        warning = install(a.deck, a.new, a.work, ppt, slide=a.slide, reopen=not a.no_reopen)
    except (Refused, subprocess.TimeoutExpired) as e:
        print('REFUSED: %s' % e, file=sys.stderr)
        return 1
    if warning:
        print('installed, but NOT confirmed in PowerPoint: %s' % warning)
        return 2
    print('installed' + ('' if a.no_reopen else '; reopened on slide %d' % a.slide))
    return 0


if __name__ == '__main__':
    sys.exit(main())
