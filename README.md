# Path disclosure for network recovery

Which command should a network agent ask about before it proposes a route withdrawal? Sometimes the most informative command is the one that cannot finish in time.

Consider three commands with hold times of 120, 120 and 660 ms. The three path profiles add 80, 440 and 440 ms. Each command uses a different profile. With a deadline of 380 ms, only the first two commands could finish in time, and only on the fast profile.

**Ask which profile the third command has.** If it holds the fast one, recovery will be late. Otherwise, one of the first two commands can meet the deadline. Choosing which command to run may take another query.

## Reproduce the study

Use Python 3.10 or later. The replay needs only the standard library and six derived datasets in this repository.

    git clone https://github.com/tranducle/network-recovery-path-disclosure.git
    cd network-recovery-path-disclosure
    python3 reproduce.py

The script checks the inputs and rebuilds 84 rows across 12 tables. It also verifies two plot series. Open `build/tables.json` for the rows in publication order.

## What to look for

* **Which field resolves ambiguity?** At 380 ms, asking about the oldest command resolved all 24 three-command cases. Asking about either other command alone left 16 unresolved. See `T6`.
* **Do fewer fields save time?** The selective policy received 120 fields across 96 local service cases. A fixed pair returned 192. Both used 96 exchanges. The median of the measured block medians was 25.0 microseconds for selective disclosure and 23.9 for the pair. See `T7`.
* **Can disclosure correct a bad forecast?** With unequal hold times, selective and unconditional lookup each used 40 calls at 380 ms. At 620 ms, both approved the same two proposals that missed the deadline. See `T4` and `T5`.

These results describe the enumerated cases and laboratory measurements. The same recorded executions supply several comparisons across policies and deadlines.

## Explore the code

* The [reproduction guide](REPRODUCIBILITY.md) maps outputs to tables and describes the optional local timing experiment.
* The [data dictionary](DATA.md) explains units, sample identifiers and the limits of the derived data.
* The [decision routines](src/recovery/decisions.py) implement `certify` for recovery bounds and `select_fields` for minimum disclosure.
* The [case checks](src/recovery/verification.py) compare every deadline decision and minimum request with enumeration. See [how to inspect a case](REPRODUCIBILITY.md#inspect-a-case).
* The [tests](tests/test_recovery.py) cover boundary cases, permissions, sample order and numerical agreement.

## Citation

Tran Duc Le, Thi Huong Trinh Tran and Truong Duy Dinh. *Which path bindings must a network agent request to assess timely recovery?* Research software and derived data. Include the Git commit you used when citing a run.

## License

The [MIT License](LICENSE) covers the software. The authors release the derived datasets and Markdown documentation under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
