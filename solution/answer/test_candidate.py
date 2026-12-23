"""Regression tests independent of the search implementation."""
import unittest

from engine import plan
from model import DAY, Calendar, Find, Meter, Replace, Rule
from workload import load


class SlotTests(unittest.TestCase):
    def test_boundary_and_crossing_blocker(self):
        work = tuple(Rule(0, 1, 1, t, 10) for t in (10, 40, 50, 70))
        c = Calendar(1, work, (Rule(0, 1, 1, 16, 30),))
        qs = (Find(10, 60, 6), Find(11, 60, 14), Find(11, 60, 15))
        self.assertEqual(plan(c, qs, Meter()), [10, 46, None])

    def test_holiday_masks_only_one_date(self):
        c = Calendar(3, (Rule(0, 3, 1, 1430, 30),), holidays=(1,))
        qs = (Find(1429, 1600, 10), Find(1431, 2900, 10),
              Find(1440, 2900, 21), Find(2879, 2900, 16, 7, 3))
        self.assertEqual(plan(c, qs, Meter()), [1430, 2880, None, 2880])

    def test_skip_does_not_cancel_yesterday(self):
        c = Calendar(3, (Rule(0, 3, 1, 0, DAY),),
                     (Rule(0, 3, 1, 1430, 20, (1,)),))
        qs = (Find(1440, 1461, 11), Find(2870, 2890, 20))
        self.assertEqual(plan(c, qs, Meter()), [1450, 2870])

    def test_later_gap_when_grid_misses(self):
        c = Calendar(1, (Rule(0, 1, 1, 5, 6), Rule(0, 1, 1, 15, 13)))
        self.assertEqual(plan(c, (Find(0, 28, 6, 10, 2),), Meter()), [22])

    def test_replacement_is_lazy_and_invalidates(self):
        empty = Calendar(1, ())
        full = Calendar(1, (Rule(0, 1, 1, 0, DAY),))
        q = Find(0, 40, 40)
        meter = Meter()
        script = (q, Replace(empty), Replace(full), q, Replace(empty), q)
        self.assertEqual(plan(empty, script, meter), [None, 0, None])
        self.assertEqual(meter.expansions, 3)

    def test_no_per_minute_fallback(self):
        for kind in ('long', 'shards'):
            meter = Meter()
            answers = plan(*load(kind), meter)
            self.assertEqual(answers.count(None), 8)
            self.assertLessEqual(meter.probes, 4 * len(answers))
            self.assertEqual(meter.expansions, 1)


if __name__ == '__main__':
    unittest.main()
