# Releasing

A release is of the project version, in every port: each port's to its language's registry, by the
steps in that port's `CLAUDE.md`, Releasing. What every release keeps is here.

## The project version

- **There is one project version, `X.Y.Z`.** The same version means the same behaviour in every
  port: passing every case of the conformance suite at that version and, between every two ports
  the differential harness runs, a run with no disagreement but those
  [`differences.md`](differences.md) lists.
- **The conformance suite at project version `X.Y.Z` is the hub at the tag `vX.Y.Z`**: its
  `conformance/cases/`, and its harness and list of differences as they stand there.
- **A release is cut across all ports together.** A port with nothing to change still releases
  that number, and a fix that touches one port alone, its packaging or its speed, still moves the
  project's version.
- **A prerelease is a port's own** and claims no alignment with the others. Its spelling is its
  ecosystem's: `1.0.1-rc.0` on npm, `1.0.1rc1` on PyPI, `-SNAPSHOT` in Maven.
- **A new port joins at the current project version**, once it passes the suite at the hub commit
  the other ports pin.

## The rules every release keeps

- **A published version is permanent**, on Maven Central, npm and PyPI alike: none takes a version
  twice. A release's tag and its publishing wait for the owner's word for that version, and the
  word for one version is not the word for the next. The pull request that sets the version is
  merged by the manager, as any other is.
- **Only the owner publishes.** What an agent does ends at a version the registry holds and shows
  to nobody: a deployment Maven Central has validated, a version staged on npm, a release run
  waiting at its `pypi` environment. The owner publishes it, in the Central Portal, with
  `npm stage approve` or on npmjs.com, and by approving the deployment, and nothing else does.
- **No credential is stored in a repository**, and none is printed. The TypeScript and the Python
  publish through a trusted publisher and store no token anywhere; the Java's Central Portal token
  and signing key are the owner's, in the environment of the machine that uploads.
- **A release is of a tagged commit on `main`**, `v<version>`, whose CI passed. The tag is pushed
  on the owner's word, and the TypeScript's and the Python's release workflows refuse a tag that
  does not name the version their build file states, or whose commit is not on `main`.
- **Every port pins the same hub commit** in its `SUITE_PIN`, and the hub's tag `vX.Y.Z` holds the
  same `conformance/cases/` tree as that commit, so that each port's claim of conformance is to the
  suite of the version.

## Before the release

1. Every issue in the version's milestone has its fix merged in each port it names.
2. Every port's `SUITE_PIN` names the same hub commit, and its CI passed on `main` with its reader
   run at that pin.
3. `conformance/tools/run_ports.py` passes every case on every port at the commits to be released,
   and the differential harness's full run (`conformance/differential/run.py --full`) finds no
   disagreement between them but those `differences.md` lists.
4. Every difference is an entry of [`differences.md`](differences.md), and every public name the
   version publishes is in [`surface.md`](surface.md).
5. In each port, a pull request sets the version to the release in its build file, and its merge
   commit is the commit to be tagged.

## The release

Each port by its own Releasing section, its tag and its publishing on the owner's word for that
version:

| Port | Registry | Its steps |
|---|---|---|
| Java | Maven Central | `ltr8-iregex-java/CLAUDE.md`, Releasing |
| TypeScript | npm | `ltr8-iregex-typescript/CLAUDE.md`, Releasing |
| Python | PyPI | `ltr8-iregex-python/CLAUDE.md`, Releasing |
| Rust | crates.io | not written yet; nothing of it is released |
| Go | none: the tag is the release | not written yet; nothing of it is released |

A Go tag `vX.Y.Z` is itself the release, and the module proxy keeps the first copy it is asked for.
So the Go is tagged only when every port of the project is ready.

## After

1. `README.md`'s tables name the version each port has released, and its account of the suite and
   the harness names the commits they were run on.
2. This repository is tagged `vX.Y.Z`, on the owner's word, at a commit whose `conformance/cases/`
   is the tree every port pins.
3. Each port's `main` moves to its next prerelease version, by a pull request.
4. Each issue of the milestone still open is closed, and the milestone with them: those of code,
   which wait for the release. One of documentation or configuration is closed before it, when
   its change is on `main` (`CLAUDE.md`, Issues). Every branch merged for those issues is deleted,
   on GitHub and in the local clones, as `CLAUDE.md`, A change, from issue to release, says.
