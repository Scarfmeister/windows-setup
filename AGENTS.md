# Instructions for Codex

Read README.md, ROADMAP.md and the affected JSON before editing. Use short technical sentences. Update documentation, examples and tests in the same change.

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
