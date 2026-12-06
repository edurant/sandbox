function Show-VCard {
    <#
    .SYNOPSIS
        Browse contacts in a ZIP archive or VCF file.

    .PARAMETER Query
        Case-insensitive literal substring of the VCF filename.

    .PARAMETER List
        List matching contacts alphabetically. This is the default with no arguments.

    .PARAMETER All
        Display contact details. A query still filters the results when supplied.

    .PARAMETER Raw
        Display original vCard text, including any embedded photo data.

    .PARAMETER VerboseFields
        Include technical and proprietary fields in the formatted output.

    .PARAMETER Path
        ZIP archive or VCF file. Defaults to VCARD_DEFAULT_PATH.

    .EXAMPLE
        Show-VCard Smolik -List

    .EXAMPLE
        Show-VCard -Path .\contact.vcf
    #>

    [CmdletBinding()]
    param(
        [Parameter(Position = 0)]
        [string]$Query,

        [switch]$List,
        [switch]$All,
        [switch]$Raw,
        [switch]$VerboseFields,
        [string]$Path
    )

    $scriptPath = Join-Path $PSScriptRoot 'show_vcard.py'
    $pythonArgs = @('-X', 'utf8', $scriptPath)
    if ($List) { $pythonArgs += '--list' }
    if ($All) { $pythonArgs += '--all' }
    if ($Raw) { $pythonArgs += '--raw' }
    if ($VerboseFields) { $pythonArgs += '--verbose-fields' }
    if ($PSBoundParameters.ContainsKey('Path')) { $pythonArgs += "--path=$Path" }
    if ($Query) { $pythonArgs += @('--', $Query) }

    $workingPython = Join-Path $HOME 'miniforge3/envs/working/python.exe'
    if ($env:CONDA_DEFAULT_ENV -eq 'working' -and (Get-Command python -CommandType Application -ErrorAction SilentlyContinue)) {
        python @pythonArgs
    } elseif (Test-Path -LiteralPath $workingPython -PathType Leaf) {
        & $workingPython @pythonArgs
    } elseif (Get-Command conda -ErrorAction SilentlyContinue) {
        conda run --no-capture-output -n working python @pythonArgs
    } else {
        throw "Python from the Conda 'working' environment was not found. Initialize Conda for PowerShell or activate 'working', then try again."
    }
}
