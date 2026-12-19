"""Measure catalogue lookup and a policy decision over a local Unix socket pair."""

import itertools as it
import json
import multiprocessing as mp
import random
import socket
from statistics import median
from time import perf_counter_ns as clock

from .permissions import CONDITIONS, POLICIES, decide, pack, public, serve
from .replay import rows


def recv(f):
    b = f.readline(2048)
    if not b or not b.endswith(b"\n"):
        raise RuntimeError("incomplete message")
    return json.loads(b)


def client(s):
    s.settimeout(8)
    # Spawned before records are loaded. No case identifiers or measured times.
    with s, s.makefile("rb") as f:

        def query(q):
            s.sendall(pack(q))
            return recv(f)

        while True:
            policy = recv(f)
            if policy == "finish":
                return
            start = clock()
            r = query({"open": True})
            verdict = decide(policy, r, query)
            end = clock()
            s.sendall(pack({"decision": verdict, "ns": end - start}))


def controls(s, f, groups):
    checks = []
    for j, g in enumerate(groups):
        for name, policy, cnd, stale in [
            ("stale", "fixed1", "open", True),
            ("mixed", "full", "hide3", False),
            ("forbidden", "fixed3", "hide3", False),
            ("stale-full", "full", "open", True),
        ]:
            server = public(cnd)
            public_view = public("open" if name == "mixed" else cnd)
            if stale:
                server["version"] += 1
            s.sendall(pack(policy))
            assert recv(f) == {"open": True}
            s.sendall(pack(public_view))
            request = recv(f)
            response = serve(server, g["state"], request)
            s.sendall(pack(response))
            answer = recv(f)
            checks.append(name)
            if response != {"refused": True} or answer["decision"] != "abstain":
                raise RuntimeError("negative control failure")
    return checks


def measure(data):
    """Keep new measurements in memory. Report only summary statistics."""
    if not __debug__:
        raise RuntimeError("Enable Python assertions to run the protocol")
    timings = {p: [] for p in POLICIES}
    left, right = socket.socketpair(socket.AF_UNIX, socket.SOCK_STREAM)
    left.settimeout(8)
    proc = mp.get_context("spawn").Process(target=client, args=(right,))
    proc.start()
    right.close()
    try:
        groups = [{"state": r["history"]} for r in rows(data / "command_triples.csv")]
        assert len(groups) == 24
        with left, left.makefile("rb") as channel:
            assert len(controls(left, channel, groups)) == 96
            for b in range(21):
                order = list(it.product(range(24), CONDITIONS, POLICIES))
                random.Random(260618 + b).shuffle(order)
                block = {p: [] for p in POLICIES}
                for j, condition, policy in order:
                    catalogue = public(condition)
                    left.sendall(pack(policy))
                    assert recv(channel) == {"open": True}
                    left.sendall(pack(catalogue))
                    for _ in range(3):
                        reply = recv(channel)
                        if "decision" in reply:
                            block[policy].append(reply["ns"])
                            break
                        left.sendall(pack(serve(catalogue, groups[j]["state"], reply)))
                    else:
                        raise RuntimeError("The client exceeded two requests")
                if b:
                    for policy, values in block.items():
                        assert len(values) == 96
                        timings[policy].append(median(values))
            left.sendall(pack("finish"))
        proc.join(timeout=5)
        assert proc.exitcode == 0
    finally:
        if proc.is_alive():
            proc.terminate()
            proc.join()
    return {p: median(samples) / 1000 for p, samples in timings.items()}
