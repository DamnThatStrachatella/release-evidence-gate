# Engineering Release Gate

[Business logic and executable coverage](docs/CASE-MAP.md) — what this reference implements, where it is tested, and what remains outside its scope.

**Make a release decision from evidence — not from an agent saying it is done.**

A small executable slice of an AI-development environment: a strict five-stage
check gate, fresh evidence for every run, and a blocked result when a check
fails or cannot run. The flagship scenario rehearses one source change end to
end: a requirement, a change in a separate copy, real checks, a bound review
and an explicit release decision. The example is deliberately small so a
reviewer can read the entire policy, introduce a defect, and inspect exactly
why the gate rejects it.

No model account or API key is needed. This is a local check runner, **not an
OS sandbox, an autonomous reviewer, or a deployment platform**. Nothing here
releases autonomously: acceptance is an explicit, evidence-bound step.

## One end-to-end scenario: a patch earns its release evidence

~~~sh
python -B -X utf8 scripts/change_workflow.py --scenario passing --output .runs/change-1 --allow-local-execution
~~~

After installing the pinned tools below, this command runs the whole story in
a fresh output directory:

~~~mermaid
flowchart LR
    A[Requirement:<br>deny suspended approver] --> B[Copy 7 fixture inputs<br>into workspace/]
    B --> C[Baseline gate +<br>before-probe: gap proven]
    C --> D[Fixed reviewed patch<br>candidate.patch]
    D --> E[Candidate gate +<br>owner acceptance tests]
    E --> F[Review bound to<br>evidence fingerprint]
    F --> G[Explicit acceptance<br>approver != implementer]
    G --> H[accepted.patch exported<br>never applied, never deployed]
~~~

1. **Requirement.** A written spec (`deny-suspended-approver-v1`): a suspended
   manager must never approve. The implementation is a fixed, reviewed offline
   recipe — not a live code-writing agent.
2. **Separate copy.** Seven declared fixture inputs are copied into
   `workspace/`; the original source is never modified.
3. **Gap proven first.** The real five-stage gate runs on the baseline, and an
   owner-acceptance probe must fail on exactly the two new-requirement tests
   before any fix — the gap is proven by assertion, not by a crash.
4. **Actual change.** A one-file patch adds the suspension guard;
   `candidate.patch` is a real unified diff. The full gate plus the embedded
   owner-acceptance suite rerun on the candidate.
5. **Checks.** Quality, tests, security, adversarial (four isolated policy
   mutations) and load (1,000 sequential decisions) execute as real local
   subprocesses with per-stage logs and a fresh `report.json`.
6. **Human-review step (protocol).** A review is recorded against the exact
   evidence fingerprint; the reviewer label must differ from the implementer;
   unresolved findings block acceptance. In this demo the actors are offline
   fixture labels, not authenticated people or live model calls.
7. **Release decision.** Acceptance requires eligibility, an approve decision
   and no findings, with approver ≠ implementer. On accept, the reviewed patch
   is exported as `accepted.patch` — `deployed: false`, `source_modified:
   false`. Tampering, replay and interrupted exports are detected; a
   conflicting artifact is never overwritten.

Negative branches are part of the demo:

~~~sh
python -B -X utf8 scripts/change_workflow.py --scenario regression --output .runs/change-regression --allow-local-execution
python -B -X utf8 scripts/change_workflow.py --scenario review-blocked --output .runs/change-review --allow-local-execution
~~~

`regression` removes the tenant check in the temporary copy: checks fail and
the change cannot be accepted. `review-blocked` passes the checks but stops at
an unresolved review. Both exit 1 by design.

[Workflow, artifacts and trust boundaries](docs/change-workflow.md).

## What runs, what is a fixture, what is not here

| Real, executed locally | Offline fixtures | Not in this demo |
| --- | --- | --- |
| Five-stage gate as real subprocesses (argv arrays, no shell), timeouts, process-tree cleanup, per-stage logs, fresh report.json | Synthetic policy project (`sample/policy.py`); fixed patch recipes; actor labels `fixture-worker` / `fixture-reviewer` / `fixture-manager` | Live code-writing or review agents; authenticated human identities |
| Before/after owner-acceptance probes; seven eligibility checks; evidence fingerprint binding | Embedded five-test owner suite; the suspension requirement text | OS sandbox / immutable build environment; credential isolation |
| Four deterministic policy mutations; 1,000 sequential decisions | The bounded amount/tenant/role policy itself | Autonomous red-team; throughput/concurrency benchmarking |
| accepted.patch export with replay/tamper detection | — | Deployment, rollback, signed artifacts, branch protection |

## The gate alone: three scenarios

~~~sh
python scripts/demo.py --scenario passing --output .runs/passing-1
python scripts/demo.py --scenario regression --output .runs/regression-1
python scripts/demo.py --scenario tool-failure --output .runs/tool-failure-1
~~~

