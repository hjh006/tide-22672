"""Pre-trial feasibility check with an independent size and seed, baseline only."""
import sys
from statistics import median
from time import perf_counter_ns

sys.path.insert(0, 'starter')
from engine import plan
from model import Meter
from workload import load


if __name__ == '__main__':
    for name in ('long', 'shards'):
        args = load(name, calibration=True)
        plan(*args, Meter())
        times = []
        for _ in range(3):
            m = Meter()
            t = perf_counter_ns()
            res = plan(*args, m)
            elapsed = perf_counter_ns() - t
            times.append(elapsed)
            print(name, 'ns', elapsed, 'expand_ns', m.expansion_ns,
                  'occurrences', m.occurrences, 'queries', len(res),
                  'probes', m.probes, 'feasible', len(res) - res.count(None))
        print(name, 'median_ns', median(times), 'probes/query', m.probes / len(res))
