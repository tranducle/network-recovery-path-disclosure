"""Reconstruct the twelve table bodies in manuscript row order, from the offline experiments."""

from collections import Counter, defaultdict
from itertools import permutations


def example():
    duration, delays = (0, 2, 4), (0, 1, 9)

    def times(order):
        return [d + w + 1 for d, w in zip(duration, order)]

    pairs = [times(p) for p in permutations(delays)]
    ranks = [
        [i + 1, d, delays[i], pairs[0][i], delays[2 - i], pairs[-1][i]]
        for i, d in enumerate(duration)
    ]
    thresholds = sorted({min(map(min, pairs)), max(map(min, pairs)), max(x[0] for x in pairs)})
    decisions = []
    for h in [thresholds[0] - 1, *thresholds]:
        outcomes = {min(p) <= h for p in pairs}
        existence = "Unresolved" if len(outcomes) > 1 else ("Yes" if True in outcomes else "No")
        decisions.append([h, existence, "Yes" if all(p[0] <= h for p in pairs) else "No"])
    return ranks, decisions


def ambiguity(shapes):
    patterns = {}
    for shape in shapes:
        labels = shape["labels"]
        yes = sum(r["answer"] for r in labels)
        residual = [
            sum(
                any(
                    r["assignment"][i] == s["assignment"][i] and r["answer"] != s["answer"]
                    for s in labels
                )
                for r in labels
            )
            for i in range(3)
        ]
        key = "Always yes" if yes == len(labels) else "".join(map(str, shape["shape"]))
        data = [yes, *residual, shape["minimum_sets"]]
        item = patterns.setdefault(key, [0, *data])
        assert item[1:] == data
        item[0] += 1
    order = ["Always yes", "000", "100", "200", "110", "210"]
    assert set(order) == patterns.keys()
    return [[k, *patterns[k]] for k in order]


def timing(records):
    result = []
    for mode in ("unequal", "equal"):
        for action in ("P", "Q"):
            for delayed in ("0", "1"):
                group = [
                    r
                    for r in records
                    if (r["mode"], r["operation"], r["delayed_path"]) == (mode, action, delayed)
                ]
                (nominal,) = {int(r["forecast"]) for r in group}
                times = [int(r["elapsed_ns"]) for r in group]
                result.append(
                    [
                        mode,
                        action,
                        delayed,
                        len(times),
                        nominal,
                        *(f"{op(times) / 1e6:.3f}" for op in (min, max)),
                    ]
                )
    return result


def policies(assessments):
    result = []

    for mode in ("unequal", "equal"):
        for policy in ("selective", "enumerate", "always", "open", "none", "fixed", "common"):
            group = [r for r in assessments if (r["mode"], r["policy"]) == (mode, policy)]
            counts = Counter(r["raw"] for r in group)
            keys = (
                "correct_approval",
                "correct_refusal",
                "false_approval",
                "false_refusal",
                "abstain",
            )
            assert counts.keys() <= set(keys)
            result.append(
                [mode, policy, *(counts[k] for k in keys), sum(int(r["calls"]) for r in group)]
            )
    return result


def profiles(records):
    result = []
    for policy in (
        "none",
        "field1",
        "field2",
        "field3",
        "fields12",
        "full",
        "enumerate",
        "selective",
    ):
        group = [r for r in records if r["policy"] == policy and int(r["deadline"]) == 380]
        counts = Counter(r["raw"] for r in group)
        keys = ["correct_approval", "correct_refusal", "abstain"]
        assert len(group) == 24 and counts.keys() <= set(keys)
        result.append([policy, sum(int(r["calls"]) for r in group), *(counts[k] for k in keys)])
    return result


def service(report):
    result = []
    for policy in (
        "theorem",
        "direct",
        "fixed1",
        "fixed2",
        "fixed3",
        "pair12",
        "sequential12",
        "full",
    ):
        score = report["by_policy"][policy]["overall"]
        timing = report["timing"][policy]
        assert score["wrong"] == 0 and len(timing["block_medians_ns"]) == 20
        result.append(
            [
                policy,
                *(score[k] for k in ("resolved", "fields", "rounds", "payload")),
                *(f"{timing[k] / 1000:.1f}" for k in ("median_ns", "min_ns", "max_ns")),
                f"{timing['p95_us']:.1f}",
            ]
        )
    return result


def grid(records):
    record = Counter()
    for r in records:
        ok = [bool(s["timely"]) for s in r["assignments"]]
        outcome = (
            "no"
            if not any(ok)
            else "mixed"
            if not all(ok)
            else "common"
            if r["common"]
            else "split"
        )
        record[outcome, r["n"]] += 1
    result = []
    for k in ("no", "mixed", "split", "common"):
        x, y = record[k, 2], record[k, 3]
        result.append([k, x, y, x + y])
    return result + [["all", *map(sum, list(zip(*result))[1:])]]


def access(cells):
    values = {(c["shape"], c["states_mask"], int(c["fields_mask"])): c["optimal"] for c in cells}
    counts, changes = defaultdict(Counter), defaultdict(Counter)
    for c in cells:
        mask, k = int(c["fields_mask"]), c["optimal"]
        n = mask.bit_count()
        counts[n][k] += 1
        if c["type"] == "mixed":
            for bit in (1, 2, 4):
                if mask & bit:
                    after = values[c["shape"], c["states_mask"], mask ^ bit]
                    changes[n]["same" if k == after else k + " to " + after] += 1

    def panel(d, order, keys):
        out = []
        for n in order:
            assert d[n].keys() <= set(keys), d[n]
            out.append([n, sum(d[n].values()), *(d[n][k] for k in keys)])
        return out

    return panel(counts, range(4), ["0", "1", "2", "impossible"]) + panel(
        changes, [3, 2, 1], ["same", "1 to 2", "1 to impossible", "2 to impossible"]
    )


def controls(technical, calibration, trials):
    def score(group):
        return [
            len(group),
            *(sum(int(trials[t["tag"]][k]) for t in group) for k in ("any_reply", "both")),
        ]

    result = [
        [arm, *score([r for r in technical if r["arm"] == arm])]
        for arm in ("enabled", "inactive", "silent", "invalid")
    ]
    endpoints, times = [], []
    for k in ("both", "status_only", "body_only", "any_reply"):
        t = [trials[r["tag"]] for r in calibration]
        ok = sum(int(r[k]) for r in t)
        endpoints.append([k, ok, len(t) - ok, sum(r[k] == "1" and r["both"] == "0" for r in t)])
    for block in ("1", "2", "3"):
        group = [r for r in calibration if r["block"] == block]
        result.append([block, *score(group)])
        earliest = [
            min(float(r["last_200_ms"]) for r in group if r["version"] == version)
            for version in ("T1", "T4")
        ]
        times.append(
            [
                block,
                *(f"{t / 1000:.3f}" for t in earliest),
                [v for t, v in zip(earliest, ("T1", "T4")) if t <= 5000],
            ]
        )
    return result, endpoints, times
