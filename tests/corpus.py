"""Plain records for a solver-free, integer-minute oracle and scenario builder."""
import random
from dataclasses import astuple


def calendar(days, work=(), busy=(), holidays=()):
    return [days, work, busy, holidays]


def rule(minute, length, first=0, end=1, every=1, skip=()):
    return [first, end, every, minute, length, skip]


def case(name, group, initial, script, edge=None):
    return dict(name=name, group=group, initial=initial, script=script, edge=edge)


def load_case(name, args):
    initial, script = args
    return case(name, 'load', astuple(initial), [astuple(q) for q in script])


def cases():
    whole = calendar(1, [rule(0, 1440)])
    no_work = calendar(1)
    yield case('zero_window', 'first', no_work,
               [[0, 0, 1], [0, 1440, 1], [12, 13, 2]], 'empty')
    yield case('first_or_later', 'first', whole, [[0, 45, 4], [12, 32, 21]])
    yield case('touch_and_overlap', 'first',
               calendar(1, [rule(110, 30), rule(0, 100), rule(100, 10),
                            rule(20, 5), rule(110, 30)],
                        [rule(39, 2), rule(20, 20), rule(45, 5), rule(50, 3)]),
               [[0, 20, 20], [0, 64, 21], [20, 45, 4], [54, 140, 86]], 'touch')
    yield case('long_blocker', 'first',
               calendar(1, [rule(t, 7) for t in (1, 19, 37, 68)],
                        [rule(0, 42), rule(44, 21)]),
               [[0, 130, 3], [0, 130, 2], [2, 32, 1], [68, 75, 7]])
    yield case('skip_each_kind', 'exceptions',
               calendar(7, [rule(210, 90, 0, 7, 2, (0, 1, 4))],
                        [rule(210, 90, 0, 7, 1, (2, 3))], [4, 6]),
               [[0, 10080, 90], [3100, 10080, 80], [4090, 9000, 5]], 'exception')
    yield case('holiday_spill', 'exceptions',
               calendar(4, [rule(1420, 60, end=4)],
                        [rule(1430, 28, end=4, skip=(2,))], [1, 3]),
               [[1420, 1490, 11], [1440, 3160, 20], [4290, 4450, 20],
                [4300, 4450, 21], [2880, 2930, 23]])
    yield case('exact_night', 'night',
               calendar(2, [rule(1410, 60), rule(30, 40, 1, 2)]),
               [[1400, 1510, 100], [1422, 1493, 71], [1433, 1500, 50, 13, 1]])
    yield case('clip_at_end', 'night',
               calendar(3, [rule(1421, 2880, 1, 3, 1, (2,))]),
               [[0, 4320, 1459], [2862, 4320, 1459], [4320, 4320, 1]], 'clip')
    yield case('skip_anchored', 'night',
               calendar(3, [rule(1430, 25, end=3, skip=(1,))],
                        [rule(1435, 10, end=3, skip=(1,))]),
               [[1440, 1455, 10], [2870, 2890, 1], [4305, 4320, 5]])
    yield case('grid_no_shift', 'grid',
               calendar(4, [rule(6, 7, end=4), rule(1000, 371, end=4)]),
               [[2, 5760, 7, 10, 1], [3, 5760, 9, 2880, 1011],
                [1441, 5760, 7, 97, 0], [3, 5760, 6, 7, 6]])
    yield case('endpoint_only', 'grid', whole,
               [[101, 114, 8, 17, 4], [101, 113, 8, 17, 4],
                [0, 1440, 1, 2880, 1439], [0, 1440, 1, 2880, 1440]])
    q = [0, 200, 12]
    yield case('replacement_only', 'update', whole, [dict(replace=no_work)])
    yield case('no_script', 'update', whole, [])
    yield case('refresh_and_resize', 'update', whole, [
        q, dict(replace=no_work), q, dict(replace=whole),
        dict(replace=calendar(3, [rule(100, 12, 2, 3)])),
        [0, 4320, 12], q, dict(replace=whole), q, dict(replace=whole), q,
        dict(replace=no_work)], 'refresh')
    yield case('max_horizon', 'update', calendar(366, [rule(0, 1440, 0, 366)]),
               [[501000, 527040, 2000, 1499, 100], [0, 527040, 1054080],
                dict(replace=no_work), [0, 1440, 30]])
    for seed in (226721, 226722, 226723, 226724):
        rng = random.Random(seed)

        def sample(days):
            def rows():
                result = []
                for _ in range(rng.randrange(1, 11)):
                    start = rng.randrange(days)
                    end = rng.randint(start + 1, days)
                    result.append(rule(rng.randrange(1440), rng.randint(1, 2600),
                                       start, end, rng.randint(1, 5),
                                       tuple(rng.choices(range(days), k=1))))
                return result

            return calendar(days, rows(), rows(), rng.choices(range(days), k=1))

        script = []
        for version in range(24):
            d = rng.randint(2, 9)
            c = sample(d)
            if version:
                script.append(dict(replace=c))
            else:
                initial = c
            for _ in range(13):
                lo = rng.randrange(d * 1440)
                hi = rng.randint(lo, d * 1440)
                step = rng.choice((1, 2, 3, 7, 29, 59, 1900))
                script.append([lo, hi, rng.randrange(1, 600), step, rng.randrange(step)])
        yield case(f'differential_{seed}', 'random', initial, script)


def availability(c):
    """Deliberately no dependency on model.py, indexes, or interval merging."""
    days, work, busy, holidays = c
    n = days * 1440
    open_at = bytearray(n)
    occurrences = 0
    # Paint work and then erase busy; cancellation applies to the origin day.
    for rows, paint in ((work, 1), (busy, 0)):
        for first, end, period, minute, length, exceptions in rows:
            for day in range(days):
                if (first <= day < end and (day - first) % period == 0
                        and day not in exceptions):
                    occurrences += 1
                    i = day * 1440 + minute
                    count = min(n - i, length)
                    open_at[i:i + count] = bytes([paint]) * count
    for day in holidays:
        open_at[1440 * day:1440 * (day + 1)] = bytes(1440)
    run = [0] * (n + 1)
    for i in reversed(range(n)):
        if open_at[i]:
            run[i] = run[i + 1] + 1
    return run, occurrences


def oracle(record):
    current = record['initial']
    run = None
    answers = []
    expansions = occurrences = 0
    for op in record['script']:
        if isinstance(op, dict):
            current = op['replace']
            run = None
            continue
        if run is None:
            run, count = availability(current)
            expansions += 1
            occurrences += count
        lo, hi, length = op[:3]
        step = op[3] if len(op) >= 4 else 1
        phase = op[4] if len(op) >= 5 else 0
        for t in range(lo, hi - length + 1):
            if t % step == phase and run[t] >= length:
                answers.append(t)
                break
        else:
            answers.append(None)
    return dict(answers=answers, expansions=expansions, occurrences=occurrences)
