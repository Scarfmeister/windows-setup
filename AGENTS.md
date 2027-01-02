# Instructions for Codex

Read README.md, ROADMAP.md and the affected JSON before editing. Use short technical sentences. Update documentation, examples and tests in the same change.

## Issue claiming

Before implementing an assigned issue:

1. Read the issue and its native and textual prerequisites. Check status labels, claim comments and open pull requests referencing the issue.
2. Stop if another session has claimed it. Never silently take over a claim.
3. Add `status: in progress`. Post a short claim comment with the branch, unique agent session identifier and UTC start time. Use the session ID or generate a UUID for the session.
4. Recheck labels, comments and open pull requests. If claims overlap, the earliest valid GitHub claim comment wins. Break timestamp ties by comment ID. The losing session stops and withdraws its claim without removing the winner's label.

Use a dedicated branch and worktree per issue. Stay within the assigned scope. Report newly discovered dependencies or conflicting work in the issue.

When complete, push the branch and open a pull request referencing the issue. Replace `status: in progress` with `status: review`. Comment with a short summary and verification results.

If blocked, replace `status: in progress` with `status: blocked`. Comment with the blocker and what is needed to resume.

When an issue closes, remove its workflow status labels. Preserve unrelated labels.

### Releasing an abandoned claim

Claims never expire automatically. A maintainer can release one manually after checking the branch, worktree, recent comments and open pull requests and confirming the session is no longer active. Comment with the reason and remove the workflow status label. Preserve existing work. A new session must claim the issue normally.

## Model Selection and Usage Optimization

- Give every new implementation, testing, documentation or bug issue one recommended model label. Parent tracking issues need none.
- Default to GPT-6.2 Sol Medium for general development. Select the least expensive model reasonably capable of the task using the label descriptions.
- Consider complexity, architectural impact, safety, uncertainty and testing requirements independently of issue size.
- Recommendations are overridable by the user. Increase reasoning effort or capability for repeated failures, unexpected complexity or significant safety concerns.
- Recommend splitting oversized issues when practical. Reevaluate the recommendation when scope changes substantially.
- Do not switch models automatically or start additional agents. Maintain all testing, security and acceptance requirements.
- Update this guidance as available models and usage costs change.

## Planner and editor

Keep Plan.ps1 read-only and compatible with Windows PowerShell 5.1 and PowerShell 7. Use native PowerShell modules and Pester tests. Keep Python optional for deployment. Never evaluate configuration as code. Reuse the planner for Qt previews and validation. Update planner/schema.json and docs/schema.md together. Preserve version 1 profiles until edited.

Default is the editor view of the existing shared files. Never create profiles/Default.json. Use the planner for impact and readiness. Review all computer plans before saving shared changes. Keep private fields out of public output and Git. Use synthetic screenshots. Update resources/help/en-US alongside inventory, setting and control changes. Run python -m editor.help.

## Constraints

- Resolve profiles deterministically. Reject unknown keys, missing references, duplicate IDs and ambiguous targets. Keep one application inventory. Never infer an uninstall.
- Separate inspection, planning, application and verification. Default to inspection. Use SupportsShouldProcess for changes. Respect WhatIf across child processes. Test a second run with zero changes.
- Use elevation only for machine actions. Run drive mapping and desktop settings in user context. Record prior state, return codes and reboot requirements. Redact secrets. Support rollback and resume. Never restart without approval.
- Preserve Defender, firewall, servicing, recovery, virtualization security, driver dependencies and remote access. Never apply generic service disable lists. Measure impact first.
- Do not format, repartition, assign a conflicting letter, redirect folders or delete synchronized data automatically. Verify local files and backup recovery before OneDrive removal.
- Require explicit trusted networks and authorized accounts before enabling inbound access. Reject empty or wildcard scopes. Test SSH keys before restricting authentication. Preserve an alternate access path.
- Never commit real site settings, tokens, keys, logs, installers or Windows images. Verify package provenance. Never run elevated tasks from writable user folders, removable media or an unverified download.
- Use a disposable Windows VM for changes. Mock system calls in unit tests. Never test against live disks or other PCs by default.

## Catalog changes

Read docs/settings-catalog.md. Keep stable IDs in planner/catalog.json, types in planner/schema.json, values in configuration and descriptions in resources/help/en-US. Use synthetic targets and leave unverified compatibility unknown. Preserve the PowerShell boundary for validation, impact, resolution and readiness. Use page IDs for navigation.

## Validation

Run `python tests/check.py` and the relevant Pester and Qt suites in docs/development.md. Add tests for each change. Use temporary checkouts and local remotes for all Git write tests. Report what was tested, what needs Windows and what remains unimplemented. Mark milestones complete only after their acceptance tests pass.
