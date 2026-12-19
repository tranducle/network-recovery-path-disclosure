"""Check every subset of readable fields and each renaming of the commands."""

import csv
from itertools import combinations, combinations_with_replacement, permutations, product

IDS = (1, 2, 3)
ORDERS = tuple(permutations(IDS))
SUBSETS = tuple(s for k in range(4) for s in combinations(IDS, k))


def read_inputs(path):
    with path.open(encoding="utf-8", newline="") as src:
        reader = csv.reader(src)
        if next(reader) != ["row_1", "row_2", "row_3"]:
            raise ValueError("Unexpected column names")
        rows = [tuple(map(int, row)) for row in reader]
    expected = set(combinations_with_replacement(range(3, -1, -1), 3))
    if set(rows) != expected or len(rows) != len(expected):
        raise ValueError("Expected each valid prefix shape exactly once")
    return rows


def select(values, fields):
    return tuple(values[i - 1] for i in fields)


def restore(values, new_to_old):
    original = [None] * len(IDS)
    for i, value in zip(new_to_old, values):
        original[i - 1] = value
    return tuple(original)


def solve(shape, new_to_old):
    # Relabel before grouping assignments by their visible fields.
    answers = {a: any(path <= length for path, length in zip(a, shape)) for a in ORDERS}
    labels = [{"assignment": a, "answer": y} for a, y in answers.items()]
    subsets = []
    failures = {}
    for fields in SUBSETS:
        classes = {}
        for a, answer in answers.items():
            key = select(a, fields)
            classes.setdefault(key, {True: [], False: []})[answer].append(a)
        conflicts = {
            pair for group in classes.values() for pair in product(group[True], group[False])
        }
        # Check every opposite-label pair independently.
        direct = {
            (a, b)
            for a, b in product(ORDERS, repeat=2)
            if answers[a] and not answers[b] and all(a[i - 1] == b[i - 1] for i in fields)
        }
        if conflicts != direct:
            raise ArithmeticError("Conflicting pairs disagree")
        record = {"fields": fields, "sufficient": not conflicts}
        if conflicts:
            # Use original names only to break ties between witnesses.
            yes, no = min(conflicts, key=lambda pair: tuple(restore(a, new_to_old) for a in pair))
            failures[fields] = record["witness"] = {"yes": yes, "no": no}
        subsets.append(record)
    good = [s for s in SUBSETS if s not in failures]
    minimum_size = min(map(len, good))
    minimum_sets = [s for s in good if len(s) == minimum_size]
    witnesses = []
    for s in minimum_sets:
        for i in s:
            remaining = tuple(j for j in s if j != i)
            pair = failures[remaining]
            if pair["yes"][i - 1] == pair["no"][i - 1]:
                raise ArithmeticError("The removed field does not distinguish this pair")
            witnesses.append({"fields": s, "removed": i, **pair})
    return {
        "shape": shape,
        "labels": labels,
        "subsets": subsets,
        "minimum_size": minimum_size,
        "minimum_sets": minimum_sets,
        "witnesses": witnesses,
    }


def map_back(result, order):
    def fields(s):
        return tuple(sorted(select(order, s)))

    def pair(w):
        return {k: restore(w[k], order) for k in ("yes", "no")}

    labels = [
        {"assignment": restore(r["assignment"], order), "answer": r["answer"]}
        for r in result["labels"]
    ]
    subsets = []
    for r in result["subsets"]:
        s = {"fields": fields(r["fields"]), "sufficient": r["sufficient"]}
        if "witness" in r:
            s["witness"] = pair(r["witness"])
        subsets.append(s)
    witnesses = [
        {"fields": fields(w["fields"]), "removed": order[w["removed"] - 1], **pair(w)}
        for w in result["witnesses"]
    ]
    return {
        "shape": restore(result["shape"], order),
        "labels": sorted(labels, key=lambda r: r["assignment"]),
        "subsets": sorted(subsets, key=lambda r: SUBSETS.index(r["fields"])),
        "minimum_size": result["minimum_size"],
        "minimum_sets": sorted(fields(s) for s in result["minimum_sets"]),
        "witnesses": sorted(witnesses, key=lambda w: (w["fields"], w["removed"])),
    }


def verify_row(shape_id, shape):
    original = solve(shape, IDS)
    renamings = []
    for order in ORDERS:
        local = solve(select(shape, order), order)
        recovered = map_back(local, order)
        matches = {key: recovered[key] == value for key, value in original.items()}
        mismatches = [key for key, equal in matches.items() if not equal]
        renamings.append(
            dict(
                new_to_old=order, **local, back_check={"matches": matches, "mismatches": mismatches}
            )
        )
    return dict(shape_id=shape_id, **original, renamings=renamings)
