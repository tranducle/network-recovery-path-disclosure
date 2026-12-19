"""Compare fixed and duration-based requests with all permissions held fixed."""

import csv
import io
from collections import Counter, defaultdict
from itertools import permutations


def rows(data):
    return csv.DictReader(io.StringIO(data.decode("utf-8-sig")))


def compare_grid(data):
    totals = Counter()
    optimal = Counter()
    by_shape = Counter()
    state_counts = defaultdict(Counter)
    examples = {}
    for row in rows(data):
        if row["n"] != "3" or row["eligible"] != "1 1 1":
            continue
        totals["eligible"] += 1
        d = tuple(map(int, row["action_costs"].split()))
        b = tuple(map(int, row["path_costs"].split()))
        h = int(row["deadline"])
        outcomes = {
            p: min(d[i] + 1 + b[p[i]] for i in range(3)) <= h for p in permutations(range(3))
        }
        if len(set(outcomes.values())) == 1:
            continue
        totals["mixed"] += 1
        shape = (h, d.count(1), b.count(1))
        by_shape[str(shape)] += 1
        (unique,) = [i for i in range(3) if d.count(d[i]) == 1]
        for kind, fields in [
            ("Fixed 1", (0,)),
            ("Fixed 2", (1,)),
            ("Fixed 3", (2,)),
            ("Distinct duration", (unique,)),
            ("Fixed pair", (0, 1)),
        ]:
            replies = defaultdict(set)
            for p, y in outcomes.items():
                replies[tuple(p[i] for i in fields)].add(y)
            unresolved = sum(len(replies[tuple(p[i] for i in fields)]) > 1 for p in outcomes)
            counts = state_counts[kind]
            counts["complete_records"] += int(unresolved == 0)
            counts["unresolved_states"] += unresolved
            counts["fields"] += len(fields) * len(outcomes)
            if kind.startswith("Fixed ") and not unresolved and len(fields) == 1:
                optimal[fields[0] + 1] += 1
            if len(fields) == 1:
                assert (unresolved == 0) == (fields[0] == unique)
        if h == 3 and b == (1, 3, 3) and d in {(1, 1, 3), (1, 3, 3)}:
            examples[str(d)] = {"field": unique + 1, "yes": sum(outcomes.values())}
    assert totals["eligible"] == 448
    assert sum(optimal.values()) == totals["mixed"] == 54
    assert set(by_shape.values()) == {9}
    return {
        "records": totals,
        "optimal_singleton": optimal,
        "counts": state_counts,
        "by_deadline_short_actions_fast_paths": by_shape,
        "examples": examples,
    }
