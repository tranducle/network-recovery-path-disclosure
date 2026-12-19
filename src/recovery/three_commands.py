"""Choose profile fields from public costs before looking at an assignment."""

import json
from collections import Counter
from itertools import combinations, permutations

FIELDS = (1, 2, 3)
STATES = tuple("".join(p) for p in permutations("123"))
DEADLINES = (100, 380, 620, 860, 1250)
FIXED = {
    "none": (),
    "field1": (1,),
    "field2": (2,),
    "field3": (3,),
    "fields12": (1, 2),
    "full": FIELDS,
}
POLICIES = ("selective", "enumerate", *FIXED)


def require(ok, why):
    if not ok:
        raise ValueError(why)


def public(delayed, deadline):
    require(delayed in (2, 3) and deadline in DEADLINES, "Invalid request")
    f, s = 5 - delayed, delayed
    record = {
        "goal": "certify recovery before proposing R1 withdrawal",
        "profiles": [[f, f], [s, f], [f, s]],
        "order": "forward, return",
        "branch_delay_ms": {f: 0, s: 180},
        "traversals_per_direction": 2,
        "operations": ["newest", "next", "oldest"],
        "eligible": FIELDS,
        "readable": FIELDS,
        "feasible": "all permutations",
        "hold_ms": [120, 120, 660],
        "service": "fresh matching 1024 byte HTTP 200",
        "probe_offset_ms": 80,
        "deadline_ms": deadline,
    }
    return json.dumps(record, sort_keys=True, separators=(",", ":"))


def selective(request, costs):
    """Sorted bounds, then leave a largest group of equal prefixes unread."""
    holds = request["hold_ms"]
    h = request["deadline_ms"]
    sorted_costs = sorted(costs)
    low = min(holds) + min(costs)
    high = min(a + b for a, b in zip(sorted(holds), reversed(sorted_costs)))
    sizes = [sum(hold + cost <= h for cost in costs) for hold in holds]
    leave = Counter(sizes).most_common(1)[0][0]
    chosen = [i for i in FIELDS if sizes[i - 1] != leave] if low <= h < high else []
    return chosen, {"lower": low, "upper": high, "prefixes": sizes}


def direct(timely):
    """Find the first smallest projection with constant labels in every group."""
    for size in range(len(FIELDS) + 1):
        for fields in combinations(FIELDS, size):
            groups = {}
            for state, commands in timely.items():
                key = tuple(state[i - 1] for i in fields)
                groups.setdefault(key, set()).add(bool(commands))
            if all(len(values) == 1 for values in groups.values()):
                return list(fields)
    raise ValueError("Full record unresolved")


def plan(visible, policy, lookup):
    r = json.loads(visible)
    trace = [{"action": "propose", "goal": r["goal"], "possible": STATES}]
    costs = [
        r["probe_offset_ms"]
        + r["traversals_per_direction"] * sum(r["branch_delay_ms"][str(x)] for x in profile)
        for profile in r["profiles"]
    ]
    timely = {
        s: {
            i
            for i in r["eligible"]
            if r["hold_ms"][i - 1] + costs[int(s[i - 1]) - 1] <= r["deadline_ms"]
        }
        for s in STATES
    }
    evidence = {}
    if policy == "selective":
        fields, evidence = selective(r, costs)
    elif policy == "enumerate":
        fields = direct(timely)
    else:
        fields = list(FIXED[policy])
    trace.append(dict(action="select", fields=fields, **evidence))
    states = list(STATES)
    replies = []
    for i in fields:
        trace.append({"action": "request", "field": i})
        profile = lookup(i)
        replies.append(profile)
        states = [s for s in states if int(s[i - 1]) == profile]
        require(states, "Inconsistent snapshot")
        trace.append({"action": "revise", "field": i, "profile": profile, "possible": states})
    labels = {bool(timely[s]) for s in states}
    verdict = "abstain" if len(labels) > 1 else "yes" if True in labels else "no"
    command = min(set.intersection(*(timely[s] for s in states)), default=None)
    trace.append(
        {
            "action": {"yes": "submit", "no": "withhold", "abstain": "abstain"}[verdict],
            "verdict": verdict,
            "command": command,
        }
    )
    return {
        "fields": fields,
        "replies": replies,
        "trace": trace,
        "verdict": verdict,
        "command": command,
    }


def predict(history, delayed, deadline, policy):
    require(history in STATES and policy in POLICIES, "Unknown history or policy")
    visible = public(delayed, deadline)
    reads = []

    def provider(field):
        require(field in FIELDS and field not in reads, "Invalid read")
        reads.append(field)
        return int(history[field - 1])

    answer = plan(visible, policy, provider)
    require(reads == answer["fields"], "Unrecorded query")
    return dict(
        history=history,
        delayed=delayed,
        deadline=deadline,
        policy=policy,
        visible=visible,
        calls=len(reads),
        **answer,
    )
