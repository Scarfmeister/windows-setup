# Windows Setup

Rebuild a Windows 11 Pro PC from a USB drive. Keep its settings consistent between installations.

**Status** — The planner reads desired configuration. The desktop editor manages Default, computer profiles, private inputs, readiness and reviewed Git operations. Neither tool inspects or changes Windows. Deployment, repair, USB creation and monitoring remain planned.

## Start here

1. Read [AGENTS.md](AGENTS.md) and [the roadmap](ROADMAP.md).
2. Run `python tests/check.py` from the repository root with Python 3.10 or later. The test needs no external packages or administrator rights.
3. Review [the software inventory](config/applications.json) and the [machine profiles](profiles/). Copy [site.json](examples/site.json) to the ignored path `local/site.json` for private values. Keep secrets in the OS credential store.
4. Run the planner as a standard user in the repository root. Windows PowerShell 5.1 and PowerShell 7 work without Python or Git.

~~~powershell
.\Plan.ps1 -ListProfiles
.\Plan.ps1 -Profile TheCommandScarf
.\Plan.ps1 -Profile TheDeskScarf
.\Plan.ps1 -Profile TheMobileScarf
.\Plan.ps1 -Profile TheCommandScarf -Format Json
.\Plan.ps1 -Profile TheCommandScarf -Compare TheDeskScarf
~~~

Exit 0 means the request is valid. Check warnings and unresolved inputs separately. Exit 2 means a configuration or selection error. PowerShell invocation failures can return 1. Use `-Root <folder>` for an offline data copy. Use `-Format Json` on any command for structured output.

## Desktop editor

Use 64-bit Python 3.10–3.13. Set up the local environment once.

~~~powershell
python -m venv build\venv
.\build\venv\Scripts\python.exe -m pip install -r requirements-editor.txt
.\Editor.cmd
~~~

Double-click **Editor.cmd** on later runs. Use **Profile** to create, copy, import or rename. Use **Review** to compare. Save, commit and push separately. Git is optional. See the [editor guide](docs/profile-editor.md), [schema reference](docs/schema.md), [example override](examples/ReviewPC.json) and [development and testing notes](docs/development.md).

### Find a setting

Use **Ctrl+K** anywhere to search pages, setting IDs, help and applications. Press Enter to jump to a result. **Alt+Left** returns to the previous page. The resizable **Details** panel explains sources, dependencies and planning limits. See **Review changes → Planning notes** for the current draft. Compatibility is unknown until verified. There is no Windows inventory or deployment in the editor.

The [settings catalog](docs/settings-catalog.md) covers 89 settings across 17 editor pages. The [schema](planner/schema.json) still defines the allowed values. Existing configuration files and computer profiles need no migration.

### Shared defaults and profiles

Choose **Default** at the top of the profile selector to edit shared preferences and manage the inventory. Switch to a computer to set explicit choices. Click a checkbox or press Space. A partial check uses Default. The table shows the resulting value. Switching keeps drafts open.

Use **Impact** to see affected computers. **Save Default**, **Save inventory**, **Save profile**, **Save private** and **Save all** are local operations. Review and publish approved public files separately on the Git page.

Use [Private and Readiness](docs/private-configuration.md) to separate installation inputs from public configuration. Readiness describes configuration completeness only. Run `python -m editor.help` for the [help coverage report](docs/help-resources.md).

## Computer profiles

| Profile | Purpose | Exceptions |
| --- | --- | --- |
| [TheCommandScarf](profiles/TheCommandScarf.json) | Gaming, VR, CAD and development | Hosts SSH, RDP and one file share. No Pear Desktop. |
| [TheDeskScarf](profiles/TheDeskScarf.json) | Recording and music | Adds OBS, capture software and Pear Desktop. Hosts no managed share. |
| [TheMobileScarf](profiles/TheMobileScarf.json) | Laptop | Starts with the common applications. |

Use one inventory. Start with entries where core is true. Add profile entries, subtract exclusions and apply login overrides last. Install each app once. A missing entry never authorizes removal. Use explicitUninstall only after review. Package methods are candidates until verified. Login controls user startup, independently of driver, backup and network services.

Keep KDE Connect for phone transfers. Test Mouse Without Borders on both desktops before retiring Deskflow. Use Firefox for PDFs. Leave the Windows 11 context menu unchanged. Keep long paths enabled and test the applications that need them.

## Storage and access

| Letter | Use |
| --- | --- |
| C: | Windows, applications, temporary files and protected setup cache |
| S: | Existing Storage volume on TheCommandScarf for games, large files and the shared folder |
| B: | NAS backup share |
| L: | Shared folder on TheCommandScarf, including on that computer |
| N: | General NAS share |

Enter the two actual NAS paths, trusted networks, authorized users and storage volume ID locally. Leave existing mappings intact on conflicts. Review the old L: target before migration. Map drives in the signed-in user's session. Background backup tasks use the UNC path and separate credentials. Test access before sign-in from a second PC while the host is awake. Never expose remote access to the public internet.

## Sandbox launch files

Enable Windows Sandbox and its virtualization dependencies first. Skip the full Hyper-V management installation. Create the required empty host folders before launch. Open the desired file in [sandbox](sandbox/).

| File | Network | Clipboard | Host folder |
| --- | --- | --- | --- |
| Isolated.wsb | Off | Off | C:\Sandbox\Incoming, read only |
| Internet.wsb | On | Off | None |
| Development.wsb | On | On | C:\Sandbox\Project, writable |

Network access can reach LAN devices. Use Development only for trusted code. Changes in its mapped folder survive shutdown. Never map the repository root, home folder or credentials.

## USB and recovery design

Keep official Windows installation media and the versioned setup payload separate on the USB. Refresh the payload alone when Windows media has not changed. During setup, select the disk manually. Preserve Linux, EFI and data partitions. Verify and cache the payload plus installation files locally when space permits. Run audits from the protected local copy with the USB removed. Keep private settings separate from replaceable releases.

A cache on C: disappears during a clean installation. Keep a verified USB and a separate NAS copy of the media and private configuration. The cache does not replace backups. Third-party downloads still require internet access unless separately cached.
