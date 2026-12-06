"""Browse contacts in ZIP archives and standalone vCard files."""

import argparse
import codecs
import io
import lzma
import os
import re
import sys
import zipfile
import zlib
from collections.abc import Callable, Iterator
from pathlib import Path, PurePosixPath

import vobject  # type: ignore[import-untyped]
from rich.console import Console
from rich.table import Table
from rich.text import Text
from vobject import base, vcard

CARD_BOUNDARY = re.compile(
    rb"(?:\A|(?<=[\r\n]))(BEGIN|END):VCARD[ \t]*(?:\r\n|\r|\n|\Z)", re.IGNORECASE
)
TERMINAL_CONTROLS = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]")
CONTACT_FIELDS = {
    "n": "Name",
    "nickname": "Nickname",
    "org": "Organization",
    "title": "Title",
    "role": "Role",
    "tel": "Phone",
    "email": "Email",
    "adr": "Address",
    "label": "Mailing label",
    "bday": "Birthday",
    "anniversary": "Anniversary",
    "url": "URL",
    "impp": "Instant messaging",
    "note": "Note",
    "photo": "Photo",
}
ZIP_READ_ERRORS = (
    OSError,
    zipfile.BadZipFile,
    RuntimeError,
    EOFError,
    zlib.error,
    lzma.LZMAError,
)


def _sources(
    path: Path, query: str, report: Callable[[str], None]
) -> Iterator[tuple[str, bytes]]:
    """Read matching VCF members directly from the source."""
    if path.suffix.casefold() == ".vcf":
        if query in path.name.casefold():
            yield path.name, path.read_bytes()
        return

    with zipfile.ZipFile(path, "r") as archive:
        for entry in archive.infolist():
            member_path = PurePosixPath(entry.filename)
            if (
                entry.is_dir()
                or member_path.suffix.casefold() != ".vcf"
                or member_path.name.startswith("._")
                or query not in member_path.name.casefold()
            ):
                continue
            try:
                data = archive.read(entry)
            except ZIP_READ_ERRORS as exc:
                report(f"{entry.filename}: {exc}")
                continue
            yield entry.filename, data


def _frames(
    source: str, data: bytes, report: Callable[[str], None]
) -> Iterator[tuple[str, bytes]]:
    """Find independent cards so an invalid card cannot stop the rest."""
    data = data.removeprefix(codecs.BOM_UTF8)
    start = None
    number = 0
    for boundary in CARD_BOUNDARY.finditer(data):
        if boundary[1].upper() == b"BEGIN":
            if start is not None:
                report(f"{source} (card {number}): missing END:VCARD")
            number += 1
            start = boundary.start()
        elif start is None:
            report(f"{source}: END:VCARD without a matching BEGIN:VCARD")
        else:
            yield f"{source} (card {number})", data[start : boundary.end()]
            start = None
    if start is not None:
        report(f"{source} (card {number}): missing END:VCARD")
    elif number == 0:
        report(f"{source}: no BEGIN:VCARD found")


def _read_cards(
    path: Path, query: str, report: Callable[[str], None]
) -> Iterator[tuple[str, str, str]]:
    """Yield source name, card reference, and UTF-8 text for each complete card."""
    try:
        for source, data in _sources(path, query, report):
            for reference, frame in _frames(source, data, report):
                try:
                    raw = frame.decode("utf-8")
                except UnicodeDecodeError as exc:
                    report(f"{reference}: invalid UTF-8 at byte {exc.start + 1}")
                    continue
                yield source, reference, raw
    except ZIP_READ_ERRORS as exc:
        report(f"{path}: {exc}")


def _parse_card(
    raw: str, reference: str, report: Callable[[str], None]
) -> base.Component | None:
    """Parse one card and report failures without printing its properties."""
    try:
        card = vobject.readOne(io.StringIO(raw, newline=None), allowQP=True)
    except (
        base.VObjectError,
        ValueError,
        LookupError,
        TypeError,
        StopIteration,
    ) as exc:
        location = getattr(exc, "lineNumber", None)
        line = f" at line {location}" if location else ""
        report(f"{reference}: vCard parsing failed{line} ({type(exc).__name__})")
        return None
    if any(isinstance(child, base.Component) for child in card.getChildren()):
        report(f"{reference}: unexpected nested component")
        return None
    return card


