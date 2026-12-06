# vCard Terminal Viewer

`Show-VCard` browses contacts directly from ZIP archives and standalone VCF files. It opens sources read-only and displays the results in the terminal without extracting files or importing contacts.

## Setup

The wrapper targets PowerShell 7. The viewer uses Python 3.14, vobject 0.9.6.1, and Rich 15.0.0. If the packages are already installed in your `working` Conda environment, skip the installation command. From the repository root, run the following as needed.

```powershell
conda activate working
python -m pip install -r .\vcard\requirements.txt
```

The [shared PowerShell profile](../powershell/README.md) loads `Show-VCard`. To load the function in a single session, dot-source it from the repository root.

```powershell
. .\vcard\Show-VCard.ps1
$env:VCARD_DEFAULT_PATH = 'D:\Exports\Contacts.zip'
```

Set the variable in your machine-local PowerShell profile to keep the default across sessions. Use an absolute path there so that the default works from any directory. An explicit `-Path` takes precedence. The wrapper uses the active `working` environment, the standard Miniforge installation under the user's home directory, or `conda run -n working`.

## Usage

```powershell
Show-VCard Smolik
Show-VCard -List
Show-VCard Smolik -List
Show-VCard -All
Show-VCard Smolik -Raw
Show-VCard Smolik -VerboseFields
Show-VCard Smolik -Path other.zip
Show-VCard -Path contact.vcf
Get-Help Show-VCard -Full
```

With no arguments, the viewer lists the contacts in the configured default source, sorted by display name. With an explicit VCF path, it displays contact details unless `-List` is supplied. The search matches a literal substring of the VCF filename, including its extension, using Unicode case folding. In a consolidated VCF, every card shares the same filename for matching. The source column includes the card number within the file.

The Python CLI can also be run independently.

```powershell
conda run -n working python .\vcard\show_vcard.py --help
conda run -n working python .\vcard\show_vcard.py Smolik --list --path other.zip
```

## Input and output

- The viewer targets UTF-8 vCard 3.0, including Apple Data and Privacy exports with individual VCF files under `iCloud Contacts/vCards/`. It searches VCF members at any depth, skips AppleDouble `._*` entries, and supports multiple cards in a single ZIP member or standalone file.
- Formatted output shows contact fields, grouped Apple labels and preference markers. It summarizes `PHOTO` properties without printing payloads or fetching remote photos. `X-IMAGETYPE:PHOTO` is metadata and appears with `-VerboseFields`.
- Use `-VerboseFields` for technical and proprietary properties and `-Raw` for exact card text, including folded lines, line endings and embedded photo data. Raw output omits an initial UTF-8 BOM and text outside complete cards. It adds a line break between cards if the preceding card ended without one. Use the Python CLI directly when redirecting raw text and preserving line endings matters.
- A failed read or parse is reported on stderr. The viewer continues with other cards and returns exit status 1 for these errors or when no cards match. Argument errors return 2. The viewer expects UTF-8 text and unencrypted ZIP members. vCard 4.0 properties may display as plain text without full interpretation.

## Tests

Run from the repository root with pytest installed in `working`.

```powershell
conda run -n working python -m pytest vcard/tests
```
