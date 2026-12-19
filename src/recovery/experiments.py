"""Enumerate the finite cases, score recorded outcomes and build table rows."""

import csv
import json
from collections import Counter
from hashlib import sha256
from itertools import combinations_with_replacement, product
from pathlib import Path

from . import assignments, field_choice, prefixes, replay, restrictions, tables, verification


def write_rows(path, records):
    with path.open("w", encoding="utf-8", newline="") as f:
        csv.writer(f, lineterminator="\n").writerows(records)


def digest(value):
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    return sha256(encoded).hexdigest()


def cost_grid():
    yield ["n", "action_costs", "path_costs", "eligible", "deadline"]
    for n in (2, 3):
        costs = list(product((1, 3), repeat=n))
        for d, b, mask, h in product(costs, costs, product((0, 1), repeat=n), range(2, 9)):
            yield [n, *(" ".join(map(str, x)) for x in (d, b, mask)), h]


def coverage(rows):
    counts = Counter()
    for row in rows:
        if row["n"] == 3:
            category = {
                "none": "no",
                "mixed": "mixed",
                "all": "common" if row["common"] else "split",
            }
            counts[int(row["deadline"]), category[row["classification"]]] += 1
    columns = ("mixed", "split", "common", "no")
    yield ["H", *columns]
    for h in range(2, 9):
        yield [h, *(counts[h, key] for key in columns)]


def enumerate_cases(output):
    costs = output / "cost_grid.csv"
    write_rows(costs, cost_grid())
    errors = []
    records = [assignments.checked(row, errors) for row in assignments.read_grid(costs)]
    for case, expected in assignments.off_grid_cases():
        assignments.checked(case, errors, expected)
    assert not errors, errors[:2]
    shape_file = output / "prefixes.csv"
    patterns = sorted(p[::-1] for p in combinations_with_replacement(range(4), 3))
    write_rows(shape_file, [("row_1", "row_2", "row_3"), *patterns])
    shapes = [
        prefixes.verify_row(k, row) for k, row in enumerate(prefixes.read_inputs(shape_file), 1)
    ]
    assert not any(r["back_check"]["mismatches"] for shape in shapes for r in shape["renamings"])
    write_rows(output / "assignments.csv", verification.assignment_rows(records))
    write_rows(output / "field_sets.csv", verification.field_rows(shapes))
    header = ["shape", "states_mask", "type", "fields_mask", "optimal", "sets"]
    write_rows(output / "access.csv", [header, *restrictions.fields()])
    write_rows(output / "coverage.csv", coverage(records))
    return records, shapes, field_choice.compare_grid(costs.read_bytes())


def field_panel(grid):
    data = grid["counts"]
    assert data["Fixed 1"] == data["Fixed 2"] == data["Fixed 3"]
    for label, policy in [
        ("One fixed field", "Fixed 1"),
        ("Fields 1 and 2", "Fixed pair"),
        ("Distinct duration", "Distinct duration"),
    ]:
        yield [
            label,
            *(data[policy][key] for key in ("complete_records", "unresolved_states", "fields")),
        ]


def reproduce(data: Path, output: Path, reference: Path):
    if not __debug__:
        raise RuntimeError("Enable Python assertions to run the checks")
    output.mkdir(exist_ok=True, parents=True)
    grid, shapes, choices = enumerate_cases(output)
    executions, pairs, triples, late_pairs, late_triples = replay.command_replay(data)
    local = replay.service_replay(data)
    technical, calibration, trials, series = replay.endpoints(data)
    write_rows(output / "probe_timing.csv", series)
    cells = replay.rows(output / "access.csv")
    panels = [
        *tables.example(),
        tables.ambiguity(shapes),
        tables.timing(executions) + late_pairs,
        tables.policies(pairs),
        tables.profiles(triples) + late_triples,
        tables.service(local),
        tables.grid(grid) + list(field_panel(choices)),
        tables.access(cells),
        *tables.controls(technical, calibration, trials),
    ]
    report = {f"T{k}": rows for k, rows in enumerate(panels, 1)}
    for name, value in [("tables", report), ("field_choice", choices)]:
        (output / (name + ".json")).write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")
    expected = json.loads(reference.read_bytes())
    computed = {
        "tables": {key: digest(value) for key, value in report.items()},
        "service_decisions": digest(local["decisions"]),
    }
    for name in (
        "cost_grid",
        "prefixes",
        "coverage",
        "probe_timing",
        "access",
        "assignments",
        "field_sets",
    ):
        computed[name] = sha256((output / (name + ".csv")).read_bytes()).hexdigest()
    if computed != expected:
        bad = [k for k in computed if computed[k] != expected.get(k)]
        bad.extend(k for k, v in computed["tables"].items() if v != expected["tables"].get(k))
        raise ValueError(f"Reference mismatch in {bad}")
    return report
