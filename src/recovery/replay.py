"""Score nominal policies against grouped service completion times."""

import csv
import itertools as it
import json
from collections import Counter
from math import ceil
from statistics import median

from . import permissions, three_commands, two_commands


def rows(path):
    with path.open(encoding="utf-8", newline="") as source:
        return list(csv.DictReader(source))


def assess(record, commands, planner, history_args):
    times = [int(record[f"elapsed_{op}_ns"]) for op in commands]
    for deadline, policy in it.product(planner.DEADLINES, planner.POLICIES):
        # The planner sees nominal costs. Measured times enter only after its decision.
        decision = planner.predict(*history_args, deadline, policy)
        verdict = decision["verdict"]
        yes = min(times) <= deadline * 1_000_000
        outcome = "abstain"
        if verdict != "abstain":
            outcome = ("correct_" if yes == (verdict == "yes") else "false_") + (
                "approval" if verdict == "yes" else "refusal"
            )
        yield {
            "deadline": deadline,
            "policy": policy,
            "verdict": verdict,
            "raw": outcome,
            "calls": decision["calls"],
            "command": decision["command"],
            "fields": decision.get("fields"),
        }


def command_replay(data):
    pairs = rows(data / "command_pairs.csv")
    triples = rows(data / "command_triples.csv")
    components = {row["tag"]: row for row in rows(data / "late_components.csv")}
    observed, pair_scores, triple_scores, pair_misses, triple_misses = [], [], [], [], []
    for r in pairs:
        history, delayed, mode = int(r["previous"]), int(r["delayed"]), r["mode"]
        public = json.loads(two_commands.public_record(delayed, mode, 380))
        times = [int(r[f"elapsed_{op}_ns"]) for op in ("P", "Q")]
        for op, hop, elapsed in zip(("P", "Q"), (history, 5 - history), times):
            forecast = (
                public["hold_ms"][op]
                + public["probe_offset_ms"]
                + public["traversals"] * public["forward_ms"][str(hop)]
            )
            observed.append(
                {
                    "operation": op,
                    "mode": mode,
                    "delayed_path": str(int(hop == delayed)),
                    "elapsed_ns": elapsed,
                    "forecast": forecast,
                }
            )
        for score in assess(r, ("P", "Q"), two_commands, (history, delayed, mode)):
            pair_scores.append({**r, **score})
            if (
                score["policy"] == "selective"
                and score["deadline"] == 620
                and score["raw"] == "false_approval"
            ):
                lag = components[r["tag_P"]]
                numbers = [
                    *(t / 1e6 for t in times),
                    int(lag["connect_ns"]) / 1e6,
                    int(lag["syn_us"]) / 1000,
                    int(lag["get_us"]) / 1000,
                ]
                pair_misses.append([r["deployment"], *(f"{v:.3f}" for v in numbers)])
    for r in triples:
        args = r["history"], int(r["delayed"])
        triple_scores.extend({**r, **s} for s in assess(r, (1, 2, 3), three_commands, args))
        model = permissions.public("open")
        for op, profile in enumerate(r["history"], 1):
            measured = int(r[f"elapsed_{op}_ns"])
            nominal = model["hold"][op - 1] + model["cost"][int(profile) - 1]
            if measured - nominal * 1_000_000 > 25_000_000:
                lag = components[r[f"tag_{op}"]]
                values = [measured / 1e6, int(lag["synack_us"]) / 1000, int(lag["body_us"]) / 1000]
                triple_misses.append(
                    [r["deployment"], r["history"], str(op), *(f"{v:.3f}" for v in values)]
                )
    return observed, pair_scores, triple_scores, pair_misses, triple_misses


def service_timing(data):
    """Pool the histogram at its recorded precision and summarize block medians."""
    blocks = rows(data / "service_medians.csv")
    distribution = rows(data / "service_distribution.csv")
    result = {}
    for policy in permissions.POLICIES:
        values = {int(r["block"]): float(r["median_ns"]) for r in blocks if r["policy"] == policy}
        assert sorted(values) == list(range(1, 21))
        medians = [values[k] for k in sorted(values)]
        histogram = sorted(
            (float(r["us"]), int(r["count"])) for r in distribution if r["policy"] == policy
        )
        total = sum(n for _, n in histogram)
        assert total == 1920 and all(n > 0 for _, n in histogram)
        seen = 0
        for value, n in histogram:
            seen += n
            if seen >= ceil(0.95 * total):
                break
        result[policy] = {
            "block_medians_ns": medians,
            "median_ns": median(medians),
            "min_ns": min(medians),
            "max_ns": max(medians),
            "p95_us": value,
        }
    return result


def run_request(policy, catalogue, provider, state):
    exchanges = []

    def query(request):
        reply = permissions.serve(provider, state, request)
        exchanges.append((request, reply))
        return reply

    return exchanges, permissions.decide(policy, catalogue, query)


def service_replay(data):
    """Replay the distinct service cases. The timings come from separate aggregate inputs."""
    groups = rows(data / "command_triples.csv")
    assert len(groups) == 24
    decisions = []
    scores = {p: {"overall": Counter()} for p in permissions.POLICIES}
    rights_rule = {"open": [3], "bar1": [2], "bar2": [1], "hide3": [1, 2]}
    for index, row in enumerate(groups):
        state = row["history"]
        for condition, policy in it.product(permissions.CONDITIONS, permissions.POLICIES):
            catalogue = permissions.public(condition)
            traffic, answer = run_request(policy, catalogue, catalogue, state)
            decisions.append([index, condition, policy, traffic, answer])
            if policy in ("theorem", "direct"):
                assert [q["read"] for q, a in traffic] == [rights_rule[condition]]
            actual = any(
                int(row[f"elapsed_{op}_ns"]) <= catalogue["deadline"] * 1_000_000
                for op in catalogue["eligible"]
            )
            scores[policy]["overall"].update(
                resolved=int(answer != "abstain"),
                wrong=int(answer != "abstain" and (answer == "yes") != actual),
                fields=sum(len(a.get("values", [])) for _, a in traffic),
                rounds=len(traffic),
                payload=sum(len(permissions.pack(x)) for pair in traffic for x in pair),
            )
    return {"by_policy": scores, "timing": service_timing(data), "decisions": sorted(decisions)}


def endpoint_flags(r, ms):
    return {
        key: str(int(bool(r[key + "_ns"]) and int(r[key + "_ns"]) <= ms * 1_000_000))
        for key in ("any_reply", "body_only", "status_only", "both")
    }


def endpoints(data):
    records = rows(data / "probe_endpoints.csv")
    technical = [x for x in records if not x["block"]]
    calibration = [x for x in records if x["block"]]
    trials = {}
    for r in records:
        trials[r["tag"]] = endpoint_flags(r, 5000)
        assert endpoint_flags(r, 4900) == endpoint_flags(r, 5000) == endpoint_flags(r, 5100)
    series = [["trial", "block", "history", "choice", "via", "phase", "reply", "confirm", "ontime"]]
    for r in sorted(
        calibration, key=lambda x: (int(x["block"]), x["version"], x["choice"] != "previous")
    ):
        r["last_200_ms"] = int(r["both_ns"]) / 1e6
        series.append(
            [
                r["tag"],
                r["block"],
                r["version"],
                r["choice"],
                r["via"],
                r["phase_ms"],
                f"{int(r['first_unavailable_ns']) / 1e9:.9f}",
                f"{int(r['both_ns']) / 1e9:.9f}",
                trials[r["tag"]]["both"],
            ]
        )
    return technical, calibration, trials, series
