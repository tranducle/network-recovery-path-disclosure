"""Compare sorted bounds with exact enumeration on the cost grid."""

import csv
from fractions import Fraction
from itertools import permutations
from math import factorial

INF = "inf"


def read_grid(path):
    with path.open(encoding="utf-8", newline="") as f:
        data = csv.reader(f, strict=True)
        if next(data) != ["n", "action_costs", "path_costs", "eligible", "deadline"]:
            raise ValueError("Unexpected header")
        for row_id, (size, a, p, e, d) in enumerate(data, 1):
            actions = tuple(map(Fraction, a.split()))
            paths = tuple(map(Fraction, p.split()))
            bits = tuple(map(int, e.split()))
            if int(size) != len(actions):
                raise ValueError(f"Wrong action count in row {row_id}")
            yield row_id, actions, paths, bits, Fraction(d)


def off_grid_cases():
    # Each expected tuple specifies the extrema, class and common IDs.
    eps = Fraction(1, 2**60)
    for step, label in zip(range(-1, 4), ("none", "mixed", "mixed", "all", "all")):
        expected = (1, 1 + 2 * eps, label, [1] if step >= 2 else [])
        yield (f"epsilon_{step}", (0, 0), (0, 2 * eps), (1, 0), 1 + step * eps), expected
    h = 10**400
    for name, d, label, common in (
        ("below", h, "none", []),
        ("lower", h + 1, "mixed", []),
        ("inside", 2 * h, "mixed", []),
        ("upper", 2 * h + 1, "all", [2]),
        ("above", 2 * h + 2, "all", [2, 3]),
    ):
        expected = (h + 1, 2 * h + 1, label, common)
        yield (f"huge_{name}", (0, h, h + 1), (0, h, h), (0, 1, 1), d), expected
    for d, label in ((3, "mixed"), (4, "all")):
        yield (f"middle_{d}", (0, 2, 4), (9, 1, 0), (1, 1, 1), d), (1, 4, label, [])
    x, y, t = Fraction(1, 10), Fraction(1, 5), Fraction(13, 10)
    yield ("tie", (x, x), (y, y), (1, 1), t), (t, t, "all", [1, 2])
    yield ("empty", (0, 0), (0, 0), (0, 0), h), (INF, INF, "none", [])


def enumerate_row(row_id, a, p, bits, d):
    n = len(a)
    if n not in (2, 3) or len(p) != n or len(bits) != n:
        raise ValueError(f"Invalid dimensions in {row_id}")
    if min(a + p) < 0 or set(bits) - {0, 1}:
        raise ValueError(f"Invalid costs or permissions in {row_id}")

    outcomes = []
    common = set(range(1, n + 1))
    for paths in permutations(range(1, n + 1)):
        times = {i: a[i - 1] + 1 + p[j - 1] for i, j in enumerate(paths, 1) if bits[i - 1]}
        timely = sorted(i for i in times if times[i] <= d)
        common.intersection_update(timely)
        outcomes.append(
            {
                "paths": paths,
                "min_time": min(times.values(), default=INF),
                "timely": timely,
                "exists": bool(timely),
            }
        )

    successes = sum(item["exists"] for item in outcomes)
    minima = [item["min_time"] for item in outcomes]
    label = "none" if not successes else "all" if successes == len(outcomes) else "mixed"
    return {
        "row_id": row_id,
        "n": n,
        "action_costs": a,
        "path_costs": p,
        "eligible": bits,
        "deadline": d,
        "assignments": outcomes,
        "best": min(minima),
        "worst": max(minima),
        "classification": label,
        "common": sorted(common),
    }


def formula(a, p, bits, d):
    active = sorted(cost for cost, bit in zip(a, bits) if bit)
    descending = sorted(p, reverse=True)
    if not active:
        return INF, INF, "none", []
    best = 1 + active[0] + descending[-1]
    worst = min(1 + x + y for x, y in zip(active, descending))
    label = "none" if d < best else "mixed" if d < worst else "all"
    common = [
        i for i, (cost, bit) in enumerate(zip(a, bits), 1) if bit and cost + 1 + descending[0] <= d
    ]
    return best, worst, label, common


def count_failures(a, p, bits, d):
    """Count injections into nested sets of paths that miss the deadline."""
    sizes = sorted(sum(path > d - cost - 1 for path in p) for cost, bit in zip(a, bits) if bit)
    count = factorial(len(a) - len(sizes))
    for used, size in enumerate(sizes):
        count *= max(size - used, 0)
    return count


def checked(case, disagreements, expected=None):
    row = enumerate_row(*case)
    fields = ("best", "worst", "classification", "common")
    observed = tuple(row[key] for key in fields)
    checks = {"formula": formula(*case[1:])}
    if expected is not None:
        checks["hand_case"] = expected
    for test, prediction in checks.items():
        if observed != prediction:
            disagreements.append(
                {"row_id": case[0], "test": test, "observed": observed, "predicted": prediction}
            )
    failures = sum(not item["exists"] for item in row["assignments"])
    predicted = count_failures(*case[1:])
    if failures != predicted:
        disagreements.append(
            {
                "row_id": case[0],
                "test": "failure_count",
                "observed": failures,
                "predicted": predicted,
            }
        )
    return row
