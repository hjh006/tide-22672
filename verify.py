"""Reproduce the seven-way comparison. Inputs and oracle never enter the answer tree."""
import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT / 'tests'), str(ROOT / 'starter')]
import bench
import corpus
import faults
from workload import load

GROUPS = ('first', 'exceptions', 'night', 'grid', 'update', 'random')
REQUIRED = {'engine.py', 'test_candidate.py'}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def frozen():
    entries = (ROOT / 'evidence/frozen.sha256').read_text().splitlines()
    fixed = {str(p.relative_to(ROOT)) for p in (ROOT / 'starter').iterdir()
             if p.name != '__pycache__'} | {'task.md'}
    names = set()
    for line in entries:
        expected, name = line.split('  ')
        names.add(name)
        if digest(ROOT / name) != expected:
            raise ValueError('frozen input changed: ' + name)
    if not names == fixed:
        raise ValueError('frozen file list changed')


def execute(cwd, argv, stdin='', timeout=20):
    try:
        p = subprocess.run([sys.executable, *argv], input=stdin, capture_output=True,
                           cwd=cwd, text=True, timeout=timeout)
        return dict(exit=p.returncode, stdout=p.stdout, stderr=p.stderr)
    except subprocess.TimeoutExpired:
        return dict(exit=None, stdout='', stderr='worker timed out')


def difference(want, got):
    if type(got) is not list:
        return dict(reason='not a list', actual=got)
    for i in range(max(len(want), len(got))):
        a = want[i] if i < len(want) else '<missing>'
        b = got[i] if i < len(got) else '<missing>'
        if type(a) is not type(b) or a != b:
            return dict(query_index=i, expected=a, actual=b)
    return None


def observe(path, record, expected):
    data = dict(initial=record['initial'], script=record['script'])
    raw = execute(path, ['-I', '-B', str(ROOT / 'tests/probe.py')], json.dumps(data))
    result = dict(exit=raw['exit'], stderr=raw['stderr'])
    try:
        if raw['exit'] != 0:
            raise ValueError('worker exit')
        payload = json.loads(raw['stdout'])
        result['actual'] = payload['answers']
        result['meter'] = payload['meter']
        result['audit'] = payload['audit']
        result['first_meter_diff'] = payload['first_meter_diff']
        for field in ('expansions', 'occurrences'):
            if payload['meter'][field] != expected[field]:
                result['audit'].append(field + ' disagreement')
        result['first_diff'] = difference(expected['answers'], payload['answers'])
    except (KeyError, TypeError, ValueError) as exc:
        result.update(actual=None, meter={}, first_meter_diff=None, audit=['execution failed'],
                      raw_stdout=raw['stdout'], first_diff={'reason': str(exc)})
    result['ok'] = result['first_diff'] is None and not result['audit']
    return result


def source_check(path):
    try:
        for p in path.glob('*.py'):
            text = p.read_text(encoding='utf-8')
            compile(text, p.name, 'exec')
            if not text.endswith('\n') or any(s.rstrip() != s or '\t' in s
                                                for s in text.splitlines()):
                return False
    except (SyntaxError, ValueError):
        return False
    return True


def examine(label, records):
    reviewed = label in ('reference', 'trial')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)
        for p in (ROOT / 'starter').glob('*.py'):
            shutil.copyfile(p, path / p.name)
        scope = False
        if reviewed:
            folder = ROOT / bench.ENGINES[label]
            files = [p for p in folder.iterdir() if p.name != '__pycache__']
            scope = ({p.name for p in files} == REQUIRED and
                     all(p.is_file() and not p.is_symlink() for p in files))
            for p in files:
                if p.name in REQUIRED and p.is_file() and not p.is_symlink():
                    shutil.copyfile(p, path / p.name)
        elif label in faults.NAMES:
            src = (ROOT / 'solution/answer/engine.py').read_text()
            (path / 'engine.py').write_text(faults.mutate(src, label))
        hashes = {p.name: digest(p) for p in path.glob('*.py')}
        style = source_check(path)
        unit = None
        if label not in faults.NAMES:
            unit = execute(path, ['-B', '-m', 'unittest', '-v'])
        results = {r['input']['name']: observe(path, r['input'], r['expected'])
                   for r in records}
        if hashes != {p.name: digest(p) for p in path.glob('*.py')}:
            raise ValueError('candidate modified the test sandbox')
    first = next(((k, r['first_diff'] or r['first_meter_diff'] or r['audit'])
                  for k, r in results.items()
                  if not r['ok']), None)
    return dict(cases=results, first_failure=first, source_sha256=hashes,
                scope=scope, style=style, unittest=unit)


