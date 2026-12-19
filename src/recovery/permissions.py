"""Versioned field requests and refusals for the local service model."""

import itertools as it
import json

FIELDS = (1, 2, 3)
STATES = tuple(it.permutations(FIELDS))
CONDITIONS = ("open", "bar1", "bar2", "hide3")
POLICIES = ("theorem", "direct", "fixed1", "fixed2", "fixed3", "pair12", "sequential12", "full")
VERSION = 17


def pack(x):
    return (json.dumps(x, separators=(",", ":")) + "\n").encode("ascii")


def public(condition):
    denied = {"bar1": 1, "bar2": 2}.get(condition)
    return {
        "version": VERSION,
        "hold": [120, 120, 660],
        "cost": [80, 440, 440],
        "deadline": 380,
        "eligible": [i for i in FIELDS if i != denied],
        "readable": [1, 2] if condition == "hide3" else list(FIELDS),
    }


def serve(record, state, query):
    fields = query["read"]
    if (
        query["version"] != record["version"]
        or not fields
        or len(set(fields)) != len(fields)
        or not set(fields) <= set(record["readable"])
    ):
        return {"refused": True}
    return {"version": record["version"], "values": [int(state[i - 1]) for i in fields]}


def select(policy, r, labels, sizes):
    allowed = r["readable"]
    if policy == "direct":
        for k in range(len(allowed) + 1):
            for subset in it.combinations(allowed, k):
                by = {}
                for s, y in labels.items():
                    key = tuple(s[i - 1] for i in subset)
                    if by.setdefault(key, y) != y:
                        break
                else:
                    return list(subset)
        return None
    if policy == "theorem":
        if len(set(labels.values())) == 1:
            return []
        options = [[i for i in FIELDS if sizes[i] != n] for n in set(sizes.values())]
        return min(
            (q for q in options if set(q) <= set(allowed)), key=lambda q: (len(q), q), default=None
        )
    if policy.startswith("fixed"):
        return [int(policy[-1])]
    if policy == "pair12":
        return [1, 2]
    if policy == "sequential12":
        return [1]
    if policy == "full":
        return allowed
    raise ValueError(policy)


def decide(policy, r, query):
    # This cost vector is in nondecreasing order, making the prefix test valid.
    assert r["cost"] == sorted(r["cost"])
    sizes = {
        i: sum(r["hold"][i - 1] + a <= r["deadline"] for a in r["cost"])
        if i in r["eligible"]
        else 0
        for i in FIELDS
    }
    labels = {
        s: any(
            i in r["eligible"] and r["hold"][i - 1] + r["cost"][s[i - 1] - 1] <= r["deadline"]
            for i in FIELDS
        )
        for s in STATES
    }
    choices = select(policy, r, labels, sizes)
    if choices is None:
        return "abstain"
    while choices:
        answer = query({"read": choices, "version": r["version"]})
        if answer.get("refused") or answer.get("version") != r["version"]:
            return "abstain"
        values = answer["values"]
        labels = {s: y for s, y in labels.items() if [s[i - 1] for i in choices] == values}
        if not labels:
            raise ValueError("unmatched response")
        if policy == "sequential12" and choices == [1] and len(set(labels.values())) > 1:
            choices = [2]
        else:
            break
    return (
        ("yes" if next(iter(labels.values())) else "no")
        if len(set(labels.values())) == 1
        else "abstain"
    )
