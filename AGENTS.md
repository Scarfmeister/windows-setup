# Instructions for Codex

Read README.md, ROADMAP.md and the affected JSON before editing. Use short technical sentences. Update documentation, examples and tests in the same change.

## First implementation

Build the read-only plan in milestone 1. Keep the Windows bootstrap compatible with Windows PowerShell 5.1 until PowerShell 7 is available. Use native PowerShell modules and Pester tests. Keep Python optional for deployment. Never evaluate configuration as code.

## Constraints

- Resolve profiles deterministically. Reject unknown keys, missing references, duplicate IDs and ambiguous targets. Keep one application inventory. Never infer an uninstall.
- Separate inspection, planning, application and verification. Default to inspection. Use SupportsShouldProcess for changes. Respect WhatIf across child processes. Test a second run with zero changes.
- Use elevation only for machine actions. Run drive mapping and desktop settings in user context. Record prior state, return codes and reboot requirements. Redact secrets. Support rollback and resume. Never restart without approval.
- Preserve Defender, firewall, servicing, recovery, virtualization security, driver dependencies and remote access. Never apply generic service disable lists. Measure impact first.
- Do not format, repartition, assign a conflicting letter, redirect folders or delete synchronized data automatically. Verify local files and backup recovery before OneDrive removal.
- Require explicit trusted networks and authorized accounts before enabling inbound access. Reject empty or wildcard scopes. Test SSH keys before restricting authentication. Preserve an alternate access path.
- Never commit real site settings, tokens, keys, logs, installers or Windows images. Verify package provenance. Never run elevated tasks from writable user folders, removable media or an unverified download.
- Use a disposable Windows VM for changes. Mock system calls in unit tests. Never test against live disks or other PCs by default.

## Validation

Run `python tests/check.py`. Add tests for each change. Report what was tested, what needs Windows and what remains unimplemented. Mark milestones complete only after their acceptance tests pass.