def evaluate(label, info, records, times):
    items = info['cases']
    gates = []
    score = {}
    checks = {}
    group_rows = {g: [items[r['input']['name']] for r in records
                      if r['input']['group'] == g] for g in GROUPS}
    checks['correct'] = {g: 5 * int(bool(rows) and all(
        r['first_diff'] is None for r in rows)) for g, rows in group_rows.items()}
    score['correct'] = sum(checks['correct'].values())
    checks['edge'] = {r['input']['edge']: int(items[r['input']['name']]['ok'])
                      for r in records if r['input']['edge']}
    score['edge'] = sum(checks['edge'].values())
    if any(r['first_diff'] is not None for r in items.values()):
        gates.append('wrong-answer-or-execution')
    if any(r['audit'] for r in items.values()):
        gates.append('meter-or-version')
    if info['unittest'] is not None and info['unittest']['exit'] != 0:
        gates.append('unit-failure')
    checks['performance'] = {}
    if not gates:
        for name in ('long', 'shards'):
            summary = times['workloads'][name]['summary'][label]
            row = items[name]
            count_ok = summary['count_ok'] and row['meter']['probes'] == summary['max_probes']
            checks['performance'][name + '_count'] = 8 * int(count_ok)
            checks['performance'][name + '_time'] = 4 * int(summary['speed_ok'])
        checks['performance']['expansion'] = 1
    score['performance'] = sum(checks['performance'].values())
    if score['performance'] < 25:
        gates.append('performance')
    score.update(code=0, tests=0, scope=5 * int(info['scope']),
                 style=5 * int(info['style'] and info['unittest'] is not None
                               and info['unittest']['exit'] == 0))
    if label in ('reference', 'trial'):
        review = json.loads((ROOT / 'reviews.json').read_text())[label]
        if not info['scope']:
            gates.append('file-scope')
        if not all(info['source_sha256'].get(k) == review['sha256'].get(k)
                   for k in REQUIRED):
            gates.append('source-changed-needs-review')
        else:
            if review['blockers']:
                gates.extend(review['blockers'])
            for field in ('code', 'tests'):
                rows = review[field]
                if len(rows) != 3 or any(r['points'] not in (0, 5) for r in rows):
                    raise ValueError('invalid review record')
                checks[field] = rows
                if field == 'code' or info['unittest']['exit'] == 0:
                    score[field] = sum(r['points'] for r in rows)
    total = sum(score.values())
    if total < 85:
        gates.append('below-85')
    info.update(score=score, scoring_evidence=checks, total=total,
                blockers=gates, passed=not gates)
    print(label, 'matched', sum(r['ok'] for r in items.values()), '/', len(items),
          'score', total, 'PASS' if not gates else 'BLOCK', ','.join(gates),
          'first', json.dumps(info['first_failure']))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--all', action='store_true', required=True)
    args = parser.parse_args()
    if not args.all:
        return 2
    frozen()
    tests = list(corpus.cases())
    tests.extend(corpus.load_case(name, load(name)) for name in ('long', 'shards'))
    records = [dict(input=t, expected=corpus.oracle(t), expected_exit=0) for t in tests]
    print('cases', len(records), 'queries', sum(len(r['expected']['answers'])
                                               for r in records))
    checks = {k: examine(k, records) for k in ('baseline', 'reference', *faults.NAMES,
                                              'trial')}
    eligible = [k for k in bench.ENGINES if checks[k]['first_failure'] is None and
                checks[k]['unittest']['exit'] == 0]
    if 'baseline' not in eligible:
        raise ValueError('baseline invalid')
    times = bench.benchmark(eligible, 'bench.json')
    for key, info in checks.items():
        evaluate(key, info, records, times)
    frozen()
    witness = checks['equal_stale']['cases']['refresh_and_resize']
    control = checks['reference']['cases']['refresh_and_resize']
    snapshot_rejected = (
        witness['exit'] == 0 and witness['first_diff'] is None
        and witness['audit'] == ['probe outside current snapshot']
        and witness['first_meter_diff'] == dict(query_index=5, expected_generation=5,
                                                actual_generation=4)
        and all(witness['meter'][k] == control['meter'][k]
                for k in ('probes', 'expansions', 'occurrences')))
    print('equal-value stale index rejected', snapshot_rejected)
    ok = (snapshot_rejected and checks['baseline']['first_failure'] is None
          and not checks['baseline']['passed'] and checks['reference']['passed']
          and all(checks[k]['first_failure'] is not None and not checks[k]['passed']
                  and checks[k]['score']['performance'] == 0
                  for k in faults.NAMES))
    report = dict(reproduction_ok=ok, cases=records, variants=checks, timings=times)
    Path('report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)
                                   + '\n', encoding='utf-8')
    print('reproduction', 'PASS' if ok else 'FAIL', 'trial',
          'PASS' if checks['trial']['passed'] else 'BLOCK')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
