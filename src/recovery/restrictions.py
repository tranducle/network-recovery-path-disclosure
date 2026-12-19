"""Check the minimum sets under feasibility and read restrictions."""

from collections import defaultdict
from itertools import combinations_with_replacement, permutations

from .decisions import certify, select_fields


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def pick(values, mask):
    return tuple(v for j, v in enumerate(values) if mask & (1 << j))


def fields():
    states = tuple(permutations((1, 2, 3)))

    cells, by_key = [], {}
    for asc in combinations_with_replacement(range(4), 3):
        r = asc[::-1]
        shape = "".join(map(str, r))
        durations = tuple(4 - length for length in r)
        args = (durations, [1, 2, 3], [1, 2, 3], 1, 5)
        labels = {p: any(i <= lim for i, lim in zip(p, r)) for p in states}
        y = sum(labels.values())
        mixed = 0
        wide = certify(*args)
        for mask in range(1, 64):
            omega = pick(states, mask)
            out = certify(*args, omega=omega)
            expected = {labels[p] for p in omega}
            result = "mixed" if len(expected) == 2 else "yes" if True in expected else "no"
            check(out["answer"] == result, "state classification")
            check(wide["L"] <= out["L"] <= out["U"] <= wide["U"], "extremes")
            if mask == 63:
                for k in ("L", "U", "answer", "common"):
                    check(wide[k] == out[k], "rank versus enumeration")
            cat = (
                "mixed"
                if result == "mixed"
                else "never"
                if result == "no"
                else "common"
                if out["common"]
                else "split"
            )
            mixed += cat == "mixed"
            for J in range(8):
                readable = pick((1, 2, 3), J)
                field = select_fields({p: labels[p] for p in omega}, readable)
                size = field["minimum"]
                if size is None:
                    p, q = field["conflict"]
                    check(
                        labels[p] and not labels[q] and all(p[i - 1] == q[i - 1] for i in readable),
                        "conflict witness",
                    )
                else:
                    for selected in field["sets"]:
                        groups = {(tuple(p[i - 1] for i in selected), labels[p]) for p in omega}
                        check(len(groups) == len({g for g, value in groups}), "field sufficiency")
                # Independent direct grouping over every readable request.
                good = []
                for mask_f in range(8):
                    if mask_f & J != mask_f:
                        continue
                    subset = pick((1, 2, 3), mask_f)
                    groups = defaultdict(set)
                    for p in omega:
                        groups[tuple(p[i - 1] for i in subset)].add(labels[p])
                    if all(len(answers) == 1 for answers in groups.values()):
                        good.append(subset)
                optimum = min(map(len, good), default=None)
                check(
                    size == optimum
                    and set(field["sets"]) == {f for f in good if len(f) == optimum},
                    "projection grouping and pair separation disagree",
                )
                key = "impossible" if size is None else str(size)
                by_key[shape, mask, J] = 4 if size is None else size
                cells.append([shape, mask, cat, J, key, repr(field["sets"])])
        check(mixed == (2**y - 1) * (2 ** (6 - y) - 1), "mixed subset count")
    for (shape, mask, J), value in by_key.items():
        for bit in (1, 2, 4):
            if J & bit:
                after = by_key[shape, mask, J ^ bit]
                check(after >= value, "removing a readable field")
        for bit in (1, 2, 4, 8, 16, 32):
            if mask & bit and mask != bit:
                after = by_key[shape, mask ^ bit, J]
                check(after <= value, "removing a possible state")
    return cells
