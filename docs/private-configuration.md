# Private inputs and readiness

Use **Private** to choose Common site or This computer. The second scope requires a physical computer selection. Choose Local value, Ask at install or Use common site. Enter one account or network per line. Select **Save private** to persist pending inputs. Review lists changed private filenames with their contents hidden.

| Classification | Location | Treatment |
| --- | --- | --- |
| Shared repository | config/*.json | Default changes can affect every computer. |
| Computer repository | profiles/NAME.json | Roles, volume layout and explicit choices are public. |
| Private common | local/site.json | Shared site data stays outside Git. |
| Private computer | local/computers/NAME.json | Overrides common fields by exact name. |
| Sensitive | backupCredential | Store only a non-secret reference label or an installation prompt. |
| Installation input | prompt array | Lists fields deliberately deferred. |
| Automatic | Readiness rows | Future observations such as Windows build. No inspection runs now. |
| Local interface | local/preferences.json | Theme, grouping and row density persist on normal close. |

All private fields are optional at planning time. A computer field replaces the entire common value. A prompt masks a supplied common value. A computer value cancels a common prompt. A field cannot be both provided and deferred in the same file. Null for nullable values and empty arrays leave a requirement unsatisfied. Removing a computer key resumes the common choice. Put volume identifiers in the computer file. Existing common storageVolumeId remains supported for compatibility. Verify the actual volume independently.

A synthetic computer file can contain the following.

~~~json
{
  "prompt": ["backupCredential", "storageVolumeId"]
}
~~~

An alternative credential field is **"backupCredential": "ref:backup"**. The suffix is a non-secret lookup label of 1–64 letters, digits, dots, underscores or hyphens starting with a letter or digit. No credential is retrieved. Never enter a password, recovery key, access token or private key in any field. The private JSON is plaintext. Git exclusion provides no encryption. Restrict access to the checkout and maintain protected backups.

The global search index includes private field IDs and public help only. The catalog labels site fields private. Assessment and impact reports never contain local values. The last page, collapsed sidebar categories, details visibility and splitter sizes are UI preferences in local/preferences.json. Search strings are not saved.

The editor verifies that private destinations in a checkout are ignored and untracked. A plain data copy supports offline saves. Keep /local/ excluded if you later initialize a repository there. Never force-add it. The editor rejects linked configuration paths and restricts publication to approved files. It checks public content for recognizable credential patterns and direct copies of local values. Free text can still contain sensitive information that a scanner cannot recognize. Review every public patch. Private values are visible when editing them. Use synthetic copies for screenshots and demonstrations.

## Reading the checklist

Readiness assesses desired configuration only. Each required site field counts once even when several mappings use it. The older unresolved list remains per dependent action. Backups need a destination and a credential decision. Hosting needs trusted networks and authorized accounts. Existing managed storage needs a volume ID. Selected WinGet records without package IDs are unresolved dependencies.

- **Blocked by configuration problems** means validation failed, a required input is missing or a dependency is unresolved.
- **Ready with interactive installation steps** means remaining required inputs are marked for prompts.
- **Ready for unattended installation** means these configuration checks have no outstanding required fields.

Neither ready status verifies package provenance, credentials, hardware or host reachability. No deployment or USB creation exists. Double-click a requirement or press Enter to open the relevant page. Export checklist writes requirement names and statuses only. Resolve planner errors before relying on the checklist.

## Future portable credential design

Use a reviewed, maintained credential vault with its established encrypted portable format and supported library. Keep the vault outside the repository and separate from replaceable releases. Store only opaque reference labels here. A future installer would prompt for authorization, unlock the vault through its supported interface, resolve only the requested entry for the current computer and release it after use. Keep unlock material separate from the vault and installation media. Never put it in command-line arguments, environment dumps, diagnostic output or unattended answer files.

Before implementing that work, choose the vault, review its threat model and recovery support, define offline recovery, rotation and revocation procedures, and test lost media, locked vaults, missing entries and restore failures in disposable environments. Require an explicit prompt or stop on failure. No custom encryption, vault access, key handling or credential deployment is implemented here.
