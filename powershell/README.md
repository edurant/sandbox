# PowerShell Configuration

Portable, version-controlled PowerShell configuration shared across computers.

## Installation

Add the following to your machine-local `$PROFILE.CurrentUserAllHosts` profile, adjusting the repository path as necessary:

```powershell
if (Test-Path "$HOME\Desktop\sandbox\powershell\profile.ps1") {
    . "$HOME\Desktop\sandbox\powershell\profile.ps1"
}
```

Retain any existing machine-specific configuration, including automatically generated Conda initialization blocks.

Restart PowerShell or reload the profile to activate the configuration:

```powershell
. $PROFILE.CurrentUserAllHosts
```

## Available utilities

- `Show-Html`: Display HTML documents as formatted Markdown in the terminal. See the [Pandoc utility documentation](../pandoc/README.md).
- `Show-VCard`: Browse contacts in a ZIP archive or VCF file. See the [vCard utility documentation](../vcard/README.md).

## Configuration principles

- Keep shared functions, aliases, and preferences in this repository.
- Use paths relative to `$PSScriptRoot` when referencing repository files.
- Keep machine-specific configuration in the local PowerShell profile.
- Do not commit credentials, secrets, or private environment variables.
