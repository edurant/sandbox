# Pandoc Terminal Viewer

A PowerShell utility for viewing HTML documents as formatted Markdown directly in the terminal.

## Requirements
- PowerShell 7
- Pandoc (`winget install --id JohnMacFarlane.Pandoc -e`)

## Installation
Dot-source `Show-Html.ps1` from your PowerShell profile, adjusting the path to your local repository:

## Usage

````powershell
Show-Html document.html
Show-Html document.html -Raw
Show-Html https://example.com
Get-Help Show-Html -Full
````

## Implementation
Pandoc converts HTML to GitHub Flavored Markdown, discarding unnecessary HTML containers and raw markup. The terminal-view.lua filter converts headings nested within list items to bold paragraphs, working around limitations in PowerShell's `Show-Markdown` renderer.

The resulting Markdown is rendered using `Show-Markdown` unless the `-Raw` switch is specified.

This utility is intended for convenient terminal viewing rather than lossless document conversion.