| Scenario | What actually happens | Verdict |
| --- | --- | --- |
| passing | Lint, six behavioral tests, a scoped static security scan, four isolated policy mutations and 1,000 sequential decisions succeed. | LOCAL_CHECKS_PASSED (exit 0) |
| regression | The demo removes the tenant check in a temporary copy. Cross-tenant authorization tests and the sequential exercise fail; mutation evaluation refuses an invalid baseline. | BLOCKED (exit 1) |
| tool-failure | The security command is replaced with a controlled exit 7. Other stages still run and their evidence is retained. | BLOCKED (exit 1) |

Use a new output directory each time: existing evidence is never overwritten.
Each directory contains `report.json` and full per-stage logs; exit codes,
durations and the hash of the loaded configuration stay visible. There is no
substitution of an old successful report.

## Quick start

Python **3.10+**, Windows or Linux. In the repository directory:

~~~sh
python -m venv .venv
~~~

Activate with `.venv\Scripts\Activate.ps1` in PowerShell, or
`source .venv/bin/activate` on Linux. Then:

~~~sh
python -m pip install -r requirements-dev.txt
~~~

The tools are pinned Ruff and Bandit; the runner and behavioral tests use
Python's standard library. Installing development tools needs a package
download; the scenarios themselves do not call a model or scan any external
target.

## Inspect the implementation

- [Source-change workflow](scripts/change_workflow.py): requirement, copied inputs, actual patch, acceptance checks, review binding and accepted artifact.
- [Runner](scripts/release_gate.py): configuration contract, subprocess lifecycle, reports and CLI.
- [Demo](scripts/demo.py): temporary project copies and three gate scenarios.
- [Mutations](scripts/mutations.py): role, tenant, status and amount-bound bypasses.
- [Architecture and threat boundaries](docs/architecture.md) · [Security policy](SECURITY.md).

A mutation counts as detected only if the unmodified baseline passed and the
mutated copy fails a behavioral assertion. An import error, crash or empty test
suite does not qualify as detection. The sequential exercise checks decisions;
it is not a concurrency, throughput or capacity benchmark. The policy in
[sample/policy.py](sample/policy.py) is a synthetic test fixture — not a
financial system or a production IAM service.

## Verification

The release gate passes on this code: **49 tests** (43 runner/workflow
regressions and six sample-policy tests), both CLI contract checkers
(`check_demo.py`, `check_change.py`) covering the three gate scenarios and
three source-change scenarios, Ruff and the scoped Bandit scan. CI runs the
same checks on Windows/Linux with Python 3.10/3.12; the exact published
commit's run is in the repository's Actions history.

~~~sh
python -m ruff check .
python -m unittest discover -s tests -v
python -m unittest sample.test_policy -v
python scripts/check_demo.py --output .runs/acceptance-1
python scripts/check_change.py --output .runs/changes-1 --allow-local-execution
~~~

`check_demo.py` asserts the exact failed stages and direct exits of the three
gate demos; `check_change.py` asserts the passing, regression and
review-blocked source-change contracts, including accepted-artifact presence.
Both return 0 only when their expected contracts hold; blocked direct
scenarios still exit 1. This is not a claim of exhaustive security or product
coverage. The static security scan reports medium/high findings; low-severity
notes about trusted subprocess use remain documented, not eliminated.

For another **trusted, reviewed** project, define a configuration using the
shape returned by [profile()](scripts/demo.py), then run:

~~~sh
python scripts/release_gate.py --project path/to/project --config checks.json --output .runs/project-1 --allow-local-execution
~~~

The acknowledgement is intentional. Read the commands first. A command that
returns 0 can still be meaningless: test inventory and relevant mutation
coverage remain the reviewer's responsibility. The gate does not recognize
zero tests or prove the substantive adequacy of arbitrary third-party checks.

## Scope and boundaries

The larger development workflow includes specification, implementation,
review, checks and release evidence. Provider routing, cost ceilings, context
tooling, hook installation and engineering skill libraries are separate
integrations; this repository does not vendor them or imply they ran during
the offline demo.

There is no claim of measured subscription savings, independent AI red-team
execution, complete vulnerability coverage, branch protection, signed
artifacts, deployment or rollback. The generic runner does not freeze source
while checks run. The change workflow hashes seven declared inputs, a bounded
copied workspace and check evidence at explicit checkpoints — not the whole
Git repository or an immutable build environment. A configuration hash is not
a source attestation. The environment allowlist reduces accidental credential
inheritance; it is not credential isolation. See the architecture notes before
using this runner outside a disposable development environment.

## License

No license is granted to this code or its assets. All rights reserved. Contact
the repository owner privately for any reuse request.