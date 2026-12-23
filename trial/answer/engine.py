"""Version-local availability search on half-open intervals."""
from model import Calendar, Find, Index, Meter, Replace, Span, expand


def _subtract(work: tuple[Span, ...], busy: tuple[Span, ...]) -> list[Span]:
    """Return the sorted maximal runs in work minus busy in O(W + B) time."""
    runs = []
    j = 0
    for left, right in work:
        # [left, cursor) has been settled. Never retire a block that
        # continues beyond right: it may also obscure the next work span.
        cursor = left
        while j < len(busy) and busy[j][0] < right:
            start, end = busy[j]
            if cursor < start:
                runs.append((cursor, start))
            cursor = max(cursor, end)
            if end > right:
                break
            j += 1
        if cursor < right:
            runs.append((cursor, right))
    return runs


class _Availability:
    """A tree over runs, never over time points.

    Each leaf stores a run length. An internal maximum rules out an entire
    subtree if every run is too short, even in a highly fragmented calendar.
    For F runs, building the tree takes O(F + 1) space and time.
    """

    def __init__(self, index: Index):
        self.index = index
        self.runs = _subtract(index.work, index.busy)
        size = 1
        while size < len(self.runs):
            size *= 2
        self.size = size
        lengths = [0] * (size * 2)
        for i, (left, right) in enumerate(self.runs, start=size):
            lengths[i] = right - left
        for i in range(size - 1, 0, -1):
            lengths[i] = max(lengths[2 * i], lengths[2 * i + 1])
        self.longest = lengths

    def first(self, query: Find, meter: Meter) -> int | None:
        """O(visited nodes), at most O(F + 1), O(log(F + 2)) stack.

        In the worst case a grid misses every long-enough run. Check
        grid-index bounds mathematically, then probe only the first hit.
        """
        return self._search(query, meter, 1, 0, self.size)

    def _search(self, query: Find, meter: Meter, node: int,
                begin: int, end: int) -> int | None:
        # Positive durations also rule out empty and padded subtrees.
        if self.longest[node] < query.duration:
            return None
        left = max(query.lo, self.runs[begin][0])
        right = min(query.hi, self.runs[min(end, len(self.runs)) - 1][1])
        # Bounds on integer k for t = phase + k*step. A node envelope
        # can contain gaps. At a leaf the bounds are necessary AND
        # sufficient since the entire clipped span is available.
        low = -((query.phase - left) // query.step)
        high = (right - query.duration - query.phase) // query.step
        if low > high:
            return None
        if end - begin == 1:
            t = query.phase + low * query.step
            if not self.index.accept(query, t, meter):
                raise AssertionError("run and canonical guard disagree")
            return t
        mid = (begin + end) // 2
        # Disjoint ordered runs make the first successful leaf final.
        found = self._search(query, meter, 2 * node, begin, mid)
        if found is not None:
            return found
        return self._search(query, meter, 2 * node + 1, mid, end)


def plan(initial: Calendar, script: tuple[Find | Replace, ...],
         meter: Meter) -> list[int | None]:
    """Even equal replacements invalidate both indexes. Build on first Find."""
    calendar = initial
    available = None
    answers = []
    for event in script:
        if isinstance(event, Replace):
            calendar = event.calendar
            available = None
            continue
        if available is None:
            available = _Availability(expand(calendar, meter))
        answers.append(available.first(event, meter))
    return answers
