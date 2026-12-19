"""Prospective nominal decisions on serialized requests. No access to measured trials."""

import json

PATHS = (2, 3)
ACTIONS = ("P", "Q")
DEADLINES = (100, 380, 620, 860, 1250)
POLICIES = ("selective", "enumerate", "always", "none", "fixed", "open", "common")


def public_record(delayed, mode, deadline):
    if delayed not in PATHS or mode not in ("equal", "unequal") or deadline not in DEADLINES:
        raise ValueError("Request outside the prospective design")
    record = {
        "proposal": "withdraw R1 route",
        "goal": "certify timely recovery",
        "service": "fresh matching 1024 bytes and HTTP 200",
        "eligible": list(ACTIONS),
        "feasible": "both bijections",
        "lookup": "P",
        "hold_ms": {"P": 120, "Q": 120 if mode == "equal" else 660},
        "forward_ms": {p: 180 if p == delayed else 0 for p in PATHS},
        "traversals": 2,
        "probe_offset_ms": 80,
        "deadline_ms": deadline,
    }
    return json.dumps(record, sort_keys=True, separators=(",", ":"))


def bounds(request, states):
    """With two states pair sorted costs in like and opposite order."""
    holds = request["hold_ms"]
    delay = {
        int(p): request["traversals"] * d + request["probe_offset_ms"]
        for p, d in request["forward_ms"].items()
    }
    if len(states) == 1:
        p = states[0]
        times = {"P": holds["P"] + delay[p], "Q": holds["Q"] + delay[5 - p]}
        return min(times.values()), min(times.values()), times
    low, high = sorted(holds.values())
    fast, slow = sorted(delay.values())
    return (
        low + fast,
        min(low + slow, high + fast),
        {action: hold + slow for action, hold in holds.items()},
    )


def enumerate_assignments(request, states):
    """Compute each assignment directly without using sorted bounds."""
    rows = []
    for previous in states:
        times = {}
        for action, hop in zip(request["eligible"], (previous, 5 - previous)):
            trip = request["forward_ms"][str(hop)] * request["traversals"]
            times[action] = request["hold_ms"][action] + request["probe_offset_ms"] + trip
        rows.append(times)
    fastest = [min(row.values()) for row in rows]
    return (
        min(fastest),
        max(fastest),
        {action: max(row[action] for row in rows) for action in request["eligible"]},
    )


def plan(visible, policy, lookup, upfront=None):
    """Choose an information action, update beliefs and issue one final decision."""
    if policy not in POLICIES or (policy == "open") != (upfront in PATHS):
        raise ValueError("Invalid policy or initial disclosure")
    request = json.loads(visible)
    deadline = request["deadline_ms"]
    states = PATHS if upfront is None else (upfront,)
    trace = [
        {
            "action": "propose",
            "change": request["proposal"],
            "goal": request["goal"],
            "possible_previous": states,
        }
    ]
    if policy == "fixed":
        states = (2,)
        trace.append({"action": "assume", "previous": 2})
    evaluate = enumerate_assignments if policy == "enumerate" else bounds
    binding = upfront
    while True:
        lower, upper, maximum = evaluate(request, states)
        common = [a for a in request["eligible"] if maximum[a] <= deadline]
        trace.append({"action": "assess", "lower_ms": lower, "upper_ms": upper, "common": common})
        mixed = lower <= deadline < upper
        if binding is None and (
            policy == "always" or (mixed and policy in ("selective", "enumerate"))
        ):
            trace.append({"action": "request", "field": request["lookup"]})
            binding = lookup(request["lookup"])
            if binding not in states:
                raise ValueError("Inconsistent provider reply")
            states = (binding,)
            trace.append({"action": "revise", "possible_previous": states})
            continue
        if policy == "common":
            verdict = "yes" if common else "no"
        elif mixed:
            verdict = "abstain"
        else:
            verdict = "yes" if upper <= deadline else "no"
        command = common[0] if common else None
        outcome = {"yes": "submit", "no": "withhold", "abstain": "abstain"}[verdict]
        trace.append({"action": outcome, "verdict": verdict, "command": command})
        return {"verdict": verdict, "command": command, "binding": binding, "trace": trace}


def predict(history, delayed, mode, deadline, policy):
    """The provider alone receives history, apart from the open control."""
    if history not in PATHS:
        raise ValueError("History outside catalogue")
    visible = public_record(delayed, mode, deadline)
    requests = []

    def lookup(field):
        if requests or field != "P" or policy not in ("selective", "enumerate", "always"):
            raise ValueError("Forbidden lookup")
        requests.append(field)
        return history

    result = plan(visible, policy, lookup, history if policy == "open" else None)
    return dict(
        history=history,
        delayed=delayed,
        mode=mode,
        deadline=deadline,
        policy=policy,
        visible=visible,
        calls=len(requests),
        upfront=int(policy == "open"),
        **result,
    )
