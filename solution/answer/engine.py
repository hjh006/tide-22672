"""Interval subtraction followed by a chronological max-length tree."""
from model import Calendar, Find, Index, Meter, Replace, Span, expand


def _gaps(index: Index) -> list[Span]:
    """Subtract sorted, merged busy spans in O(work + busy + gaps) time."""
    free = []
    j = 0
    for left, right in index.work:
        while j < len(index.busy) and index.busy[j][1] <= left:
            j += 1
        cursor = left
        while j < len(index.busy) and index.busy[j][0] < right:
            a, b = index.busy[j]
            if cursor < a:
                free.append((cursor, a))
            cursor = max(cursor, b)
            if cursor >= right:
                # This blocker may also overlap the next work interval.
                break
            j += 1
        if cursor < right:
            free.append((cursor, right))
    return free


class _Slots:
    """Linear build and space. A node stores the longest gap below it."""

    def __init__(self, index: Index):
        self.index = index
        self.gaps = _gaps(index)
        base = 1
        while base < len(self.gaps):
            base *= 2
        self.base = base
        self.longest = [0] * (2 * base)
        for i, (a, b) in enumerate(self.gaps):
            self.longest[base + i] = b - a
        for i in range(base - 1, 0, -1):
            self.longest[i] = max(self.longest[2 * i], self.longest[2 * i + 1])

    def first(self, q: Find, meter: Meter) -> int | None:
        """Visit V = O(G+1) nodes. A hit adds O(log(W+B+2)) for accept."""
        if q.duration > q.hi - q.lo:
            return None
        stack = [(1, 0, self.base)]
        while stack:
            node, lo, hi = stack.pop()
            if self.longest[node] < q.duration or lo >= len(self.gaps):
                continue
            if self.gaps[lo][0] + q.duration > q.hi:
                continue
            if self.gaps[min(hi, len(self.gaps)) - 1][1] < q.lo + q.duration:
                continue
            if node < self.base:
                mid = (lo + hi) // 2
                stack.append((2 * node + 1, mid, hi))
                stack.append((2 * node, lo, mid))
                continue
            a, b = self.gaps[lo]
            lower = max(q.lo, a)
            t = lower + (q.phase - lower) % q.step
            if t + q.duration <= min(q.hi, b):
                if not self.index.accept(q, t, meter):
                    raise RuntimeError("slot and canonical check disagree")
                return t
        return None


def plan(initial: Calendar, script: tuple[Find | Replace, ...],
         meter: Meter) -> list[int | None]:
    """Drop the whole index on Replace. Only queried versions incur a build."""
    calendar = initial
    slots = None
    answers = []
    for event in script:
        if isinstance(event, Replace):
            calendar = event.calendar
            slots = None
            continue
        if slots is None:
            slots = _Slots(expand(calendar, meter))
        answers.append(slots.first(event, meter))
    return answers
