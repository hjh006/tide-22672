"""Frozen scheduling contract. All times are synthetic integer minutes."""
from bisect import bisect_right
from dataclasses import dataclass
from time import perf_counter_ns

DAY = 1440
Span = tuple[int, int]


@dataclass(frozen=True)
class Rule:
    first: int
    until: int
    every: int
    minute: int
    length: int
    skip: tuple[int, ...] = ()


@dataclass(frozen=True)
class Calendar:
    days: int
    work: tuple[Rule, ...]
    busy: tuple[Rule, ...] = ()
    holidays: tuple[int, ...] = ()


@dataclass(frozen=True)
class Find:
    lo: int
    hi: int
    duration: int
    step: int = 1
    phase: int = 0


@dataclass(frozen=True)
class Replace:
    calendar: Calendar


@dataclass
class Meter:
    probes: int = 0
    expansions: int = 0
    occurrences: int = 0
    expansion_ns: int = 0


@dataclass(frozen=True)
class Index:
    work: tuple[Span, ...]
    busy: tuple[Span, ...]
    _work_starts: tuple[int, ...]
    _busy_starts: tuple[int, ...]

    def accept(self, q: Find, t: int, meter: Meter) -> bool:
        """Independent guard on each concrete start proposed by the engine."""
        meter.probes += 1
        end = t + q.duration
        if t < q.lo or end > q.hi or (t - q.phase) % q.step:
            return False
        i = bisect_right(self._work_starts, t) - 1
        if i < 0 or self.work[i][1] < end:
            return False
        j = bisect_right(self._busy_starts, end - 1) - 1
        return j < 0 or self.busy[j][1] <= t


def _spans(rules: tuple[Rule, ...], days: int, meter: Meter) -> list[Span]:
    spans = []
    for rule in rules:
        skipped = set(rule.skip)
        for day in range(rule.first, rule.until, rule.every):
            if day not in skipped:
                start = day * DAY + rule.minute
                spans.append((start, min(days * DAY, start + rule.length)))
                meter.occurrences += 1
    return spans


def _union(spans: list[Span]) -> tuple[Span, ...]:
    result: list[Span] = []
    for a, b in sorted(spans):
        if result and result[-1][1] >= a:
            result[-1] = (result[-1][0], max(result[-1][1], b))
        else:
            result.append((a, b))
    return tuple(result)


def expand(c: Calendar, meter: Meter) -> Index:
    """One canonical periodic expansion, including exception days and clipping."""
    start = perf_counter_ns()
    meter.expansions += 1
    work = _union(_spans(c.work, c.days, meter))
    blocked = _spans(c.busy, c.days, meter)
    blocked.extend((d * DAY, (d + 1) * DAY) for d in c.holidays)
    busy = _union(blocked)
    index = Index(work, busy, tuple(a for a, _ in work), tuple(a for a, _ in busy))
    meter.expansion_ns += perf_counter_ns() - start
    return index
