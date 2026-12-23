"""Working baseline. Replace its search algorithm without changing the contract."""
from model import Calendar, Find, Meter, Replace, expand


def plan(initial: Calendar, script: tuple[Find | Replace, ...],
         meter: Meter) -> list[int | None]:
    calendar = initial
    index = None
    answers = []
    for event in script:
        if isinstance(event, Replace):
            calendar = event.calendar
            index = None
            continue
        if index is None:
            index = expand(calendar, meter)
        first = event.lo + (event.phase - event.lo) % event.step
        for t in range(first, event.hi - event.duration + 1, event.step):
            if index.accept(event, t, meter):
                answers.append(t)
                break
        else:
            answers.append(None)
    return answers
