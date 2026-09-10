<#
.SYNOPSIS
    Run Python code-quality tools on an explicit list of files.

.DESCRIPTION
    Runs, in order:

        1. isort       - reformats imports
        2. black       - reformats code
        3. pydocstyle  - any nonzero exit is fatal
        4. pylint      - findings are reported but are not fatal
        5. dmypy       - type-checking errors are fatal

    isort and black are allowed to modify the files.

    The script stops immediately after a fatal failure and returns
    a nonzero exit code.

.EXAMPLE
    .\lint_all.ps1 foo.py bar.py

.EXAMPLE
    .\lint_all.ps1 ".\file with spaces.py" .\other.py
#>

param (
    [Parameter(
        Mandatory = $true,
        Position = 0,
        ValueFromRemainingArguments = $true
    )]
    [ValidateNotNullOrEmpty()]
    [string[]] $Files
)

# ----------------------------------------------------------------------
# Basic validation
# ----------------------------------------------------------------------

if ($Files.Count -eq 0) {
    Write-Error "Specify at least one Python file."
    exit 1
}

foreach ($file in $Files) {
    if (-not (Test-Path -LiteralPath $file -PathType Leaf)) {
        Write-Error "File not found: $file"
        exit 1
    }
}

# Fail early if one of the required programs isn't available.
$Tools = @(
    "isort",
    "black",
    "pydocstyle",
    "pylint",
    "dmypy"
)

foreach ($tool in $Tools) {
    if (-not (Get-Command $tool -ErrorAction SilentlyContinue)) {
        Write-Error "Required tool not found: $tool"
        exit 1
    }
}

# ----------------------------------------------------------------------
# isort
# ----------------------------------------------------------------------

Write-Host ""
Write-Host "=== isort ==="

& isort @Files

if ($LASTEXITCODE -ne 0) {
    Write-Error "isort failed with exit code $LASTEXITCODE."
    exit $LASTEXITCODE
}

# ----------------------------------------------------------------------
# black
# ----------------------------------------------------------------------

Write-Host ""
Write-Host "=== black ==="

& black @Files

if ($LASTEXITCODE -ne 0) {
    Write-Error "black failed with exit code $LASTEXITCODE."
    exit $LASTEXITCODE
}

# ----------------------------------------------------------------------
# pydocstyle
# ----------------------------------------------------------------------

Write-Host ""
Write-Host "=== pydocstyle ==="

& pydocstyle @Files

if ($LASTEXITCODE -ne 0) {
    Write-Error "pydocstyle failed with exit code $LASTEXITCODE."
    exit $LASTEXITCODE
}

# ----------------------------------------------------------------------
# pylint
#
# pylint deliberately returns nonzero exit codes when it reports lint
# findings.  For this workflow, those findings are informational, so
# ignore pylint's exit code.
# ----------------------------------------------------------------------

Write-Host ""
Write-Host "=== pylint ==="

& pylint @Files

$pylintExitCode = $LASTEXITCODE

if ($pylintExitCode -ne 0) {
    Write-Host ""
    Write-Host "pylint returned exit code $pylintExitCode; continuing."
}

# ----------------------------------------------------------------------
# mypy daemon
# ----------------------------------------------------------------------

Write-Host ""
Write-Host "=== mypy (dmypy) ==="

& dmypy run -- @Files

if ($LASTEXITCODE -ne 0) {
    Write-Error "mypy failed with exit code $LASTEXITCODE."
    exit $LASTEXITCODE
}

# ----------------------------------------------------------------------

Write-Host ""
Write-Host "=== All checks completed successfully ==="

exit 0