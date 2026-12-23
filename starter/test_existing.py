import unittest

from engine import plan
from model import Calendar, Find, Meter, Replace, Rule


class Existing(unittest.TestCase):
    def test_half_open(self):
        c = Calendar(1, (Rule(0, 1, 1, 5, 30),), (Rule(0, 1, 1, 9, 7),))
        qs = (Find(1, 20, 4), Find(7, 22, 6), Find(7, 21, 6))
        self.assertEqual(plan(c, qs, Meter()), [5, 16, None])

    def test_refresh(self):
        c = Calendar(2, (Rule(0, 2, 1, 120, 60),))
        q = Find(120, 2880, 55, 5, 1)
        self.assertEqual(plan(c, (q, Replace(Calendar(2, ())), q), Meter()),
                         [121, None])


if __name__ == '__main__':
    unittest.main()
