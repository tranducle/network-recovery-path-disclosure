# Reproduction guide

## Offline run

From the repository root, run

    python3 reproduce.py

Python 3.10 or later is required. The reference run used CPython 3.14.4 on Linux x86_64. The script reads [six CSV files](DATA.md), checks their SHA-256 digests and writes the outputs below into `build/`. Repeating the command replaces those outputs. Leave Python assertions enabled.

* `tables.json` contains the rows of tables T1 through T12 in column order.
* `cost_grid.csv` and `prefixes.csv` contain the enumerated inputs. `access.csv` records the feasible assignments, readable fields and minimum requests.
* `field_choice.json` compares duration-based and fixed requests on the finite grid.
* `coverage.csv` and `probe_timing.csv` supply the coordinates for Figures 4 and 5.

The reference checks in [tests/reference.json](tests/reference.json) cover all 12 table arrays, all five generated CSV files and the service decisions. CSV comparisons use the exact bytes, including LF line endings. JSON comparisons use SHA-256 over UTF-8 encoded JSON with sorted object keys and compact separators. A mismatch stops the run.

## Reading the tables

**T1 to T3.** The worked example compares two extreme matchings and asks whether service can be restored by each deadline. T3 groups three-command prefix shapes. Its last column lists all smallest sufficient sets of named fields. An empty set means no lookup is needed.

**T4 and T5.** A path flag of 1 indicates the delayed path. The last two rows of T4 give the deployment and elapsed times in ms for P, Q, connection setup, SYN and GET. T5 pools the same histories rescored at 100, 380, 620, 860 and 1,250 ms. The primary deadline is 380 ms. The `open` policy learns the binding up front. The `fixed` policy assumes the previous branch was R2.

**T6 and T7.** T6 reports calls, correct approvals, correct refusals and abstentions at 380 ms. Its last two rows give deployment, history, command, total time, SYN acknowledgement time and reply time for unexpected misses at later deadlines. T7 records resolutions, disclosed fields, rounds, payload bytes and local decision times. The first three timing columns give the median, minimum and maximum of 20 block medians. The fourth uses the nearest rank at 95 percent of the pooled distribution. All four use microseconds.

**T8 and T9.** T8 distinguishes assignments with a common timely action from cases in which a timely action always exists but its identity depends on the assignment. The last three rows compare complete records, unresolved assignments and fields read. Names are assigned before sorting. T9 starts with four rows grouped by readable field count. Its last three rows count the effects of removing one readable field.

**T10 to T12.** T10 counts replies and confirmations. T11 applies four endpoint rules to the same trials. T12 reports the earliest confirmed time in seconds for each history, taking the minimum across two separately executed choices. T1 and T4 inside these rows are history labels.

## Design and limits

The finite grid uses two or three commands. Each hold and each path cost is 1 or 3, with one additional time unit for stabilization. Deadlines range from 2 through 8. The prefix analysis checks all 20 sorted triples, 63 nonempty sets of assignments and 8 readable field masks, giving 10,080 combinations.

The command studies use fixed observations and sampling seeds 20261218 and 20261219 for pairs and triples respectively. The tests regenerate the assignment of trial identifiers to conditions. A replay can rescore the same observations under different policies. It cannot reconstruct the packet contents or provide new network measurements.

The service uses four catalogues. One permits all commands, two exclude a different command each, and one hides field 3. Each policy sees 96 cases from 24 groups across four catalogues. The replay checks one copy of each distinct request sequence and verdict against a digest derived from the recorded exchanges. The original experiment used one warm block and 20 measured blocks. Only aggregate timing data are distributed.

## Optional checks

With pytest 9.1.1 installed, run the test suite from the repository root.

    python3 -m pytest tests/

To collect a new local timing sample on Linux, run

    python3 measure_local.py

The benchmark starts a client and provider connected by a Unix socket pair. It checks 96 refusals, then shuffles each block with seed 260618 plus the block index, starting at zero. The client measures from the catalogue request through the decision with `perf_counter_ns`. The command prints medians and leaves the reference data unchanged. Hardware and process scheduling affect the new timings.

To check the release files on Linux, run

    sha256sum -c RELEASE_SHA256.txt
