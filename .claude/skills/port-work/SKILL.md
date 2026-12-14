---
name: port-work
description:
  Give work on one port of ltr8-iregex to a worker agent, and take it back to a merged pull
  request - the brief that sends the worker to the port's own CLAUDE.md first, the scope, the
  branch it commits to, what it reports, the manager's reading and run of the diff, the pull
  request, the independent assessment of code and the merge. Use whenever a change is needed in a
  port's repository (a fix, a feature, a pin of the suite, a release's version, prose), and when the
  same change is needed in several ports at once.
---

# Give a port's work to a worker, and take it back

The manager writes no port's code. A worker does, in the port's directory, under the port's rules,
on a branch. The manager reads and runs what comes back, opens the pull request, has code assessed
by an agent that did not write it, and merges.

A worker started from here knows only what its brief says. It has not read the port's `CLAUDE.md`,
and this repository's is not the port's: the port's build, its conventions, its invariants and its
checks before a pull request (its section Shipping a change) are in the port, and the brief sends
the worker there before anything else.

## 1. Before the brief

- **The why is written down**: an issue here, labelled with the ports it affects and in the
  milestone of the version that ships it. A port's repository takes no issues. A change of prose
  alone in a port needs none, and moves no version.
- **One worker a port at a time.** Two in one working tree overwrite each other. Several ports at
  once is one worker each, started together.
- **The port's tree is clean and on `main`, up to date**, or the brief says what is there and why.
- **The library and its tests from one contract, by separate workers**, where a behaviour is new in
  a port there is: the tests are then an independent reading of the contract. A new port has one
  writer and one reviewer (`docs/adding-a-port.md`).

## 2. The brief

Write it for a capable engineer who has never seen this project, and pass it to a subagent running
the Opus model. The brief is all it knows. In this order:

1. **Where.** The port's directory, absolute. "Work only in this directory."
2. **Read first.** "Before anything else, read `CLAUDE.md` in this directory, in full. It is the
   rule for this repository and overrides your defaults; you are held to it." For a design
   question, the README too.
3. **The goal and why.** The issue, as `ltr8-io/ltr8-iregex#N`, the reduction, what each port
   answers, and the words of RFC 9485 that settle it, as the issue quotes them. What done looks
   like, as a behaviour and a test: a conformance case, where one shows it.
4. **What is known and ruled out.** What was tried, what the other ports do and where, what must
   not change. Point at files; do not paste them.
5. **The scope.** What is in, and what is not: other findings are reported, not fixed.
6. **The checks.** Every check of the port's Shipping a change, with the fix's test shown to fail
   without the fix.
7. **The branch.** "Work on a new branch from an up-to-date `main`. Commit to it as you go, each
   message ending `Refs ltr8-io/ltr8-iregex#N`, never with a closing keyword. Do not push, open a
   pull request, merge, tag, publish or release, and never change another repository or a
   repository's settings."
8. **The report.** The commits; what changed, file by file; each check and its result, with the
   count of tests and the runtime they ran on; what was not done or not verified; anything found
   outside the scope.

## 3. When the worker reports

Its report is a claim. Before anything goes further:

- **Read the diff line by line**: `git -C <port> diff main...<branch>`. A comment that says what, a
  statement the change makes untrue left standing, a test that passes either way: each goes back
  to the worker.
- **Run it**: the port's own checks that the change touches, on the oldest runtime and the newest,
  and from here `conformance/tools/run_ports.py` and the harness's run against the branch
  (`/conformance`). A fix shows as a disagreement or a failing case gone, and nothing else moved.
- **Keep the hub true** in a pull request of its own: `docs/surface.md` for a name,
  `docs/differences.md` and its allowance for a difference, `README.md`'s tables and accounts, a
  case under `conformance/cases/`.

## 4. The pull request

1. **Push the branch and open the pull request** in the port (`gh pr create --base main`). Its
   description names the issue as `Refs ltr8-io/ltr8-iregex#N` and says what was verified, and the
   issue here links the pull request.
2. **CI is matched to the head commit** before it is believed: `gh pr checks` can show an earlier
   commit's run.

   ```bash
   SHA=$(git -C <port> rev-parse <branch>)
   gh run list -R ltr8-io/ltr8-iregex-<language> --branch <branch> \
     --json headSha,databaseId,status,conclusion --jq ".[] | select(.headSha == \"$SHA\")"
   gh run watch <id> -R ltr8-io/ltr8-iregex-<language> --exit-status   # never piped
   ```

3. **A pull request of code is assessed** by an agent that did not write it (section 5). One of
   documentation alone, with no code, test, build or workflow in it, needs no assessment.
4. **A finding goes back to the writer**, the worker who wrote the change or a new one briefed as
   above, which commits the fix to the same branch; the manager reads and runs it again, and the
   pull request is assessed again, by a new assessor.
5. **The manager merges** when the assessment is clean and CI passed for the head commit: a merge
   commit, `gh pr merge <n> --merge -R ltr8-io/ltr8-iregex-<language>`. `main` takes nothing else.
6. **The merged branch is deleted**, on GitHub and in the local clone, each only once a list of
   what `origin/main` has merged names it, by the commands of the hub's `CLAUDE.md`, A change, from
   issue to release. `git branch -d` alone is no guard: it deletes a branch merged to its own
   upstream and not to `main`.
7. **The comparison runs again** on the merged `main` branches.
8. **The issue is closed by the hub's rule** (`CLAUDE.md`, Issues): one of documentation or
   configuration as soon as its change is on `main` in every repository it names; one of code when
   its fix is released in every port it names. Every branch merged for it is gone by then.

## 5. The assessor's brief

The assessor is given the project and the pull request, and nothing else: not the worker's
session or report, not this brief's goal as the manager wrote it, not the manager's conclusions.
Its reading is its own, and is useful because it is.

What it is given:

- the repository, by its directory and its GitHub name, and the pull request's number;
- "Read `CLAUDE.md` in this directory in full, and the hub's (`../ltr8-iregex/CLAUDE.md`), which
  describes the flow across repositories, before the change. The pull request names the issue it
  serves at `ltr8-io/ltr8-iregex`: read it.";
- "Assess the pull request as the project's rules and RFC 9485 judge it: whether it does what its
  issue asks and nothing else, whether it is correct, whether its tests would fail without it,
  whether it keeps every invariant and convention of `CLAUDE.md`, and whether what it leaves in
  the README, the comments and the hub's documents is true. Run what you need to. Change nothing:
  do not commit, push, comment on the pull request, approve or merge."

What it returns:

- **clean**, or a list of findings, each with the file and the line, what is wrong, why by the
  rule or the RFC it breaks, and how it was shown: the command run and what it gave;
- what it ran, and on which runtimes;
- what it could not assess.

The manager checks each finding, by running what it names, before it goes to the writer. A finding
the manager judges wrong is not overruled: a new assessor, briefed afresh as above, assesses the
pull request again, and a finding it makes too goes to the writer.

## 6. Then

Report to the owner what each port's change is, what was verified and on which runtimes, what the
assessment found and how it was settled, what was not verified, and what waits on the owner's
word: a release, its tag and its publishing, and a change of a repository's settings.
