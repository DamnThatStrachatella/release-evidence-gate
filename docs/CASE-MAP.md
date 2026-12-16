# Business case and executable coverage

The wider development environment combines specification, implementation,
review, checks, model routing and context management. This repository extracts
the deterministic release decision plus a reviewed-fixture source-change workflow. It does not reproduce the whole harness.

| Business requirement | Current implementation | Behavioral evidence |
| --- | --- | --- |
| Reject incomplete/ambiguous check configuration | Strict five-stage profile and duplicate/unknown-key rejection | test_duplicate_json_keys_rejected; test_unknown_stage_key_rejected |
| Keep tool failure distinct from no findings | Nonzero exit, timeout and launch failure block the verdict | test_timeout_and_missing_executable_fail; tool-failure demo |
| Keep fresh, inspectable evidence | New output directory, stage logs and loaded-config hash | test_never_overwrites_previous_evidence; test_hash_describes_config_loaded_not_later_file_contents |
| Prove the tests can catch an actual policy regression | Four isolated source mutations and a failing-tenant-check demo | scripts/mutations.py; regression demo |
| Check both successful and intentionally blocked paths | Acceptance checker asserts exact failed stages and direct exit codes | scripts/check_demo.py, CI Windows/Linux matrix |
| Rehearse an actual source change and prove the new requirement | Copied seven-file fixture, strict suspension guard, external owner acceptance cases before/after, real five-stage checks | test_baseline_and_actual_new_requirement_gap; test_candidate_runs_real_five_stage_gate |
| Keep review and acceptance separate from passing checks | Frozen evidence-bound review, unresolved findings block, explicit approval exports only the reviewed patch | test_unresolved_review_blocks_passing_checks; test_candidate_change_after_review_invalidates_acceptance; scripts/check_change.py |
| Reconcile an interrupted artifact export without overwrite | Exact artifact/hash comparison and matching receipt replay | test_restart_after_artifact_before_receipt_is_reconciled; test_preexisting_conflicting_artifact_is_not_overwritten |

[Run the source-change workflow](change-workflow.md). It uses fixed reviewed offline recipes and fixture actor labels, not a live implementation/review agent. The original source is not modified.

## Not represented yet

Specification-to-task planning, a code-writing worker, independent live review,
provider routing, cost ceilings, context tooling, hook installation and
upstream skill libraries are not included. The adversarial stage is deterministic
mutation testing, not an autonomous red-team agent. Sequential sample decisions
are not service load testing.

The generic runner is not an OS sandbox or source snapshot. The new change workflow copies and hashes seven explicit fixture inputs and validates a bounded workspace/evidence at checkpoints, not an immutable build. Neither is a signed attestation, dependency/secrets audit, deployment system, health check or rollback mechanism. A successful profile proves only the commands and relevant assertions it executed.

[Runner](../scripts/release_gate.py) · [Scenarios](../scripts/demo.py) ·
[Runner regressions](../tests/test_release_gate.py) · [Architecture](architecture.md)