def _value_text(value: object, separator: str = ", ") -> str:
    """Format structured fields and suppress binary values."""
    if isinstance(value, bytes):
        return f"Embedded data ({len(value):,} bytes)"
    if isinstance(value, vcard.Name):
        parts = (
            value.prefix,
            value.given,
            value.additional,
            value.family,
            value.suffix,
        )
        return " ".join(filter(None, (_value_text(part, " ") for part in parts)))
    if isinstance(value, vcard.Address):
        locality = " ".join(
            filter(None, (_value_text(part) for part in (value.region, value.code)))
        )
        city_line = ", ".join(filter(None, (_value_text(value.city), locality)))
        lines = (value.box, value.extended, value.street, city_line, value.country)
        return "\n".join(filter(None, (_value_text(part, "\n") for part in lines)))
    if isinstance(value, (list, tuple)):
        return separator.join(filter(None, (_value_text(part) for part in value)))
    return str(value) if value is not None else ""


def _display_name(card: base.Component, source: str) -> str:
    """Use the first available name, organization, or filename."""
    for field in ("fn", "n", "org"):
        for line in card.contents.get(field, []):
            name = _value_text(line.value, " / ").strip()
            if name:
                return name
    return PurePosixPath(source).stem


def _group_labels(card: base.Component) -> dict[str, str]:
    """Collect the labels Apple attaches to grouped contact properties."""
    labels = {}
    for line in card.contents.get("x-ablabel", []):
        if line.group and line.value:
            label = _value_text(line.value)
            if label.startswith("_$!<") and label.endswith(">!$_"):
                label = label[4:-4]
            labels[line.group.casefold()] = label
    return labels


def _field_label(line: base.ContentLine, title: str, labels: dict[str, str]) -> str:
    """Describe the type and preference of a contact field."""
    types = line.params.get("TYPE", []) + line.singletonparams
    custom = labels.get((line.group or "").casefold())
    qualifiers = (
        [custom] if custom else [item for item in types if item.upper() != "PREF"]
    )
    pref = ", ".join(line.params.get("PREF", []))
    if pref or any(item.upper() == "PREF" for item in types):
        qualifiers.append(
            f"preferred ({pref})" if pref and pref != "1" else "preferred"
        )
    if qualifiers:
        return f"{title} ({', '.join(qualifiers)})"
    return title


def _photo_text(line: base.ContentLine) -> str:
    """Describe a photo without printing its contents or retrieving a URL."""
    if isinstance(line.value, bytes):
        return f"Embedded photo ({len(line.value):,} bytes)"
    value = str(line.value).casefold()
    if value.startswith("data:") or "ENCODING" in line.params:
        return "Embedded photo"
    if value.startswith(("http://", "https://")) or any(
        item.upper() == "URI" for item in line.params.get("VALUE", [])
    ):
        return "Photo reference"
    return "Photo property present"


def _text(value: str, style: str = "") -> Text:
    """Render literal text while removing nonprinting terminal controls."""
    return Text(TERMINAL_CONTROLS.sub("", value), style=style)


def _technical_fields(card: base.Component) -> Iterator[tuple[str, str]]:
    """Yield additional properties and parameters of already displayed fields."""
    for line in card.getChildren():
        if not isinstance(line, base.ContentLine):
            continue
        key = f"{line.group}.{line.name}" if line.group else line.name
        params = [f"{name}={','.join(values)}" for name, values in line.params.items()]
        params.extend(line.singletonparams)
        if line.name.lower() in CONTACT_FIELDS:
            if line.group or params:
                yield key, "; ".join(params)
        else:
            yield ";".join([key, *params]), _value_text(line.value)


