"""Fixed public load families. Calibration and scored runs use distinct sizes."""
from random import Random

from model import DAY, Calendar, Find, Rule


def load(kind: str, calibration: bool = False):
    if kind not in ('long', 'shards'):
        raise ValueError(kind)
    days, n, seed = (12, 16, 6751) if calibration else (30, 36, 7643)
    rng = Random(seed)
    always = (Rule(0, days, 1, 0, DAY),)
    if kind == 'long':
        # A long clear runway follows a run of occupied days.
        blocked = (Rule(0, days * 2 // 3, 1, 0, DAY),)
        lengths = (59, 240, 311, 720)
    else:
        # Eight usable minutes between seven-minute reservations, then release.
        blocked = tuple(Rule(0, days - 2, 1, t, 7) for t in range(0, DAY, 15))
        lengths = (9, 10, 13, 19)
    queries = []
    for i in range(n):
        step = (1, 1, 2, 3)[i % 4]
        hi = (days // 2 if i % 5 == 0 else days) * DAY
        queries.append(Find(rng.randrange(2 * DAY), hi, rng.choice(lengths),
                            step, rng.randrange(step)))
    return Calendar(days, always, blocked), tuple(queries)


if __name__ == '__main__':
    from engine import plan
    from model import Meter
    for name in ('long', 'shards'):
        counts = Meter()
        res = plan(*load(name), counts)
        print(name, 'queries', len(res), 'none', res.count(None),
              'probes', counts.probes, 'expansions', counts.expansions)
