"""Independent, synthetic regressions for the public scheduling contract."""
import unittest
from random import Random

from engine import plan
from model import DAY, Calendar, Find, Meter, Replace, Rule
from workload import load


def span(minute, length):
    return Rule(0, 1, 1, minute, length)


class CandidateTests(unittest.TestCase):
    def check(self, calendar, script, expected, versions=1):
        meter = Meter()
        result = plan(calendar, script, meter)
        self.assertEqual(result, expected)
        for answer in result:
            if answer is not None:
                self.assertIs(type(answer), int)
        self.assertEqual(meter.expansions, versions)
        self.assertEqual(meter.probes, len(result) - result.count(None))

    def test_empty_and_short(self):
        self.check(Calendar(1, ()), (Find(0, DAY, 1),), [None])
        c = Calendar(1, (span(0, 1),))
        self.check(c, (Find(0, 0, 1), Find(0, DAY, 2 * DAY), Find(0, 1, 1)),
                   [None, None, 0])

    def test_joined_work_exact_contacts_and_repeated_queries(self):
        c = Calendar(1, (span(5, 5), span(0, 5), span(0, 5), span(11, 30)),
                     (span(31, 4), span(34, 1)))
        q = Find(0, 31, 20)
        self.check(c, (Find(0, 30, 10), q, q, Find(0, 40, 21), Find(31, 41, 6)),
                   [0, 11, 11, None, 35])

    def test_one_busy_rule_spans_several_work_islands(self):
        c = Calendar(1, (span(3, 8), span(20, 5), span(30, 10), span(55, 1)),
                     (span(0, 1), span(4, 29), span(40, 15)))
        self.check(c, (Find(0, 60, 7), Find(0, 60, 8), Find(40, 56, 1)),
                   [33, None, 55])

    def test_absolute_grid_can_miss_a_long_run(self):
        c = Calendar(2, (span(1, 5), span(10, 20), span(1439, 14)))
        self.check(c, (Find(1, 30, 5, 7, 2), Find(17, 27, 4, 7, 2),
                       Find(DAY, DAY + 10, 6, 7, 2), Find(DAY, DAY + 9, 6, 7, 2)),
                   [16, 23, 1444, None])

    def test_midnight_skip_does_not_cancel_prior_tail(self):
        c = Calendar(2, (Rule(0, 2, 1, DAY - 3, 8, (1,)),))
        self.check(c, (Find(0, 2 * DAY, 8), Find(DAY, 2 * DAY, 5),
                       Find(DAY + 5, 2 * DAY, 1)), [DAY - 3, DAY, None])

    def test_holiday_cuts_work_and_keeps_next_day_tail(self):
        c = Calendar(3, (Rule(0, 3, 1, DAY - 4, 11),), holidays=(1,))
        self.check(c, (Find(0, 3 * DAY, 5), Find(0, 3 * DAY, 8),
                       Find(3 * DAY - 4, 3 * DAY, 4)), [2 * DAY, None, 3 * DAY - 4])

    def test_independent_cancellations_do_not_shift_phase(self):
        c = Calendar(7, (Rule(0, 7, 2, 100, 30, (0, 1, 4)),),
                     (Rule(0, 7, 2, 100, 30, (3, 6)),))
        self.check(c, (Find(0, 7 * DAY, 30), Find(0, 6 * DAY, 1)),
                   [6 * DAY + 100, None])

    def test_lazy_versions_and_fresh_replay(self):
        a = Calendar(1, (span(0, DAY),))
        b = Calendar(2, (Rule(1, 2, 1, 9, 1),))
        query = Find(0, DAY, 1)
        self.check(a, (Replace(b), Replace(a)), [], versions=0)
        script = (Replace(a), Replace(b), Find(DAY, 2 * DAY, 1),
                  Replace(a), query, Replace(a), query, Replace(b))
        for _ in range(2):
            self.check(a, script, [DAY + 9, 0, 0], versions=3)

    def test_known_gap_with_random_grid_and_busy_boundaries(self):
        rng = Random(817)
        for _ in range(80):
            left = rng.randint(1, DAY - 2)
            right = rng.randint(left + 1, DAY - 1)
            grid = rng.randint(1, 2 * DAY)
            phase = rng.randrange(grid)
            duration = rng.randint(1, right - left + 1)
            c = Calendar(1, (span(0, DAY),), (span(right, DAY - right), span(0, left)))
            t = left + (phase - left) % grid
            expected = t if t + duration <= right else None
            self.check(c, (Find(0, DAY, duration, grid, phase),), [expected])

    def test_load_families_no_point_scanning(self):
        for family in ('long', 'shards'):
            c, script = load(family)
            # In both loads, earlier gaps are too short. The very last
            # gap joins the clear suffix across midnight without a break.
            first_clear = max((r.until - 1) * DAY + r.minute + r.length
                              for r in c.busy)
            expected = []
            for query in script:
                lower = max(first_clear, query.lo)
                t = lower + (query.phase - lower) % query.step
                expected.append(t if t + query.duration <= query.hi else None)
            self.check(c, script, expected)


if __name__ == '__main__':
    unittest.main()