def _show_contact(
    console: Console, card: base.Component, name: str, reference: str, verbose: bool
) -> None:
    """Render one contact's fields and optional vCard metadata."""
    console.print(_text(name, "bold cyan"))
    console.print(_text(reference, "dim"))
    fields = Table.grid(padding=(0, 2, 0, 0))
    fields.add_column(style="bold", max_width=36)
    fields.add_column()
    labels = _group_labels(card)

    for field, title in CONTACT_FIELDS.items():
        for line in card.contents.get(field, []):
            value = (
                _photo_text(line)
                if field == "photo"
                else _value_text(line.value, " / " if field == "org" else ", ")
            )
            if value:
                fields.add_row(_text(_field_label(line, title, labels)), _text(value))
    if fields.row_count:
        console.print(fields)

    if verbose:
        technical = Table.grid(padding=(0, 2, 0, 0))
        technical.add_column(style="bold", max_width=36)
        technical.add_column()
        for key, value in _technical_fields(card):
            technical.add_row(_text(key), _text(value))
        if technical.row_count:
            console.print("vCard fields", style="dim")
            console.print(technical)
    console.print()


def _show_listing(console: Console, names: list[tuple[str, str]]) -> None:
    """Sort contact names and render their source references."""
    listing = Table(box=None)
    listing.add_column("Contact", style="bold")
    listing.add_column("Source")
    for name, reference in sorted(
        names, key=lambda entry: (entry[0].casefold(), entry[1])
    ):
        listing.add_row(_text(name), _text(reference))
    console.print(listing)


def _argument_parser() -> argparse.ArgumentParser:
    """Create the command-line parser."""
    parser = argparse.ArgumentParser(
        description="Browse vCard contacts in a ZIP archive or VCF file."
    )
    parser.add_argument("query", nargs="?", help="literal substring of a VCF filename")
    parser.add_argument(
        "--path", type=Path, help="source ZIP or VCF (default: VCARD_DEFAULT_PATH)"
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--list", action="store_true", help="list matching contacts by name"
    )
    mode.add_argument("--all", action="store_true", help="show contact details")
    parser.add_argument(
        "--raw", action="store_true", help="print original text, including photos"
    )
    parser.add_argument(
        "--verbose-fields", action="store_true", help="include technical fields"
    )
    return parser


def _source_path(explicit_path: Path | None, parser: argparse.ArgumentParser) -> Path:
    """Resolve the configured source and validate its extension."""
    configured_path = os.environ.get("VCARD_DEFAULT_PATH")
    path = explicit_path or (Path(configured_path) if configured_path else None)
    if path is None:
        parser.error("use --path or set VCARD_DEFAULT_PATH")
    try:
        path = path.expanduser()
    except RuntimeError as exc:
        parser.error(str(exc))
    if path.suffix.casefold() not in {".zip", ".vcf"}:
        parser.error("the source path must end in .zip or .vcf")
    return path


def main(argv: list[str] | None = None) -> int:
    """Run the viewer and return its exit status."""
    parser = _argument_parser()
    args = parser.parse_args(argv)
    if args.list and args.raw:
        parser.error("--list and --raw cannot be used together")
    path = _source_path(args.path, parser)
    list_only = args.list or not (
        args.query is not None
        or args.all
        or args.raw
        or args.verbose_fields
        or (args.path is not None and path.suffix.casefold() == ".vcf")
    )
    console, stderr = Console(), Console(stderr=True)
    names: list[tuple[str, str]] = []
    shown = False
    failed = False
    needs_newline = False

    def report(message: str) -> None:
        nonlocal failed
        failed = True
        stderr.print(_text(f"Error: {message}"))

    for source, reference, raw in _read_cards(
        path, (args.query or "").casefold(), report
    ):
        if args.raw:
            if needs_newline:
                sys.stdout.write("\n")
            sys.stdout.write(raw)
            needs_newline = not raw.endswith(("\r", "\n"))
        else:
            card = _parse_card(raw, reference, report)
            if card is None:
                continue
            name = _display_name(card, source)
            if list_only:
                names.append((name, reference))
            else:
                _show_contact(console, card, name, reference, args.verbose_fields)
        shown = True

    if names:
        _show_listing(console, names)
    if not shown and not failed:
        report("no matching vCards")
    return int(failed)


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(encoding="utf-8", newline="")
    sys.exit(main())
