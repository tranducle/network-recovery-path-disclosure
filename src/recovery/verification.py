"""Cross-check finite solutions and expose the individual cases behind the counts."""

from itertools import combinations, permutations
from math import inf

from .decisions import certify, select_fields


def names(indices):
    return " ".join(map(str, indices))


def assignment_rows(records):
    """Check the sorted decision against every path assignment, including ties."""
    yield ["record", "paths", "min_time", "timely_commands", "at_deadline"]
    for row in records:
        key = row["row_id"]
        eligible = {i for i, bit in enumerate(row["eligible"], 1) if bit}
        deadline = row["deadline"]
        result = certify(row["action_costs"], row["path_costs"], eligible, 1, deadline)
        times = {}
        for item in row["assignments"]:
            value = item["min_time"]
            times[item["paths"]] = inf if value == "inf" else value
            yield [key, names(item["paths"]), value, names(item["timely"]), int(value == deadline)]
        for bound, witness, target in (("L", "best", min), ("U", "worst", max)):
            if result[bound] != target(times.values()) or times[result[witness]] != result[bound]:
                raise ValueError(f"Record {key}: inconsistent {bound} or witness")
        answers = {time <= deadline for time in times.values()}
        label = "mixed" if len(answers) > 1 else "yes" if True in answers else "no"
        if result["answer"] != label or result["common"] != row["common"]:
            raise ValueError(f"Record {key}: inconsistent decision or common commands")


def field_rows(shapes):
    """Group assignments by visible values and check all smallest requests."""
    yield ["pattern", "fields", "sufficient", "minimum"]
    ids = (1, 2, 3)
    for row in shapes:
        pattern = row["shape_id"]
        labels = {
            paths: any(p <= length for p, length in zip(paths, row["shape"]))
            for paths in permutations(ids)
        }
        recorded = {s["fields"]: s["sufficient"] for s in row["subsets"]}
        sufficient = {}
        for size in range(4):
            for fields in combinations(ids, size):
                visible = {True: set(), False: set()}
                for paths, answer in labels.items():
                    visible[answer].add(tuple(paths[i - 1] for i in fields))
                sufficient[fields] = visible[True].isdisjoint(visible[False])
        if sufficient != recorded:
            raise ValueError(f"Pattern {pattern}: inconsistent field sufficiency")
        smallest = min(len(fields) for fields, ok in sufficient.items() if ok)
        minimal = {fields for fields, ok in sufficient.items() if ok and len(fields) == smallest}
        selected = select_fields(labels, ids)
        if minimal != set(row["minimum_sets"]) or minimal != set(selected["sets"]):
            raise ValueError(f"Pattern {pattern}: inconsistent minimum requests")
        for fields, ok in sufficient.items():
            yield [pattern, names(fields), int(ok), int(fields in minimal)]
