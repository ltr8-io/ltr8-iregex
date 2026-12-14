---
name: conformance
description:
  Hold the ports of ltr8-iregex to the conformance suite and compare them with the differential
  harness, and deal with what either finds - run them, read them, reduce a disagreement, settle it
  by RFC 9485 with the reading quoted in the issue, record it, add the case, and get it fixed in the
  port that is wrong or written down as deliberate. Use when asked whether the ports agree or are
  aligned, before a release, after a change to how a port refuses or matches, when a port's pin of
  the suite moves, when a port is added, or when a port's behaviour is in doubt.
---

# Hold the ports to the suite, and compare them

`conformance/cases/README.md` is the contract of the suite and `conformance/differential/README.md`
that of the harness. This is what to do with them.

## 1. Run them

```bash
python3 conformance/tools/check.py         # the suite alone, no port: shape, ids, stable set
python3 conformance/tools/run_ports.py     # every case against every port
python3 conformance/differential/run.py    # the harness's small run, about 7,000 patterns
python3 conformance/differential/run.py --full   # the full corpus and the derived corpora
```

Both runners build each port **as it stands in its directory**, the sibling
`../ltr8-iregex-<language>` or the one `IREGEX_PYTHON_SRC`, `IREGEX_TYPESCRIPT`, `IREGEX_JAVA`,
`IREGEX_RUST` or `IREGEX_GO` names. Say which commit each was at and whether its tree was clean:
`run.py` writes both to `out/versions.json`. To run a port at a commit other than its working
tree's, export that commit (`git -C <port> archive <commit>`) into a directory of its own and name
it; the TypeScript needs its `node_modules`.

`--also-python` and `--also-jdk` run a port again on another runtime, which must answer exactly as
the first. A category's default answer is the host's, but in the Rust the port's own, so name the
runtimes in the report.

Each port's own reader runs the suite at its `SUITE_PIN` in its CI: the Java's
`ConformanceSuiteTest`, the TypeScript's `test/conformance.test.ts`, the Python's
`tests/test_conformance_suite.py` with `tests/suite_reader.py`, the Rust's `tests/conformance`, the
Go's `TestHub`. `run_ports.py` holds the same cases to the ports from here, through the harness's
runners.

Exit `0` from each is agreement; `1` is a failing case or a disagreement, named in the output. A
run that did not finish is never reported as agreement. Report the runtimes, the counts each
printed, the counts the reports give under the allowances, and every failing case or
disagreement.

## 2. A disagreement, or a failing case

1. **Reduce it.** `run_ports.py` names a case by its id; the harness writes each kind of
   disagreement to `out/results/CORPUS.A-B.compare.txt`, its first cases whole, and every case of
   the kind to `.compare.diff.json`. Find the shortest pattern and input that still differ, and ask
   each port directly, outside the runner, to rule the runner out.
2. **Read RFC 9485**: its grammar (section 3), its semantics, and what it leaves to an
   implementation, and where the RFC is silent, what the suite's README states the project has
   settled (the limits, a refusal's position and wording, lone surrogates). Quote it. Fetch the
   text; do not answer from memory, nor from what a port's comments say the RFC says.
3. **Decide which port is wrong**, or that several are, or that the case is. Never by which port
   is older, or published, or in the majority. The suite and the harness find a disagreement; they
   do not say who is wrong.
4. **Record it**: an issue here, with the reduction, every port's answer and the quotation,
   labelled `conformance` and with each port that is wrong, in the milestone of the next version.
5. **Add the case.** A defect of behaviour becomes a case of `conformance/cases/`, written as that
   README's Changing the suite says: at the end of its group in `conformance/tools/write_cases.py`,
   so that no id moves, then `write_cases.py` to write the family and `check.py` to hold it. Where
   the harness's generator (`generate.py`) can make such patterns, it gains them too.
   `run_ports.py` then fails the case on each port that has the defect, and on no other. A case is
   never changed to fit a port.
6. **Get it fixed** in each port that is wrong: the work given to a worker with `/port-work`, the
   fix's test shown to fail without the fix. A case added to the suite reaches a port when its
   `SUITE_PIN` moves to the hub commit that holds it, every port to the same commit, each by a pull
   request.
7. **Run both again** on the branches before their pull requests merge, and on `main` after.

## 3. A difference that is deliberate

Where the difference is a language's idiom, and changing it would make a port answer against its
language, it is deliberate only once written down, in one change:

- an entry of `docs/differences.md`: what differs, why, and whether it changes an answer;
- where it changes an answer the harness compares, an allowance in the comparer
  (`conformance/differential/compare.py`), for the pairs of ports it holds between, allowing that
  difference and nothing wider: its judging in `match_key` or `check_error`, and its name, the
  entry's heading, with those pairs in `compare.ALLOWANCES`, which the report prints. Show that it
  is no wider: a disagreement planted beside it in a result file is still reported, and where the
  report counts the answers judged under it, the count is that of the answers it is meant to
  cover.

An allowance is never added to make a run pass, and no difference in a refusal's position,
description or message, or in a match, of a source that answers well is deliberate: those the
suite states.

## 4. The record

A run worth keeping, before a release or after a port's change, goes into `README.md`'s account of
the suite and the harness, and into the result sections of the two READMEs under `conformance/`:
the commit of each port, the runtimes, the counts. A count is copied from the run, never computed
by hand.

## 5. A new port

`docs/adding-a-port.md`. Its reader passes every case; its runner, written to the harness's runner
contract, passes `run_ports.py` and a full run against the other ports with no disagreement but
those `docs/differences.md` lists; and a disagreement planted in its result file is reported.
