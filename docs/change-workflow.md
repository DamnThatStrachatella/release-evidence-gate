# A source change with evidence, review and explicit acceptance

This workflow adds the missing step before the release gate: make one actual
source change in a separate working copy, prove the requirement and retain the
patch that was accepted. No original source is overwritten or deployed.

## Run the trusted offline example

Install the pinned tools from requirements-dev.txt, then use a **new output path**:

~~~sh
python -B -X utf8 scripts/change_workflow.py --scenario passing --output .runs/change-1 --allow-local-execution
python -B -X utf8 scripts/change_workflow.py --scenario regression --output .runs/regression-1 --allow-local-execution
python -B -X utf8 scripts/change_workflow.py --scenario review-blocked --output .runs/review-blocked-1 --allow-local-execution
~~~

Passing exits 0. Both blocked scenarios exit 1 and produce no accepted.patch.
An invalid setup or changed evidence exits 2. Existing output is never reused.
To check all three expected contracts without masking the direct exit codes:

~~~sh
python -B -X utf8 scripts/check_change.py --output .runs/change-contracts-1 --allow-local-execution
~~~

## The actual change

The sample policy already checks role, tenant, request status and amount. The new
requirement is: a suspended manager cannot approve. An absent suspension flag
keeps the existing behavior; only boolean False is an acceptable explicit flag.
Falsy non-booleans such as 0 or an empty string must not bypass the rule.

1. Copy seven explicitly listed fixture inputs into workspace/. Record their
   content hashes and the requirement in owner/spec.json.
2. Run the existing five-stage profile against the baseline. Separately run five
   owner acceptance cases from outside the editable workspace. The baseline must
   pass existing checks and fail exactly the two new suspension requirements by
   behavioral assertions, not by import errors or a missing tool.
3. Apply a fixed reviewed recipe to sample/policy.py in the copy. Save the actual
   unified diff as candidate.patch. There is no live model/code-writing worker.
4. Run all five stages again, plus the owner acceptance suite. Only the policy
   file may differ. The copy must have the same file hashes before/after checks,
   and the seven original source inputs must remain unchanged.
5. Record a separately supplied review decision against the exact input/evidence
   fingerprint. The reviewer label must differ from the implementer. Any open
   finding or request-changes decision blocks acceptance even when tests pass.
6. An explicit approver confirms that exact recorded review. Source, workspace,
   patch, owner checks, profiles and check evidence are revalidated. Success
   writes accepted.patch plus a receipt; it does not apply the patch to source.

The regression recipe intentionally removes the tenant check while adding the
new feature. Existing behavioral checks and owner acceptance block it. The
review-blocked case keeps passing code but retains an unresolved review finding.
These are executable negative paths, not screenshots of imagined outcomes.

## Inspect the artifacts

- owner/: requirement, acceptance source and reviewed five-stage configuration.
- workspace/: the actual candidate, including the runnable sample policy.
- checks/baseline/ and checks/candidate/: full per-stage logs and JSON reports.
- probes/: before/after owner acceptance logs.
- candidate.patch: the proposed source diff.
- state.json: input/candidate manifests, check results, frozen review and receipt.
- accepted.patch: present only after an eligible candidate and explicit acceptance.

The receipt binds the patch hash, evidence fingerprint and review binding. A
repeated matching acceptance does not rewrite it. If interrupted after artifact
creation but before receipt persistence, a retry verifies the matching artifact
and completes the receipt. A conflicting existing artifact is never overwritten.

## What the boundary does and does not mean

This is a deterministic implementation/review protocol around a small **trusted
fixture**, not a full AI engineer, independent live reviewer, human identity
verification or deployment system. The CLI uses clearly named fixture actor
labels. The library separates prepare, record_review and accept calls so a
trusted host can collect actual reviewer/approver decisions. Labels and content
hashes are not authentication, signatures or tamper-proof audit.

The copied directory is not an OS sandbox. Checks execute under the current OS
account and can access its files/network. The environment filter, timeouts and
file hashes do not confine hostile code. Use a disposable OS-isolated environment
without credentials and separate network controls before attempting arbitrary
agent-generated or third-party code. This demo accepts only two reviewed recipes,
not an arbitrary patch path or executable supplied in the request.

Manifests cover the seven declared source inputs and the full bounded candidate
copy, not the whole Git repository or dependencies. Protected owner checks are
outside the editable workspace but not OS-permission protected. File checks reject
links/reparse entries, unexpected candidate files and evidence changes detected
at checkpoints. They cannot detect a malicious transient change restored between
checks or defend against a privileged process forging all unsigned records.

This serial local workflow does not claim distributed locking, immutable build
execution, artifact signing, Git application, branch protection, release tags,
real model quality, production deployment, health checks or rollback. The original
five-stage runner retains its own documented limits; a successful command is not
proof of exhaustive coverage. Fixed acceptance cases and mutations demonstrate
only the rules they actually exercise.
