# Windows Setup

Rebuild a Windows 11 Pro PC from a USB drive. Keep its settings consistent between installations.

**Status** — This repository contains configuration data, three Sandbox launch files and a read-only test. Deployment, repair, USB creation and monitoring are planned. No installer runs from this repository yet.

## Start here

1. Read [AGENTS.md](AGENTS.md) and [the roadmap](ROADMAP.md).
2. Run `python tests/check.py` from the repository root with Python 3.10 or later. The test needs no external packages or administrator rights.
3. Review [the software inventory](config/applications.json) and the [machine profiles](profiles/). Copy [site.json](examples/site.json) to the ignored path `local/site.json` for private values. Keep secrets in the OS credential store.
4. Start with milestone 1. The first PowerShell command should display the proposed configuration without changing the computer.

## Planned profile editor

Use the [profile editor plan](docs/profile-editor.md) to build a GUI for creating and copying profiles, selecting settings, and controlling app installation and startup independently. Review the effective configuration, save locally, commit selected files and push when ready. The editor depends on the read-only planner.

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
