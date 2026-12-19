# Data and access

The [data directory](data/) contains six UTF-8 CSV files derived from the authors' experiments. An empty timing field means no qualifying event was available for that measurement. It never represents zero elapsed time.

The [data manifest](DATA_MANIFEST.json) records the source, SHA-256 digest and license of each file. The offline analysis needs no other input data. The public files omit packet contents, original logs, wall-clock timestamps and individual local service transactions.

## Command outcomes

Each elapsed time measures the interval from the recovery signal to service confirmation in nanoseconds. Each group combines separate command executions.

* [Command pairs](data/command_pairs.csv) contains 48 pairs from 96 executions. `deployment` identifies the run, `delayed` the delayed branch, `block` the sampling block and `previous` the branch for P. Q uses the other branch. `mode` specifies equal or unequal hold times. `tag_P` and `tag_Q` retain sample identifiers. The two `elapsed` columns give the observed completion times.
* [Command triples](data/command_triples.csv) contains 24 groups from 72 executions. `history` is a permutation of 123. Digit *i* gives the profile assigned to command *i*. The numbered tag and duration columns pair commands with observations. Each deployment and delayed branch combination has six histories.
* [Late completions](data/late_components.csv) links four sample tags to selected duration components. The two P trials include connection duration in ns and the SYN and GET transit times in microseconds. Two three-command trials include the SYN acknowledgement and response body transit times in microseconds. These intervals can overlap. Packet-level reanalysis would require the original captures.

## Local disclosure service

Each measured block crossed 24 groups with four access conditions for each of eight policies. All summaries exclude the warm block. Replaying a catalogue does not create another independent network observation.

* [Block medians](data/service_medians.csv) contains 20 block medians in ns per policy, each from 96 decisions.
* [Pooled distribution](data/service_distribution.csv) groups 1,920 decisions per policy into `us` bins rounded to 0.1 microseconds. The integer `count` is the number of decisions in a bin. The histogram retains the precision needed for the reported 95th percentile. It cannot recover the order or exact duration of each transaction.

## Probe endpoints

[Probe endpoints](data/probe_endpoints.csv) contains 24 technical controls and 12 calibration trials. A blank `block` identifies a technical control. The remaining design columns give the sample tag, experimental arm, history version, command choice, branch and probe phase in ms. Times ending in `_ns` are the earliest qualifying observations relative to the recovery signal.

* `any_reply_ns` accepts any response.
* `body_only_ns` requires the expected body.
* `status_only_ns` requires HTTP 200.
* `both_ns` requires the expected body and HTTP 200 in the same response.
* `first_unavailable_ns` records the first HTTP 503 response.

The endpoint comparison uses a five-second deadline. The first two calibration blocks used unequal warmup times with probe phases of 250 and 750 ms. The third used equal warmup times at 250 ms.

## Attribution

Tran Duc Le, Thi Huong Trinh Tran and Truong Duy Dinh, [Path disclosure for network recovery](https://github.com/tranducle/network-recovery-path-disclosure). The authors provide the derived data and documentation under [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/).
