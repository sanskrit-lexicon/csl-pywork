#!/usr/bin/env python3
# coding=utf-8 -*-
"""pwab_reconcile.py — reconciler and drift gate for the PW abbreviation tooltip input.

Reconciles ``pwab_input.txt`` (the production tooltip-database input for PW:
``pwab.sqlite``) against the ``<ab>`` labels attested in the canonical source
text ``csl-orig/v02/pw/pw.txt``.

Provenance: Uprava handoff H9092, move M2 of
PWK ``docs/ABBREV_IMPROVEMENT_PLAN_2026-12-16.md`` (17-12-2026).

Subcommands
-----------
census    Print the live denominators (plain <ab> instances, distinct labels,
          tooltip keys, keyed / unkeyed labels, <UNUSED/> candidates) and the
          sha256 of every tooltip row. Optional ``--json`` / ``--md`` outputs.
apply     Merge a pending-rows file into pwab_input.txt. Validated rows are
          appended in casefolded key order through an atomic write (temp file
          in the same directory, fsync, os.replace). Idempotent: a second run
          changes nothing, so a double run is byte-identical.
manifest  (Re)write the per-row sha256 manifest ``pwab_rows.sha256`` (atomic).
check     Drift gate, fail-closed. Three gates: (1) structural — every line is a
          tooltip row and no key is duplicated (a key != <id> is a non-fatal
          WARN: the operative file carries one disabled tombstone row); (2)
          manifest — every row's sha256 equals the committed manifest; (3)
          coverage — every plain <ab>X</ab> label attested in the source text
          has a tooltip key. Exit 0 only when all three pass. Without a source
          text the gate exits 2: missing evidence is INCONCLUSIVE, never PASS.
selftest  Prove that the gate refuses a simulated gap and a tampered row, and
          that ``apply`` is byte-identical over a double run.

Row format (unchanged, same as the operative file)::

    KEY<TAB><id>KEY</id> <disp>gloss</disp>[ flags and notes]

Only the <disp> content is rendered by the display (csl-websanlexicon
``basicadjust.php`` ``getABdata``), so the text after </disp> is provenance.
Provenance flags follow the MWS canonical mwab convention
(MWS ``DATA_DICTIONARY.md``): ``<INFER/>`` (expansion inferred, not printed),
``<UNUSED/>`` (in the list, zero attestations in the text).

Python >= 3.9, standard library only.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_INPUT = os.path.join(HERE, 'pwab_input.txt')
DEFAULT_MANIFEST = os.path.join(HERE, 'pwab_rows.sha256')
TOOL = 'pwab_reconcile.py'
VERSION = 1

# KEY<TAB><id>KEY</id> <disp>gloss</disp>[ tail]
ROW_RE = re.compile(
    r'^(?P<key>[^\t]+)\t<id>(?P<idn>.*?)</id> <disp>(?P<disp>.*?)</disp>(?P<tail>.*)$')
# any <ab ...>label</ab> pair, with or without attributes
AB_PAIR_RE = re.compile(r'<ab\b([^>]*)>([^<]*)</ab>')
OPEN_AB_RE = re.compile(r'<ab\b[^>]*>')
CLOSE_AB_RE = re.compile(r'</ab>')
N_ATTR_RE = re.compile(r'\bn="([^"]*)"')
PROVENANCE_FLAGS = ('<INFER/>', '<UNUSED/>', '<UNMARKED>')
PLACEHOLDER_GLOSS = '? - ?'


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def read_bytes(path):
    with open(path, 'rb') as f:
        return f.read()


def atomic_write_bytes(path, data):
    """Write ``data`` to ``path`` atomically: temp file in the same directory,
    fsync, then os.replace. A failed write leaves ``path`` untouched."""
    folder = os.path.dirname(os.path.abspath(path)) or '.'
    fd, tmp = tempfile.mkstemp(prefix='.pwab-reconcile-', suffix='.tmp', dir=folder)
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


class Row(object):
    """One tooltip row of pwab_input.txt."""
    __slots__ = ('lnum', 'text', 'key', 'idn', 'disp', 'tail')

    def __init__(self, lnum, text):
        self.lnum = lnum
        self.text = text
        m = ROW_RE.match(text)
        if m:
            self.key = m.group('key')
            self.idn = m.group('idn')
            self.disp = m.group('disp')
            self.tail = m.group('tail')
        else:
            self.key = self.idn = self.disp = self.tail = None

    @property
    def valid(self):
        return self.key is not None

    @property
    def flags(self):
        return [f for f in PROVENANCE_FLAGS if f in self.tail] if self.tail else []

    @property
    def sha256(self):
        return sha256_bytes(self.text.encode('utf-8'))


def split_lines(raw):
    """bytes -> list of line texts without terminators. UTF-8 only."""
    text = raw.decode('utf-8')
    if text.endswith('\n'):
        text = text[:-1]
    lines = text.split('\n') if text else []
    return [l[:-1] if l.endswith('\r') else l for l in lines]


def terminator_of(raw):
    return b'\r\n' if b'\r\n' in raw else b'\n'


def parse_rows(raw):
    """-> (lines, rows, problems, warnings). Blank and '#' lines are not rows.

    problems (fatal): a line that is not a tooltip row, or a duplicate key
    (the sqlite ``id`` column is UNIQUE, so a duplicate breaks the build).
    warnings (non-fatal): key != <id>. The operative file carries one such
    tombstone row (``; Med.``, disabled 26-12-2019 by a '; ' prefix on the
    key): its key can never equal an <ab> label, so it is reported and stays
    a <UNUSED/> candidate. A pending row with key != <id> is refused by apply.
    """
    lines = split_lines(raw)
    rows = []
    problems = []
    warnings = []
    for i, line in enumerate(lines, 1):
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        row = Row(i, line)
        if not row.valid:
            problems.append('line %d: not a tooltip row '
                            '(expected KEY<TAB><id>KEY</id> <disp>...</disp>): %r'
                            % (i, line[:80]))
            continue
        if row.key != row.idn:
            warnings.append('line %d: key %r != <id>%s</id> (disabled / tombstone row)'
                            % (i, row.key, row.idn))
        rows.append(row)
    first = {}
    for r in rows:
        if r.key in first:
            problems.append('line %d: duplicate key %r (first at line %d)'
                            % (r.lnum, r.key, first[r.key]))
        else:
            first[r.key] = r.lnum
    return lines, rows, problems, warnings


def scan_source(path):
    """Census of <ab> markup in the source text. Whole file is read as UTF-8."""
    raw = read_bytes(path)
    lines = split_lines(raw)
    plain = Counter()          # label -> instances of plain <ab>X</ab>
    plain_lines = {}           # label -> [1-based line numbers]
    attr = Counter()           # label -> instances of <ab n="...">X</ab>
    attr_n = Counter()         # n= reading -> instances
    open_tags = 0
    close_tags = 0
    paired = 0
    other_attr = 0
    for i, line in enumerate(lines, 1):
        if '<ab' not in line:
            close_tags += line.count('</ab>')
            continue
        open_tags += len(OPEN_AB_RE.findall(line))
        close_tags += line.count('</ab>')
        for m in AB_PAIR_RE.finditer(line):
            paired += 1
            attrs, label = m.group(1), m.group(2)
            if attrs.strip() == '':
                plain[label] += 1
                plain_lines.setdefault(label, []).append(i)
            else:
                attr[label] += 1
                nm = N_ATTR_RE.search(attrs)
                if nm:
                    attr_n[nm.group(1)] += 1
                else:
                    other_attr += 1
    return {
        'path': os.path.abspath(path),
        'sha256': sha256_bytes(raw),
        'bytes': len(raw),
        'lines': len(lines),
        'plain': plain,
        'plain_lines': plain_lines,
        'attr': attr,
        'attr_n': attr_n,
        'open_tags': open_tags,
        'close_tags': close_tags,
        'paired': paired,
        'other_attr': other_attr,
    }


def build_census(input_path, source_path=None):
    raw = read_bytes(input_path)
    lines, rows, problems, warnings = parse_rows(raw)
    keys = [r.key for r in rows]
    keyset = set(keys)
    out = {
        'tool': TOOL,
        'version': VERSION,
        'input': {
            'path': os.path.abspath(input_path),
            'sha256': sha256_bytes(raw),
            'bytes': len(raw),
            'lines': len(lines),
            'rows': len(rows),
            'structural_problems': problems,
            'structural_warnings': warnings,
        },
        'source': None,
        'ab': None,
        'tooltip': None,
        'quality': {
            'placeholder_rows': [r.key for r in rows if r.disp.strip() == PLACEHOLDER_GLOSS],
            'gloss_with_question_rows': [r.key for r in rows if '?' in r.disp],
        },
        'rows': [
            {'line': r.lnum, 'key': r.key, 'sha256': r.sha256, 'flags': r.flags}
            for r in rows
        ],
    }
    if source_path is None:
        return out, rows, problems
    src = scan_source(source_path)
    plain, attr = src['plain'], src['attr']
    labels = sorted(plain, key=lambda s: (s.casefold(), s))
    unkeyed = [s for s in labels if s not in keyset]
    never_plain = [k for k in keys if k not in plain]
    unused = [k for k in never_plain if k not in attr]
    out['source'] = {
        'path': src['path'], 'sha256': src['sha256'],
        'bytes': src['bytes'], 'lines': src['lines'],
    }
    out['ab'] = {
        'plain_instances': sum(plain.values()),
        'attr_instances': sum(attr.values()),
        'distinct_plain_labels': len(plain),
        'distinct_attr_n_readings': len(src['attr_n']),
        'open_tags': src['open_tags'],
        'close_tags': src['close_tags'],
        'paired': src['paired'],
        'attr_other_than_n': src['other_attr'],
    }
    out['tooltip'] = {
        'keys': len(keys),
        'keyed_labels': len(labels) - len(unkeyed),
        'unkeyed_labels': [
            {'label': s, 'instances': plain[s], 'lines': src['plain_lines'][s]}
            for s in unkeyed
        ],
        'never_plain_keys': never_plain,
        'unused_candidates': unused,       # <UNUSED/> candidates: flagged, never deleted
        'attr_only_keys': [k for k in never_plain if k in attr],
    }
    return out, rows, problems


def fmt_list(items, quote=True):
    q = (lambda s: '`%s`' % s) if quote else (lambda s: s)
    return ', '.join(q(x) for x in items) if items else '—'


def census_markdown(c):
    L = []
    L.append('| Denominator | Value |')
    L.append('|---|---|')
    L.append('| `pwab_input.txt` sha256 | `%s` (%d rows, %d bytes) |'
             % (c['input']['sha256'], c['input']['rows'], c['input']['bytes']))
    if c['source']:
        L.append('| `pw.txt` sha256 | `%s` (%d lines, %d bytes) |'
                 % (c['source']['sha256'], c['source']['lines'], c['source']['bytes']))
        a, t = c['ab'], c['tooltip']
        L.append('| plain `<ab>X</ab>` instances | %d |' % a['plain_instances'])
        L.append('| `<ab n="…">X</ab>` instances | %d |' % a['attr_instances'])
        L.append('| open `<ab` tags / `</ab>` / paired | %d / %d / %d |'
                 % (a['open_tags'], a['close_tags'], a['paired']))
        L.append('| distinct plain labels | **%d** |' % a['distinct_plain_labels'])
        L.append('| tooltip keys | %d |' % t['keys'])
        L.append('| labels with a tooltip key | %d |' % t['keyed_labels'])
        L.append('| **labels without a tooltip key** | **%d** |' % len(t['unkeyed_labels']))
        L.append('| keys never seen as a plain label | %d |' % len(t['never_plain_keys']))
        L.append('| of which attested under `n=` (not unused) | %d |' % len(t['attr_only_keys']))
        L.append('| `<UNUSED/>` candidates (flagged, not deleted) | %d |' % len(t['unused_candidates']))
        L.append('')
        if t['unkeyed_labels']:
            L.append('| Unkeyed label | Instances | Lines |')
            L.append('|---|---|---|')
            for u in t['unkeyed_labels']:
                L.append('| `%s` | %d | %s |'
                         % (u['label'], u['instances'],
                            ', '.join(str(x) for x in u['lines'][:12])))
            L.append('')
        if t['unused_candidates']:
            L.append('`<UNUSED/>` candidates: ' + fmt_list(t['unused_candidates']))
            L.append('')
    q = c['quality']
    L.append('| rows whose whole gloss is `%s` | %d |' % (PLACEHOLDER_GLOSS, len(q['placeholder_rows'])))
    L.append('| rows whose gloss contains `?` | %d |' % len(q['gloss_with_question_rows']))
    return '\n'.join(L) + '\n'


def cmd_census(args, out=None):
    out = out or sys.stdout
    source = args.source or os.environ.get('PW_SOURCE') or None
    if args.source is None and source:
        args.source = source
    c, rows, problems = build_census(args.input, args.source)
    for w in c['input']['structural_warnings']:
        out.write('WARN (non-fatal): %s\n' % w)
    if problems:
        for p in problems:
            out.write('STRUCTURAL PROBLEM: %s\n' % p)
    i, s = c['input'], c['source']
    out.write('input  %s\n  sha256 %s  rows %d  lines %d  bytes %d\n'
              % (i['path'], i['sha256'], i['rows'], i['lines'], i['bytes']))
    if s:
        a, t = c['ab'], c['tooltip']
        out.write('source %s\n  sha256 %s  lines %d  bytes %d\n'
                  % (s['path'], s['sha256'], s['lines'], s['bytes']))
        out.write('plain <ab>X</ab> instances %d ; distinct plain labels %d ; '
                  '<ab n=...> instances %d ; open %d / close %d / paired %d\n'
                  % (a['plain_instances'], a['distinct_plain_labels'],
                     a['attr_instances'], a['open_tags'], a['close_tags'], a['paired']))
        out.write('tooltip keys %d ; keyed labels %d ; UNKEYED labels %d\n'
                  % (t['keys'], t['keyed_labels'], len(t['unkeyed_labels'])))
        for u in t['unkeyed_labels']:
            out.write('  UNKEYED %-14s instances %-4d lines %s\n'
                      % (u['label'], u['instances'], ','.join(str(x) for x in u['lines'][:12])))
        out.write('keys never plain %d ; of which under n= %d ; <UNUSED/> candidates %d\n'
                  % (len(t['never_plain_keys']), len(t['attr_only_keys']),
                     len(t['unused_candidates'])))
        for k in t['unused_candidates']:
            out.write('  UNUSED-CANDIDATE %s\n' % k)
    else:
        out.write('source not given: coverage not computed (census of the tooltip file only)\n')
    out.write('gloss placeholder rows %d ; gloss with ? rows %d\n'
              % (len(c['quality']['placeholder_rows']), len(c['quality']['gloss_with_question_rows'])))
    if args.rows:
        for r in c['rows']:
            out.write('  row %4d  %-16s %s  %s\n'
                      % (r['line'], r['key'], r['sha256'], ' '.join(r['flags'])))
    if args.json:
        data = json.dumps(c, ensure_ascii=False, indent=1, sort_keys=True).encode('utf-8') + b'\n'
        atomic_write_bytes(args.json, data)
        out.write('json written: %s (%d bytes)\n' % (args.json, len(data)))
    if args.md:
        atomic_write_bytes(args.md, census_markdown(c).encode('utf-8'))
        out.write('markdown written: %s\n' % args.md)
    return 1 if problems else 0


def manifest_bytes(rows):
    L = ['# %s — per-row sha256 of the PW tooltip input (pwab_reconcile.py manifest)' % os.path.basename(DEFAULT_MANIFEST),
         '# line <TAB> key <TAB> sha256(row text, UTF-8, without line terminator)',
         '# regenerate deliberately with: python pwab_reconcile.py manifest']
    for r in rows:
        L.append('%d\t%s\t%s' % (r.lnum, r.key, r.sha256))
    return ('\n'.join(L) + '\n').encode('utf-8')


def cmd_manifest(args, out=None):
    out = out or sys.stdout
    raw = read_bytes(args.input)
    _, rows, problems, warnings = parse_rows(raw)
    if problems:
        for p in problems:
            out.write('STRUCTURAL PROBLEM: %s\n' % p)
        out.write('REFUSED: manifest not written for a structurally invalid input\n')
        return 1
    for w in warnings:
        out.write('WARN (non-fatal): %s\n' % w)
    data = manifest_bytes(rows)
    atomic_write_bytes(args.manifest, data)
    out.write('manifest written: %s (%d rows, sha256 %s)\n'
              % (args.manifest, len(rows), sha256_bytes(data)))
    return 0


def cmd_apply(args, out=None):
    out = out or sys.stdout
    raw = read_bytes(args.input)
    before = sha256_bytes(raw)
    lines, rows, problems, warnings = parse_rows(raw)
    if problems:
        for p in problems:
            out.write('STRUCTURAL PROBLEM in %s: %s\n' % (args.input, p))
        out.write('REFUSED: input is structurally invalid\n')
        return 1
    for w in warnings:
        out.write('WARN (non-fatal) in input: %s\n' % w)
    existing = {}
    for r in rows:
        existing.setdefault(r.key, r)
    praw = read_bytes(args.add)
    _, prow, pproblems, pwarnings = parse_rows(praw)
    if pproblems or pwarnings:
        for p in pproblems + pwarnings:
            out.write('PENDING PROBLEM in %s: %s\n' % (args.add, p))
        out.write('REFUSED: pending file is invalid; input untouched\n')
        return 1
    new, present = [], []
    for r in prow:
        old = existing.get(r.key)
        if old is None:
            new.append(r)
        elif old.text.split('\t', 1)[1] == r.text.split('\t', 1)[1]:
            present.append(r.key)
        else:
            out.write('CONFLICT: key %r already present with different data '
                      '(line %d); edit pwab_input.txt deliberately and '
                      'regenerate the manifest\n' % (r.key, old.lnum))
            out.write('REFUSED: input untouched\n')
            return 1
    new.sort(key=lambda r: (r.key.casefold(), r.key))
    if not new:
        out.write('added 0 rows; skipped %d present; %s unchanged '
                  '(sha256 %s, byte-identical)\n'
                  % (len(present), os.path.basename(args.input), before))
        return 0
    term = terminator_of(raw)
    data = raw
    if data and not data.endswith(b'\n'):
        data += term
    for r in new:
        data += r.text.encode('utf-8') + term
    atomic_write_bytes(args.input, data)
    after = sha256_bytes(data)
    out.write('added %d rows; skipped %d present\n' % (len(new), len(present)))
    for r in new:
        out.write('  + %-14s %s\n' % (r.key, r.sha256))
    out.write('%s sha256 %s (%d bytes) -> %s (%d bytes)\n'
              % (os.path.basename(args.input), before, len(raw), after, len(data)))
    return 0


def run_check(input_path, source_path, manifest_path, out):
    """The three-gate drift check. Returns (exit_code, census)."""
    ok = True
    raw = read_bytes(input_path)
    _, rows, problems, warnings = parse_rows(raw)
    # gate 1 — structural
    if problems:
        ok = False
        out.write('FAIL structural: %d problem(s)\n' % len(problems))
        for p in problems[:20]:
            out.write('  %s\n' % p)
    else:
        out.write('PASS structural: %d rows, every row a tooltip row, no duplicate key\n'
                  % len(rows))
    for w in warnings:
        out.write('WARN (non-fatal): %s\n' % w)
    # gate 2 — manifest
    current = manifest_bytes(rows).decode('utf-8').splitlines()[3:]
    if not os.path.exists(manifest_path):
        ok = False
        out.write('FAIL manifest: %s not found (run: python pwab_reconcile.py manifest)\n'
                  % manifest_path)
    else:
        committed = [l for l in split_lines(read_bytes(manifest_path))
                     if l and not l.startswith('#')]
        if committed == current:
            out.write('PASS manifest: %d row sha256 equal to %s\n'
                      % (len(current), os.path.basename(manifest_path)))
        else:
            ok = False
            cset, mset = set(current), set(committed)
            out.write('FAIL manifest: rows differ from %s\n' % os.path.basename(manifest_path))
            for l in sorted(mset - cset)[:12]:
                out.write('  committed only : %s\n' % l.replace('\t', '  '))
            for l in sorted(cset - mset)[:12]:
                out.write('  input only     : %s\n' % l.replace('\t', '  '))
            out.write('  (a reviewed change needs: python pwab_reconcile.py manifest)\n')
    # gate 3 — coverage
    if source_path is None:
        out.write('INCONCLUSIVE coverage: no source text (--source or PW_SOURCE); '
                  'missing evidence is never PASS\n')
        return 2, None
    c, _, _ = build_census(input_path, source_path)
    t = c['tooltip']
    if t['unkeyed_labels']:
        ok = False
        out.write('FAIL coverage: %d of %d attested plain <ab> labels have no tooltip key\n'
                  % (len(t['unkeyed_labels']), c['ab']['distinct_plain_labels']))
        for u in t['unkeyed_labels']:
            out.write('  UNKEYED %-14s instances %-4d lines %s\n'
                      % (u['label'], u['instances'], ','.join(str(x) for x in u['lines'][:12])))
    else:
        out.write('PASS coverage: %d / %d plain <ab> labels keyed (source sha256 %s)\n'
                  % (t['keyed_labels'], c['ab']['distinct_plain_labels'], c['source']['sha256']))
    return (0 if ok else 1), c


def cmd_check(args, out=None):
    out = out or sys.stdout
    source = args.source or os.environ.get('PW_SOURCE') or None
    code, c = run_check(args.input, source, args.manifest, out)
    out.write('CHECK %s\n' % {0: 'PASS', 1: 'FAIL', 2: 'INCONCLUSIVE'}[code])
    return code


class _Buf(object):
    def __init__(self):
        self.parts = []

    def write(self, s):
        self.parts.append(s)

    def text(self):
        return ''.join(self.parts)


def cmd_selftest(args, out=None):
    """Positive AND negative controls: each gate must pass on good input and
    refuse on bad input; apply must be byte-identical over a double run."""
    out = out or sys.stdout
    root = tempfile.mkdtemp(prefix='pwab-selftest-')
    src = os.path.join(root, 'pw.txt')
    inp = os.path.join(root, 'pwab_input.txt')
    man = os.path.join(root, 'pwab_rows.sha256')
    pend = os.path.join(root, 'pending.txt')
    results = []

    def note(name, passed, detail):
        results.append(passed)
        out.write('%s %-34s %s\n' % ('PASS' if passed else 'FAIL', name, detail))

    try:
        src_good = ('<L1> <ab>aa.</ab> x <ab n="dotted">dd.</ab> <ab>bb.</ab>\n'
                    '<L2> <ab>bb.</ab> <ab>ee ee.</ab>\n').encode('utf-8')
        inp_good = (b'aa.\t<id>aa.</id> <disp>A - a</disp>\n'
                    b'bb.\t<id>bb.</id> <disp>B - b</disp>\n'
                    b'ee ee.\t<id>ee ee.</id> <disp>E - e</disp>\n')
        atomic_write_bytes(src, src_good)
        atomic_write_bytes(inp, inp_good)
        b = _Buf()
        code = cmd_manifest(argparse.Namespace(input=inp, manifest=man), b)
        note('manifest writes', code == 0 and os.path.exists(man), b.text().strip())
        b = _Buf()
        code, _ = run_check(inp, src, man, b)
        note('check passes on good input', code == 0, 'exit %d' % code)

        # negative control 1 — simulated gap: a newly attested label without a key
        atomic_write_bytes(src, src_good + b'<L3> <ab>zz.</ab>\n')
        b = _Buf()
        code, _ = run_check(inp, src, man, b)
        note('check refuses simulated gap', code == 1 and 'FAIL coverage' in b.text()
             and 'zz.' in b.text(), 'exit %d' % code)
        atomic_write_bytes(src, src_good)

        # negative control 2 — tampered row (edit outside the reconciler)
        tampered = inp_good.replace(b'<disp>B - b</disp>', b'<disp>B - b!</disp>')
        atomic_write_bytes(inp, tampered)
        b = _Buf()
        code, _ = run_check(inp, src, man, b)
        note('check refuses tampered row', code == 1 and 'FAIL manifest' in b.text()
             and 'PASS coverage' in b.text(), 'exit %d' % code)
        atomic_write_bytes(inp, inp_good)

        # missing source is INCONCLUSIVE, never PASS
        b = _Buf()
        code, _ = run_check(inp, None, man, b)
        note('check inconclusive without source', code == 2 and 'INCONCLUSIVE' in b.text(),
             'exit %d' % code)

        # apply — double run byte-identical, idempotent, source untouched
        atomic_write_bytes(pend, b'cc.\t<id>cc.</id> <disp>C - c</disp> <INFER/>\n'
                                  b'# a comment line and a blank line are ignored\n\n'
                                  b'aa.\t<id>aa.</id> <disp>A - a</disp>\n')
        a1 = os.path.join(root, 'a1.txt')
        a2 = os.path.join(root, 'a2.txt')
        atomic_write_bytes(a1, inp_good)
        atomic_write_bytes(a2, inp_good)
        b = _Buf()
        c1 = cmd_apply(argparse.Namespace(input=a1, add=pend), b)
        h1 = sha256_bytes(read_bytes(a1))
        b2 = _Buf()
        c1b = cmd_apply(argparse.Namespace(input=a1, add=pend), b2)
        h1b = sha256_bytes(read_bytes(a1))
        b3 = _Buf()
        c2 = cmd_apply(argparse.Namespace(input=a2, add=pend), b3)
        h2 = sha256_bytes(read_bytes(a2))
        note('apply double run byte-identical',
             c1 == 0 and c1b == 0 and c2 == 0 and h1 == h1b == h2
             and b2.text().find('added 0 rows') >= 0 and 'cc.' in read_bytes(a1).decode('utf-8'),
             'sha %s.. / %s..' % (h1[:12], h2[:12]))
        note('apply keeps every prior row verbatim',
             read_bytes(a1).startswith(inp_good), '%d bytes prefix' % len(inp_good))
        src_sha = sha256_bytes(read_bytes(src))
        b = _Buf()
        code, _ = run_check(a1, src, os.path.join(root, 'none.sha256'), b)
        note('gate still refuses a missing manifest', code == 1 and 'FAIL manifest' in b.text()
             and sha256_bytes(read_bytes(src)) == src_sha, 'exit %d' % code)

        # negative control 3 — invalid pending row: refused, input untouched
        bad = os.path.join(root, 'bad.txt')
        atomic_write_bytes(bad, b'xx.\t<id>yy.</id> <disp>X - y</disp>\n')
        h_before = sha256_bytes(read_bytes(a2))
        b = _Buf()
        code = cmd_apply(argparse.Namespace(input=a2, add=bad), b)
        note('apply refuses <id> != key', code == 1 and 'REFUSED' in b.text()
             and sha256_bytes(read_bytes(a2)) == h_before, 'exit %d' % code)
    finally:
        shutil.rmtree(root, ignore_errors=True)
    n_pass = sum(1 for r in results if r)
    out.write('SELFTEST %s — %d / %d\n' % ('PASS' if n_pass == len(results) else 'FAIL',
                                           n_pass, len(results)))
    return 0 if n_pass == len(results) else 1


def main(argv=None):
    ap = argparse.ArgumentParser(prog=TOOL, description=__doc__.split('\n\n')[0])
    sub = ap.add_subparsers(dest='cmd')
    sub.required = True
    for name in ('census', 'check'):
        p = sub.add_parser(name)
        p.add_argument('--input', default=DEFAULT_INPUT)
        p.add_argument('--source', default=None,
                       help='csl-orig/v02/pw/pw.txt (or env PW_SOURCE)')
        if name == 'census':
            p.add_argument('--json', default=None, help='write the census as JSON (atomic)')
            p.add_argument('--md', default=None, help='write the census table as Markdown (atomic)')
            p.add_argument('--rows', action='store_true', help='list every row with its sha256')
        else:
            p.add_argument('--manifest', default=DEFAULT_MANIFEST)
    p = sub.add_parser('apply')
    p.add_argument('--add', required=True, help='pending-rows file (same row format)')
    p.add_argument('--input', default=DEFAULT_INPUT)
    p = sub.add_parser('manifest')
    p.add_argument('--input', default=DEFAULT_INPUT)
    p.add_argument('--manifest', default=DEFAULT_MANIFEST)
    sub.add_parser('selftest')
    args = ap.parse_args(argv)
    return {'census': cmd_census, 'check': cmd_check, 'apply': cmd_apply,
            'manifest': cmd_manifest, 'selftest': cmd_selftest}[args.cmd](args)


if __name__ == '__main__':
    # stdout must be able to carry non-ASCII keys on any console code page
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except (AttributeError, ValueError):
        pass
    sys.exit(main())
