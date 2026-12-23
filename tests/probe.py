"""Execute a single JSON input, without expected results, in a fresh process."""
import json
import sys
from dataclasses import asdict
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
import model


def calendar(row):
    def rules(rows):
        return tuple(model.Rule(*r[:5], tuple(r[5])) for r in rows)
    days, work, busy, holidays = row
    return model.Calendar(days, rules(work), rules(busy), tuple(holidays))


def run(data):
    initial = calendar(data['initial'])
    events = tuple(model.Replace(calendar(e['replace'])) if isinstance(e, dict)
                   else model.Find(*e) for e in data['script'])
    meter = model.Meter()
    consulted = []
    checks = {}
    version_by_id = {}
    query_by_id = {}
    current = initial
    dirty = True
    for item in events:
        if isinstance(item, model.Replace):
            current = item.calendar
            dirty = True
        else:
            if dirty:
                consulted.append(current)
                dirty = False
            # Count queried versions, not calendar values. An equal Replace
            # starts a distinct version, even if no input fields changed.
            query_by_id[id(item)] = len(query_by_id)
            version_by_id[id(item)] = len(consulted)
    seen = []
    expansion_number = {}
    first_meter_diff = None
    audit = []
    probes = 0
    orig_expand, orig_accept = model.expand, model.Index.accept

    def expanded(c, m):
        if m is not meter:
            audit.append('different expansion meter')
        index = orig_expand(c, m)
        seen.append(c)
        expansion_number[id(index)] = len(seen)
        return index

    def accepted(idx, q, t, m):
        nonlocal probes, first_meter_diff
        probes += 1
        if m is not meter or type(t) is not int:
            audit.append('bad probe meter or start type')
        expected = version_by_id.get(id(q))
        actual = expansion_number.get(id(idx))
        if expected is None or actual != expected:
            audit.append('probe outside current snapshot')
            if first_meter_diff is None:
                first_meter_diff = dict(query_index=query_by_id.get(id(q)),
                                        expected_generation=expected,
                                        actual_generation=actual)
        valid = orig_accept(idx, q, t, m)
        if valid:
            checks.setdefault(id(q), set()).add(t)
        return valid

    model.expand, model.Index.accept = expanded, accepted
    import engine
    answers = engine.plan(initial, events, meter)
    if type(answers) is not list or not all(a is None or type(a) is int for a in answers):
        audit.append('output type')
    if seen != consulted or len(seen) != meter.expansions:
        audit.append('bad expansion history')
    if probes != meter.probes:
        audit.append('probe counter disagreement')
    queries = [x for x in events if isinstance(x, model.Find)]
    for i, (q, t) in enumerate(zip(queries, answers)):
        if t is not None and t not in checks.get(id(q), ()):
            audit.append(f'unconfirmed answer at query {i}')
            break
    return dict(answers=answers, meter=asdict(meter), audit=sorted(set(audit)),
                first_meter_diff=first_meter_diff)


if __name__ == '__main__':
    print(json.dumps(run(json.load(sys.stdin)), separators=(',', ':')))
