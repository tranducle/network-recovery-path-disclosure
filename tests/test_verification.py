"""Regression checks for the per-assignment and per-request tables."""

import pytest

from recovery import assignments, prefixes, verification


def test_exact_deadline_and_empty_eligibility():
    tie = assignments.enumerate_row(1, (1, 3), (1, 3), (1, 0), 3)
    empty = assignments.enumerate_row(2, (1, 3), (1, 3), (0, 0), 3)
    rows = list(verification.assignment_rows([tie, empty]))
    assert rows[1:] == [
        [1, "1 2", 3, "1", 1],
        [1, "2 1", 5, "", 0],
        [2, "1 2", "inf", "", 0],
        [2, "2 1", "inf", "", 0],
    ]


def test_incorrect_extremum_is_rejected():
    case = assignments.enumerate_row(7, (1, 3), (1, 3), (1, 0), 3)
    case["assignments"][0]["min_time"] = 2
    with pytest.raises(ValueError, match="Record 7"):
        list(verification.assignment_rows([case]))


def test_empty_request_is_the_unique_minimum_for_a_constant_answer():
    case = prefixes.verify_row(1, (0, 0, 0))
    rows = list(verification.field_rows([case]))[1:]
    assert len(rows) == 8 and all(row[2] for row in rows)
    assert [row[1] for row in rows if row[3]] == [""]


def test_spurious_minimum_is_rejected():
    case = prefixes.verify_row(6, (2, 1, 0))
    case["minimum_sets"].append(())
    with pytest.raises(ValueError, match="inconsistent minimum"):
        list(verification.field_rows([case]))


def test_inconsistent_sufficiency_is_rejected():
    case = prefixes.verify_row(6, (2, 1, 0))
    case["subsets"][0]["sufficient"] = True
    with pytest.raises(ValueError, match="inconsistent field sufficiency"):
        list(verification.field_rows([case]))
