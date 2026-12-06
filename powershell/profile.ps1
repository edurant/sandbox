# Portable PowerShell configuration
# Loaded by the machine-local CurrentUserAllHosts profile.

# HTML document viewer
. "$PSScriptRoot\..\pandoc\Show-Html.ps1"

# vCard contact viewer
. "$PSScriptRoot\..\vcard\Show-VCard.ps1"

# Use UTF-8 for console and native application I/O. This solves issues for communicating with modern programs like pandoc, but could break certain legacy Windows command-line applications that assume CodePage 1252 or other encodings.
[Console]::InputEncoding = [System.Text.UTF8Encoding]::new()
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new()
$OutputEncoding = [System.Text.UTF8Encoding]::new()
