function Show-Html {
    <#
    .SYNOPSIS
        Displays HTML content as formatted Markdown in the terminal.

    .DESCRIPTION
        Uses Pandoc to convert HTML to simplified GitHub Flavored
        Markdown, with a Lua filter to convert headings within list
        items to bold text. Renders the result using Show-Markdown.

    .PARAMETER Path
        Path to an HTML file or an HTML document URL.

    .PARAMETER Raw
        Outputs Markdown source instead of rendering it.

    .EXAMPLE
        Show-Html .\document.html

    .EXAMPLE
        Show-Html .\document.html -Raw

    .EXAMPLE
        Show-Html https://example.com
    #>

    [CmdletBinding()]
    param(
        [Parameter(Mandatory, Position = 0)]
        [string]$Path,

        [switch]$Raw
    )

    $filter = Join-Path $PSScriptRoot 'terminal-view.lua'

    $md = pandoc `
        -f html-native_divs-native_spans `
        -t gfm-raw_html `
        --wrap=none `
        "--lua-filter=$filter" `
        -- $Path | Out-String

    if ($LASTEXITCODE -ne 0) {
        throw "Pandoc conversion failed (exit code $LASTEXITCODE)."
    }

    if ($Raw) {
        $md
    } else {
        $md | Show-Markdown
    }
}
