"""Counterexamples changed in memory only, never applied to the starter."""
NAMES = ('late', 'overlap', 'stale', 'equal_stale')


def mutate(code, name):
    if name == 'late':
        old = '                return t\n'
        new = ('                later = t + q.step\n'
               '                if self.index.accept(q, later, meter):\n'
               '                    return later\n'
               '                return t\n')
    elif name == 'overlap':
        old = '                return t\n'
        new = '                return q.lo if q.step == 1 else t\n'
    elif name == 'stale':
        old = '            slots = None\n'
        new = '            # BUG: query cache survived a calendar change.\n'
    elif name == 'equal_stale':
        # Simulate an optimizer that rebuilds the index but reuses stale
        # search state on equal calendars. Results and counts can still match.
        old = "            calendar = event.calendar\n            slots = None\n"
        new = ("            same = event.calendar == calendar\n"
               "            previous = slots if same else None\n"
               "            calendar = event.calendar\n"
               "            slots = None\n")
        code = code.replace('    calendar = initial\n',
                            '    previous = None\n    calendar = initial\n')
        anchor = '            slots = _Slots(expand(calendar, meter))\n'
        if code.count(anchor) != 1:
            raise ValueError('missing index construction')
        code = code.replace(anchor, anchor + '            if previous is not None:\n'
                            '                slots = previous\n')
    else:
        raise ValueError(name)
    if code.count(old) != 1:
        raise ValueError('mutation anchor is no longer unique')
    return code.replace(old, new)
