"""Small-record decision and field selection. The public interface uses one-based names."""

from itertools import combinations
from math import inf, isfinite
from numbers import Rational


def assignments(states, n):
    universe = set(range(1, n + 1))
    omega = tuple(dict.fromkeys(tuple(state) for state in states))
    if not omega or any(len(p) != n or set(p) != universe for p in omega):
        raise ValueError("Supply a nonempty set of permutations of 1 through n")
    return omega


def certify(d, b, eligible, s, H, omega=None):
    """Return the existence verdict, bounds, a fastest and a slowest witness and common actions.

    Pass omega=None only when all bijections are known to be feasible.
    Use exact units (integers or fractions) for comparisons at a boundary.
    """
    n = len(d)
    ids = set(range(1, n + 1))
    E = set(eligible)
    if n not in (2, 3) or len(b) != n or not E <= ids:
        raise ValueError("Invalid dimensions or eligibility set")
    # isfinite converts exact integers and fractions to float, which may overflow.
    if any((not isinstance(v, Rational) and not isfinite(v)) or v < 0 for v in [*d, *b, s, H]):
        raise ValueError("Use finite nonnegative times")
    a = {i: d[i - 1] if i in E else inf for i in ids}

    def time(i, j):
        return a[i] + s + b[j - 1] if i in E else inf

    def fastest(p):
        return min(time(i, j) for i, j in enumerate(p, 1))

    if omega is None:
        rows = sorted(ids, key=lambda i: (a[i], i))
        paths = sorted(ids, key=lambda j: (b[j - 1], j))

        def match(columns):
            result = [None] * n
            for i, j in zip(rows, columns):
                result[i - 1] = j
            return tuple(result)

        best, worst = match(paths), match(reversed(paths))
        common = {i for i in E if time(i, paths[-1]) <= H}
    else:
        states = assignments(omega, n)
        best = min(states, key=fastest)
        worst = max(states, key=fastest)
        common = {i for i in E if all(time(i, p[i - 1]) <= H for p in states)}
    L, U = fastest(best), fastest(worst)
    answer = "no" if H < L else "yes" if H >= U else "mixed"
    return {
        "answer": answer,
        "L": L,
        "U": U,
        "best": best,
        "worst": worst,
        "common": sorted(common),
    }


def select_fields(labels, readable):
    """All smallest fixed field requests, or a conflicting pair even after reading all fields."""
    if not labels:
        raise ValueError("Empty label map")
    n = len(next(iter(labels)))
    states = assignments(labels, n)
    J = frozenset(readable)
    if n not in (2, 3) or not J <= set(range(1, n + 1)):
        raise ValueError("Invalid readable fields")
    edges = set()
    for p, q in combinations(states, 2):
        if labels[p] == labels[q]:
            continue
        edge = frozenset(i for i in J if p[i - 1] != q[i - 1])
        if not edge:
            pair = (p, q) if labels[p] else (q, p)
            return {"minimum": None, "sets": [], "conflict": pair}
        edges.add(edge)
    for size in range(len(J) + 1):
        choices = [
            F
            for F in combinations(sorted(J), size)
            if all(not edge.isdisjoint(F) for edge in edges)
        ]
        if choices:
            return {"minimum": size, "sets": choices, "conflict": None}
    raise ArithmeticError("All nonempty edges must meet J")
