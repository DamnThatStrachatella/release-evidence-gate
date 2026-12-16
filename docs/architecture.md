# Architecture and boundaries

## Decision flow

1. Read configuration bytes once and validate the entire profile before creating evidence.
2. Reserve a new output directory; an existing directory is an error, not a resume.
3. Run each reviewed command in the supplied project directory with no stdin and
   an environment allowlist. Resolve the literal executable name python to the
   runner's interpreter so checks use the same installed tools.
4. Store complete stdout/stderr in a separate stage log. Nonzero exit, timeout
   and launch failure block the verdict. Continue collecting remaining evidence
   unless process cleanup is known to have failed.
5. Save the aggregate result and SHA-256 of the initially loaded configuration.
   The direct CLI exits 0 for passed, 1 for blocked and 2 for setup/config errors.

No command string is evaluated through a shell. The configuration is executable
policy: only use commands that you already trust. Stage order follows the array
in the reviewed configuration; five unique required names are enforced.

## What the regression suite covers

Configuration completeness, uniqueness and types; duplicate JSON keys; unknown
options; timeout bounds; null bytes; an explicit execution acknowledgement;
retained failure logs; environment credential exclusion; interpreter resolution;
timeout/launch failure; fail-closed cleanup handling; fresh output reservation;
matching in-memory/persisted reports; and fingerprinting the configuration before
a check can modify its file.

The mocked cleanup-failure tests prove control flow, not OS-level containment.
The real timeout test terminates a sleeping child. This is not a test of every
process-detachment technique or hostile descendant behavior.

## Demonstration checks

| Stage | Actual command / scope | Not demonstrated |
| --- | --- | --- |
| quality | Ruff on sample and scripts | Correctness or minimal design |
| tests | Six explicit unittest cases for the approval policy | Exhaustive product coverage |
| security | Bandit on sample, medium/high severity blocking | Dependency, secret, application or infrastructure audit |
| adversarial | Four isolated source mutations and behavioral tests | A live red-team agent or arbitrary attack execution |
| load | 1,000 sequential policy decisions | Network load, concurrent writes or capacity |

Unit tests for runner mechanics intentionally use trivial child commands. Those
commands are fixtures for lifecycle behavior, not an acceptable release profile.
The acceptance checker executes the real sample profile separately.

## Trust model

The host, Python runtime, project code, check commands and allowlisted home/temp
paths are trusted. A child process can read accessible files, open sockets,
write outside the project, consume disk space or deliberately misreport success.
Removing provider variables does not hide credentials in files, agent sockets,
CLI arguments or the OS account. Logs can contain anything a trusted tool prints.

Timeouts and process groups provide bounded waiting and best-effort cleanup.
They do not impose CPU, memory, output-size or network quotas, and they do not
prove the absence of detached descendants. A dedicated disposable VM/container,
OS access control and network restrictions are necessary before executing hostile
or unreviewed generated code. Do not treat this runner as that boundary.

Report creation is local and unsigned. A process with write access can tamper
with code or evidence. The config fingerprint is not a repository digest, signed
attestation, lock or provenance proof. A failed/interrupted run can leave partial
logs; absent report means incomplete evidence, never success.

Local Git hooks are bypassable. This repository's CI checks the runner and demo,
not your downstream release. Branch protection, trusted CI execution, immutable
source revisions, artifact signing, deployment health checks and rollback require
separate integration.

## Rehearsed source changes

The optional change_workflow.py fixes a reviewed sample requirement in a separate directory. It records seven source-file hashes, executes the real gate before/after, proves the expected assertion-level gap in five owner acceptance cases and exports only an accepted patch. Owner checks/profile/specification are outside the editable workspace, but not permission-isolated from the OS user.

The candidate is checked for unexpected file changes and byte differences before/after checks. Review and acceptance revalidate original inputs, candidate, patch and evidence fingerprints. Actor labels are trusted host inputs, not authentication. Open review findings or any failed eligibility condition block artifact acceptance. An interrupted artifact write/receipt boundary can be retried if the existing artifact exactly matches; conflicting data is never overwritten.

This is not a live code-writing agent or independent AI review. It does not execute arbitrary patches, apply changes to the original Git checkout or deploy. Copying is not OS isolation, checkpoint hashes are not immutable execution or signatures, and privileged concurrent manipulation is outside the trust model. See [the executable workflow contract](change-workflow.md).

## Integration choices

Keep commands small and explicit. Add a scoped project test suite and a mutation
that breaks a meaningful invariant before claiming coverage. Use real schemas
or deployed test targets only when available and authorized. Do not add a scanner
name merely to lengthen a tool list.

The demo uses temporary synthetic project copies. It does not install hooks,
change global model settings or execute an agent-generated script. It does not
copy the skill libraries or implementations of external routing/context tools.
