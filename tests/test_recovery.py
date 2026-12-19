"""Boundary cases, policy controls, sampling schedules and end-to-end results."""

import itertools as it
import json
import random
from collections import Counter
from fractions import Fraction
from math import inf, nan
from pathlib import Path

import pytest

from recovery import assignments, certify, permissions, replay, select_fields
from recovery.experiments import reproduce

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"


@pytest.mark.parametrize(
    "case,expected", list(assignments.off_grid_cases()), ids=lambda x: str(x[0])[:18]
)
def test_boundaries(case, expected):
    _, d, b, mask, deadline = case
    eligible = {i for i, v in enumerate(mask, 1) if v}
    lower, upper, label, common = expected
    for states in (None, tuple(it.permutations(range(1, len(d) + 1)))):
        out = certify(d, b, eligible, 1, deadline, omega=states)
        assert out["answer"] == {"all": "yes", "mixed": "mixed", "none": "no"}[label]
        assert out["common"] == common
        for key, field, value in [("best", "L", lower), ("worst", "U", upper)]:
            assert out[field] == (inf if value == assignments.INF else value)
            paths = out[key]
            assert (
                min((d[k - 1] + 1 + b[paths[k - 1] - 1] for k in eligible), default=inf)
                == out[field]
            )


@pytest.mark.parametrize("bad", [nan, inf, -inf, -1, Fraction(-1, 4)])
def test_invalid_times(bad):
    with pytest.raises(ValueError):
        certify([0, 0], [0, bad], {1}, 0, 1)


def test_different_commands_can_only_be_distinguished_with_permission():
    labels = {(1, 2): True, (2, 1): False}
    assert select_fields(labels, [])["conflict"] == ((1, 2), (2, 1))
    assert select_fields(labels, [2])["sets"] == [(2,)]
    with pytest.raises(ValueError):
        select_fields({(1, 1): True}, [1])


def test_slow_command_resolves_existence():
    actions = (120, 120, 660)
    costs = (80, 440, 440)
    labels = {
        p: any(t + costs[j - 1] <= 380 for t, j in zip(actions, p))
        for p in it.permutations((1, 2, 3))
    }
    assert select_fields(labels, [1, 2, 3])["sets"] == [(3,)]
    assert select_fields(labels, [1, 2])["sets"] == [(1, 2)]
    assert select_fields(labels, [1])["minimum"] is None


def test_refusals():
    for state in permissions.STATES:
        for policy, mode, stale in [
            ("fixed1", "open", True),
            ("full", "hide3", False),
            ("fixed3", "hide3", False),
            ("full", "open", True),
        ]:
            server = permissions.public(mode)
            server["version"] += int(stale)
            traffic, answer = replay.run_request(policy, permissions.public("open"), server, state)
            assert len(traffic) == 1 and traffic[0][1] == {"refused": True}
            assert answer == "abstain"


def test_original_sample_ids():
    rng = random.Random(20261218)
    pairs = {
        (int(r["deployment"]), int(r["delayed"]), int(r["block"]), int(r["previous"]), op): r[
            "tag_" + op
        ]
        for r in replay.rows(DATA / "command_pairs.csv")
        for op in ("P", "Q")
    }
    tags = []
    for deploy, delay, block in it.product((1, 2), (3, 2), range(1, 7)):
        cells = list(it.product((2, 3), ("P", "Q")))
        rng.shuffle(cells)
        tags.extend(pairs[deploy, delay, block, prev, op] for prev, op in cells)
    assert tags == [f"U{k:03d}" for k in range(1, 97)]
    rng = random.Random(20261219)
    triples = {
        (int(r["deployment"]), int(r["delayed"]), r["history"], op): r[f"tag_{op}"]
        for r in replay.rows(DATA / "command_triples.csv")
        for op in range(1, 4)
    }
    tags = []
    for deploy, delay in it.product((1, 2), (3, 2)):
        cells = list(it.product(map("".join, it.permutations("123")), range(1, 4)))
        rng.shuffle(cells)
        tags.extend(triples[deploy, delay, state, op] for state, op in cells)
    assert tags == [f"V{k:03d}" for k in range(1, 73)]


def test_deadlines():
    _, pairs, triples, _, _ = replay.command_replay(DATA)
    assert (len(pairs), len(triples)) == (1680, 960)
    for policy in ("selective", "always"):
        rows = [r for r in pairs if r["mode"] == "unequal" and r["policy"] == policy]
        assert sum(r["calls"] for r in rows if r["deadline"] == 380) == 40
        assert Counter(r["deadline"] for r in rows if r["raw"] == "false_approval") == {620: 2}
        assert sum(r["calls"] for r in rows) == (40 if policy == "selective" else 200)


def test_complete_replay(tmp_path):
    report = reproduce(DATA, tmp_path, ROOT / "tests/reference.json")
    assert len(report) == 12 and sum(map(len, report.values())) == 84
    assert report["T8"][-1] == ["Distinct duration", 54, 0, 324]
    rows = list(assignments.read_grid(tmp_path / "cost_grid.csv"))
    assert len(rows) == 4032
    for _, actions, paths, bits, h in rows:
        eligible = {i for i, bit in enumerate(bits, 1) if bit}
        args = (actions, paths, eligible, 1, h)
        rank = certify(*args)
        direct = certify(*args, omega=it.permutations(range(1, len(actions) + 1)))
        assert all(rank[k] == direct[k] for k in ("L", "U", "answer", "common"))
    cells = replay.rows(tmp_path / "access.csv")
    assert len(cells) == 10080 and sum(c["optimal"] == "impossible" for c in cells) == 382
    grid = json.loads((tmp_path / "field_choice.json").read_text())
    assert grid["records"] == {"eligible": 448, "mixed": 54}
