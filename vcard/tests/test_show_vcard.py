"""Exercise the vCard viewer against synthetic input."""

import codecs
import zipfile
from pathlib import Path

import pytest

from vcard.show_vcard import main

FIXTURES = Path(__file__).parent / "fixtures"
CONTACT = FIXTURES / "Zoë Smolik [lab].vcf"
CONSOLIDATED = FIXTURES / "consolidated.vcf"
ADA = b"BEGIN:VCARD\nVERSION:3.0\nFN:ada Example\nEND:VCARD\n"


@pytest.fixture(name="contacts_zip")
def make_contacts_zip(tmp_path: Path) -> Path:
    """Build a nested archive with mixed filenames and unrelated content."""
    path = tmp_path / "Synthetíc contacts.zip"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        prefix = "iCloud Contacts/vCards/"
        archive.write(CONTACT, prefix + CONTACT.name)
        archive.writestr(prefix + "last.VCF", ADA)
        archive.writestr(prefix + "ignored.txt", "not a card")
        archive.writestr("__MACOSX/" + prefix + "._" + CONTACT.name, b"AppleDouble")
    return path


def test_list_default_and_path_override(
    contacts_zip: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Default to a sorted list and prioritize an explicit VCF path."""
    original = contacts_zip.read_bytes()
    monkeypatch.setenv("VCARD_DEFAULT_PATH", str(contacts_zip))
    assert main([]) == 0
    output = capsys.readouterr().out
    assert output.index("ada Example") < output.index("Zoë Smolik [lab]")
    assert "example.invalid" not in output

    assert main(["--path", str(CONTACT)]) == 0
    output = capsys.readouterr().out
    assert "zoe@example.invalid" in output
    assert "ada Example" not in output
    assert contacts_zip.read_bytes() == original
    assert list(contacts_zip.parent.iterdir()) == [contacts_zip]


@pytest.mark.parametrize("query", ["sMoLiK", "[LAB]", "ZOË"])
def test_list_filters_literal_filename(
    contacts_zip: Path, query: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """Search only the VCF filename with literal, case-folded matching."""
    assert main([query, "--list", "--path", str(contacts_zip)]) == 0
    output = capsys.readouterr().out
    assert "Zoë Smolik [lab]" in output
    assert "ada Example" not in output
    assert "zoe@example.invalid" not in output


def test_formatted_fields(
    contacts_zip: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Render Apple labels, vCard values, and a photo summary."""
    monkeypatch.setenv("COLUMNS", "120")
    assert main(["Smolik", "--path", str(contacts_zip)]) == 0
    output = capsys.readouterr().out
    for value in (
        "Dr. Zoë María Smolik III",
        "Example Research / Signal Team",
        "Phone (Field desk, preferred)",
        "Phone (Home)",
        "+1-202-555-0101",
        "+1-202-555-0102",
        "zoe@example.invalid",
        "alternate@example.invalid",
        "Email (HOME, preferred)",
        "Address (Studio)",
        "10 Example Avenue",
        "Suite 5",
        "Example City, WI 00000",
        "1990-01-02",
        "https://example.invalid/studio",
        "First line",
        "Second line with a folded continuation",
        "an escaped comma, plus [markup].",
        "Embedded photo (8 bytes)",
    ):
        assert value in output
    assert "iVBORw0K" not in output
    assert "X-TEST-FIELD" not in output
    assert "X-IMAGETYPE" not in output
    first_note_line = next(
        i for i, line in enumerate(output.splitlines()) if "First line" in line
    )
    assert output.splitlines()[first_note_line + 1].strip().startswith("Second line")


def test_verbose_fields(capsys: pytest.CaptureFixture[str]) -> None:
    """Make proprietary properties available without exposing photo bytes."""
    assert main(["--verbose-fields", "--path", str(CONTACT)]) == 0
    output = capsys.readouterr().out
    assert "VERSION" in output
    assert "PRODID" in output
    assert "X-TEST-FIELD" in output
    assert "X-IMAGETYPE" in output
    assert "item1.TEL" in output
    assert "item3.X-ABADR" in output
    assert "iVBORw0K" not in output


def test_raw_preserves_payload_and_physical_lines(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Preserve CRLF, original folding, and the final line without a newline."""
    raw = CONTACT.read_bytes().decode().replace("\r\n", "\n").rstrip("\n")
    raw = raw.replace("\n", "\r\n")
    archive_path = tmp_path / "raw.zip"
    with zipfile.ZipFile(archive_path, "w") as archive:
        archive.writestr("contacts/First.vcf", codecs.BOM_UTF8 + raw.encode())
        archive.writestr("contacts/Second.vcf", ADA)
    assert main(["--all", "--raw", "--path", str(archive_path)]) == 0
    assert capsys.readouterr().out == raw + "\n" + ADA.decode()


@pytest.mark.parametrize("in_archive", [False, True])
def test_consolidated_recovers_after_invalid_cards(
    tmp_path: Path, in_archive: bool, capsys: pytest.CaptureFixture[str]
) -> None:
    """Show valid cards before and after invalid cards in either source type."""
    path = CONSOLIDATED
    if in_archive:
        path = tmp_path / "mixed.zip"
        with zipfile.ZipFile(path, "w") as archive:
            archive.write(CONSOLIDATED, "nested/" + CONSOLIDATED.name)
    assert main(["--all", "--path", str(path)]) == 1
    output = capsys.readouterr()
    assert "Zora Example" in output.out
    assert "ada Example" in output.out
    assert "42 Sample Street" in output.out
    assert "Photo" not in output.out
    assert "Unreadable Example" not in output.out
    assert "consolidated.vcf (card 2): vCard parsing failed" in output.err
    assert "consolidated.vcf (card 3): missing END:VCARD" in output.err
    assert "SECRET INVALID PROPERTY LINE" not in output.err


def test_invalid_utf8_and_corrupt_zip_member(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Continue after an encoding failure and a ZIP member read failure."""
    path = tmp_path / "errors.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("bad-crc.vcf", b"unique bytes to corrupt")
        archive.writestr("multiple.vcf", ADA.replace(b"ada", b"\xff") + ADA)
    path.write_bytes(path.read_bytes().replace(b"unique bytes", b"damage bytes"))
    assert main(["--all", "--path", str(path)]) == 1
    output = capsys.readouterr()
    assert "bad-crc.vcf: Bad CRC" in output.err
    assert "multiple.vcf (card 1): invalid UTF-8" in output.err
    assert "ada Example" in output.out


def test_consolidated_photo_references_and_raw(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Summarize photo URIs and preserve both complete cards in raw mode."""
    path = tmp_path / "photos.vcf"
    remote = b"PHOTO;VALUE=URI:https://example.invalid/portrait.png"
    embedded = b"PHOTO;VALUE=URI:data:image/png;base64,iVBORw0KGgo="
    raw = ADA.replace(b"END:VCARD", remote + b"\nEND:VCARD") + ADA.replace(
        b"END:VCARD", embedded + b"\nEND:VCARD"
    )
    path.write_bytes(raw)
    assert main(["--path", str(path)]) == 0
    output = capsys.readouterr().out
    assert "Photo reference" in output
    assert "Embedded photo" in output
    assert "example.invalid" not in output
    assert "iVBORw0KGgo=" not in output

    assert main(["--raw", "--path", str(path)]) == 0
    assert capsys.readouterr().out == raw.decode()


def test_no_match_uses_basename_and_exit_status(
    contacts_zip: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Ignore both directory names and contact fields in a filename search."""
    assert main(["iCloud", "--path", str(contacts_zip)]) == 1
    assert "no matching vCards" in capsys.readouterr().err
    assert main(["ada", "--path", str(contacts_zip)]) == 1
    assert "no matching vCards" in capsys.readouterr().err


def test_default_standalone_lists(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Keep the no-argument list default for a configured standalone source."""
    monkeypatch.setenv("VCARD_DEFAULT_PATH", str(CONTACT))
    assert main([]) == 0
    output = capsys.readouterr().out
    assert "Contact" in output
    assert "zoe@example.invalid" not in output


def test_missing_source(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Report configuration errors through the command-line parser."""
    monkeypatch.delenv("VCARD_DEFAULT_PATH", raising=False)
    with pytest.raises(SystemExit) as exc:
        main([])
    assert exc.value.code == 2
    assert "VCARD_DEFAULT_PATH" in capsys.readouterr().err
