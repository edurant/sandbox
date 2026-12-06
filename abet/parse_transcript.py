#!/usr/bin/env python3

"""Extract course records from a UPRM transcript evaluation PDF to Excel."""

import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path
from statistics import median
from typing import Any, TypedDict, TypeVar, cast

import pandas as pd
import pdfplumber


class Word(TypedDict):
    """Data associated with a word's position on a page."""

    text: str
    x0: float
    x1: float
    top: float
    doctop: float
    bottom: float
    upright: bool
    height: float
    width: float
    direction: str


class PrefixMetadata(TypedDict):
    """Data associated with a course prefix."""

    description: str
    abet_category: str


type PrefixRules = dict[str, PrefixMetadata]
type TitleRules = dict[str, str]
type ColumnGeometry = dict[str, dict[str, Any]]


class CourseCatalog(TypedDict):
    """Data associated with prefix and course number lookup."""

    prefixes: PrefixRules
    titles: TitleRules


DEFAULT_PDF = "Transcript 02.pdf"
DEFAULT_OUT = "Transcript 02.xlsx"
DEFAULT_CATALOG = Path(__file__).with_name("course_catalog_uprm.json")

# Fallback geometry derived from Transcript 02. Normally the parser detects
# column positions dynamically from the repeated table headers in each PDF.
DEFAULT_HALVES = {
    "L": {
        "xmin": 45,
        "xmax": 300,
        "cols": {
            "course": (45, 95),
            "prereq": (95, 155),
            "crs": (155, 185),
            "grade": (185, 225),
            "hp": (225, 255),
            "session": (255, 300),
        },
    },
    "R": {
        "xmin": 315,
        "xmax": 560,
        "cols": {
            "course": (315, 365),
            "prereq": (365, 425),
            "crs": (425, 455),
            "grade": (455, 490),
            "hp": (490, 515),
            "session": (515, 560),
        },
    },
}

# Words that clearly aren't course records.
IGNORE_COURSE_TEXT = {
    "Course",
    "Subtotal",
    "Transcript",
    "Name:",
    "Student",
    "Num.:",
    "LEGEND",
}

# A normal UPRM course code looks approximately like:
# MATE3171, ICOM5047, INEL4301, EDFU3007, etc.
COURSE_RE = re.compile(r"^[A-Z]{3,5}\s*\d{4}$")

YEAR_NUMBERS = {
    "FIRST": 1,
    "SECOND": 2,
    "THIRD": 3,
    "FOURTH": 4,
    "FIFTH": 5,
}


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Extract course records from a UPRM transcript PDF to Excel."
    )
    parser.add_argument(
        "input",
        nargs="?",
        default=DEFAULT_PDF,
        help=f"input PDF filename (default: {DEFAULT_PDF!r})",
    )
    parser.add_argument(
        "--catalog",
        type=Path,
        default=DEFAULT_CATALOG,
        help=("course catalog JSON file " f"(default: {str(DEFAULT_CATALOG)!r})"),
    )
    return parser.parse_args()


def normalize_course_code(course: str) -> str:
    """Return a normalized uppercase course code with whitespace removed."""
    return re.sub(r"\s+", "", str(course)).upper()


def load_course_catalog(path: str | Path) -> CourseCatalog:
    """Load course-prefix metadata and course titles from a JSON file."""
    with Path(path).open(encoding="utf-8") as file:
        catalog: CourseCatalog = json.load(file)

    if "prefixes" not in catalog or "titles" not in catalog:
        raise ValueError(
            "Course catalog JSON must contain 'prefixes' and 'titles' objects."
        )

    catalog["prefixes"] = {
        key.upper(): value for key, value in catalog["prefixes"].items()
    }
    catalog["titles"] = {
        normalize_course_code(key): value for key, value in catalog["titles"].items()
    }
    return catalog


def course_prefix(course: str) -> str:
    """Return the alphabetic prefix from a normalized course code."""
    match = re.match(r"^([A-Z]+)", normalize_course_code(course))
    return match.group(1) if match else ""


def classify_abet_category(course: str, prefix_rules: PrefixRules) -> str:
    """Return E, M, or O for a course, warning when no prefix rule exists."""
    # TODO: Implement exceptions. ICOM4075 and ININ4010 are M, not E as implied by prefix.
    course = normalize_course_code(course)
    prefix = course_prefix(course)
    rule = prefix_rules.get(prefix)
    if rule is not None:
        return rule["abet_category"]

    print(
        f"WARNING: Unknown course prefix for {course}; assigning ABET category O (other).",
        file=sys.stderr,
    )
    return "O"


def wildcard_course_title(course: str, title_rules: TitleRules) -> str | None:
    """Return a title matching an X-wildcard course rule, if one exists."""
    course = normalize_course_code(course)
    for pattern, title in title_rules.items():
        if "X" not in pattern:
            continue
        regex = "^" + re.escape(pattern).replace("X", r"\d") + "$"
        if re.match(regex, course):
            return title
    return None


def course_title(
    course: str, prefix_rules: PrefixRules, title_rules: TitleRules
) -> str:
    """Return a course title or a descriptive unknown-course placeholder."""
    course = normalize_course_code(course)
    title = title_rules.get(course)
    if title is not None:
        return title

    title = wildcard_course_title(course, title_rules)
    if title is not None:
        return title

    prefix = course_prefix(course)
    rule = prefix_rules.get(prefix)
    if rule is not None:
        description = f"Unknown {rule['description']} course"
    else:
        description = "Unknown course"

    print(
        f"WARNING: Unknown course {course}; using title {description!r}.",
        file=sys.stderr,
    )
    return description


def infer_output_path(input_path: str | Path) -> Path:
    """Infer an XLSX output path from an input path."""
    input_path = Path(input_path)
    if input_path.suffix.lower() == ".pdf":
        return input_path.with_suffix(".xlsx")
    return Path(f"{input_path}.xlsx")


def join_words(words: list[Word]) -> str:
    """Join words while preserving rough line structure."""
    if not words:
        return ""

    words = sorted(words, key=lambda w: (w["top"], w["x0"]))

    lines = []
    current = []
    current_y = None

    for word in words:
        if current_y is None or abs(word["top"] - current_y) <= 2.5:
            current.append(word)
            if current_y is None:
                current_y = word["top"]
        else:
            lines.append(" ".join(item["text"] for item in current))
            current = [word]
            current_y = word["top"]

    if current:
        lines.append(" ".join(item["text"] for item in current))

    return "\n".join(lines)


def word_center_x(word: Word) -> float:
    """Return the horizontal center of a pdfplumber word."""
    return (word["x0"] + word["x1"]) / 2


def header_field(text: str) -> str | None:
    """Return the logical table field represented by a header word."""
    normalized = text.strip().upper()
    mapping = {
        "COURSE": "course",
        "PRE-REQ": "prereq",
        "CO-REQ": "prereq",
        "CRS": "crs",
        "GRADE": "grade",
        "HP": "hp",
        "SESSION": "session",
    }
    return mapping.get(normalized)


def column_ranges_from_centers(
    centers: dict[str, float],
) -> dict[str, tuple[float, float]]:
    """Convert ordered column centers to non-overlapping x ranges."""
    fields = ["course", "prereq", "crs", "grade", "hp", "session"]
    values = [centers[field] for field in fields]

    if any(right <= left for left, right in zip(values, values[1:])):
        raise ValueError(f"Header centers are not strictly increasing: {centers}")

    boundaries = [(left + right) / 2 for left, right in zip(values, values[1:])]

    # Extrapolate the two outside edges by half of the adjacent center spacing.
    left_edge = values[0] - (values[1] - values[0]) / 2
    right_edge = values[-1] + (values[-1] - values[-2]) / 2
    edges = [left_edge, *boundaries, right_edge]

    return {
        field: (edges[index], edges[index + 1]) for index, field in enumerate(fields)
    }


def detect_column_geometry(
    page_word_sets: list[tuple[int | float, list[Word]]],
) -> ColumnGeometry:
    """Infer transcript column geometry from repeated table header words.

    ``page_word_sets`` contains ``(page_width, words)`` pairs. Header positions
    are combined across the document, which is useful for PDFs produced with
    spreadsheet-style "fit to one page wide" scaling: the absolute x values may
    differ from one transcript to another, but are normally constant throughout
    a single document.
    """
    fields = ["course", "prereq", "crs", "grade", "hp", "session"]
    samples: ColumnGeometry = {
        side: {field: [] for field in fields} for side in ("L", "R")
    }

    for page_width, words in page_word_sets:
        midpoint = page_width / 2
        for word in words:
            field = header_field(word["text"])
            if field is None:
                continue

            center = word_center_x(word)
            side = "L" if center < midpoint else "R"
            samples[side][field].append(center)

    geometry = {}
    for side in ("L", "R"):
        missing = [field for field in fields if not samples[side][field]]
        if missing:
            print(
                "WARNING: Could not infer all column positions for "
                f"the {side} side; missing {', '.join(missing)}. "
                "Using fallback Transcript 02 geometry for that side.",
                file=sys.stderr,
            )
            geometry[side] = DEFAULT_HALVES[side]
            continue

        centers: dict[str, float] = {
            field: median(samples[side][field]) for field in fields
        }

        try:
            cols = column_ranges_from_centers(centers)
        except ValueError as error:
            print(
                f"WARNING: {error}. Using fallback Transcript 02 geometry "
                f"for the {side} side.",
                file=sys.stderr,
            )
            geometry[side] = DEFAULT_HALVES[side]
            continue

        geometry[side] = {
            "xmin": cols["course"][0],
            "xmax": cols["session"][1],
            "cols": cols,
        }

    return geometry


def print_column_geometry(geometry: ColumnGeometry) -> None:
    """Print detected x ranges for transparency and troubleshooting."""
    for side in ("L", "R"):
        ranges = ", ".join(
            f"{field}={xmin:.1f}:{xmax:.1f}"
            for field, (xmin, xmax) in geometry[side]["cols"].items()
        )
        print(f"Detected {side} column geometry: {ranges}")


def detect_course_anchors(
    words: list[Word], side: str, geometry: ColumnGeometry
) -> list[dict[str, Any]]:
    """
    Find course codes from words in the course column.

    Handles either ICOM5047 or a split code such as ICOM 5318.
    """
    xmin, xmax = geometry[side]["cols"]["course"]

    # Use each word's center, not its left edge, when assigning it to a
    # column. Wide prerequisite text can begin to the left of its own column
    # boundary; using x0 can therefore contaminate the Course column and make
    # otherwise valid course-code lines fail COURSE_RE.
    course_words = [word for word in words if xmin <= word_center_x(word) < xmax]
    course_words.sort(key=lambda word: (word["top"], word["x0"]))

    # Group words on approximately the same text line.
    line_groups: list[Any] = []

    for word in course_words:
        matched = False

        for group in line_groups:
            if abs(group[0]["top"] - word["top"]) <= 2.5:
                group.append(word)
                matched = True
                break

        if not matched:
            line_groups.append([word])

    anchors = []

    for group in line_groups:
        group.sort(key=lambda word: word["x0"])
        text = " ".join(word["text"] for word in group).strip()
        compact = re.sub(r"\s+", "", text)

        if text in IGNORE_COURSE_TEXT:
            continue

        if COURSE_RE.match(compact):
            anchors.append(
                {
                    "course": compact,
                    "top": sum(word["top"] for word in group) / len(group),
                    "words": group,
                }
            )

    return sorted(anchors, key=lambda anchor: anchor["top"])


def year_sections(words: list[Word]) -> list[tuple[float, int]]:
    """Find year labels and return ``[(top, year_number), ...]``."""
    labels: list[tuple[float, int]] = []

    for word in words:
        text = word["text"].upper()
        if text in YEAR_NUMBERS:
            labels.append((word["top"], YEAR_NUMBERS[text]))

    return sorted(labels)


def year_for_y(
    y: int, sections: list[tuple[float, int]], initial_year: int | None = None
) -> int | None:
    """Return the numeric curriculum year applying at vertical coordinate y."""
    current = initial_year

    for top, year_number in sections:
        if y >= top:
            current = year_number
        else:
            break

    return current


def parse_side(
    words: list[Word],
    side: str,
    page_no: int,
    sections: list[tuple[float, int]],
    geometry: ColumnGeometry,
    initial_year: int | None = None,
) -> list[dict[str, int | str]]:
    """Parse course records from one side of one PDF page."""
    anchors = detect_course_anchors(words, side, geometry)
    records = []

    for i, anchor in enumerate(anchors):
        y = anchor["top"]

        prev_y = anchors[i - 1]["top"] if i else None
        next_y = anchors[i + 1]["top"] if i + 1 < len(anchors) else None

        # 1. Non-overlapping row boundaries. These are useful for fields such
        # as Session, where text may appear on more than one line (e.g.
        # "Summer" and "21"), but should still belong to exactly one record.
        if prev_y is None:
            row_top = y - 12
        else:
            row_top = (prev_y + y) / 2

        if next_y is None:
            row_bottom = y + 12
        else:
            row_bottom = (y + next_y) / 2

        # 2. Broad prerequisite region. Prerequisite text can span several
        # lines above and below the principal course row.
        prereq_top = row_top - 6
        prereq_bottom = row_bottom + 6

        # 3. Tight region for Credits, Grade, and HP. These fields are close
        # to the course baseline, so a tight window avoids adjacent rows.
        tight_top = y - 3.5
        tight_bottom = y + 3.5
        record = {
            "Year": year_for_y(y, sections, initial_year),
            "Course": anchor["course"],
            "Pre/Co-Req": "",
            "Credits": "",
            "Grade": "",
            "HP": "",
            "Session": "",
            "Page": page_no,
            "Side": side,
        }

        for field, (xmin, xmax) in geometry[side]["cols"].items():
            if field == "course":
                continue

            if field == "prereq":
                top_bound = prereq_top
                bottom_bound = prereq_bottom
            elif field == "session":
                # Session can span multiple lines, but should not overlap
                # adjacent course records.
                top_bound = row_top
                bottom_bound = row_bottom
            else:
                # Credits, Grade, and HP should lie very close to the
                # principal course row.
                top_bound = tight_top
                bottom_bound = tight_bottom

            field_words = [
                word
                for word in words
                if xmin <= word_center_x(word) < xmax
                and top_bound <= word["top"] < bottom_bound
            ]

            text = join_words(field_words)

            if field == "prereq":
                record["Pre/Co-Req"] = text
            elif field == "crs":
                record["Credits"] = text.replace("\n", " ")
            elif field == "grade":
                record["Grade"] = text.replace("\n", " ")
            elif field == "hp":
                record["HP"] = text.replace("\n", " ")
            elif field == "session":
                record["Session"] = text.replace("\n", " ")

        records.append(record)

    return records


def approximate_session_start(session: Any) -> datetime:
    """Return an approximate term start date derived from a Session string.

    UPRM identifies regular terms by the academic year in which the academic
    year begins. Thus ``1st 19`` maps to August 2019, while ``2nd 19`` maps to
    January 2020. Summer terms use the calendar year directly. Unrecognized
    values map to 1900-01-01 so they sort first and are conspicuous.
    """
    fallback = datetime(1900, 1, 1)

    if not isinstance(session, str):
        return fallback

    text = session.strip()
    year_match = re.search(r"(?<!\d)(\d{2})(?!\d)", text)
    if year_match is None:
        return fallback

    short_year = int(year_match.group(1))

    # Check Summer first so values such as ``2nd 23 Summer`` are treated as
    # summer 2023 rather than as the second regular semester.
    if re.search(r"\bsummer\b", text, flags=re.IGNORECASE):
        return datetime(2000 + short_year, 5, 1)

    # The PDFs also contain Spanish ordinal abbreviations (1er, 2do), so
    # accept those as equivalents of 1st and 2nd.
    if re.search(r"\b1(?:st|er|ro)\b", text, flags=re.IGNORECASE):
        return datetime(2000 + short_year, 8, 1)

    if re.search(r"\b2(?:nd|do)\b", text, flags=re.IGNORECASE):
        return datetime(2001 + short_year, 1, 1)

    return fallback


T = TypeVar("T")


def numeric_if_possible(value: T) -> T | float | int:
    """Convert a numeric-looking string to int or float; otherwise return it."""
    if not isinstance(value, str):
        return value

    text = value.strip()
    if not text:
        return value

    try:
        number = float(text)
    except ValueError:
        return value

    if number.is_integer():
        return int(number)
    return number


def credits_value(value: str) -> str | float | int:
    """Normalize a Credits value, treating ``-`` as zero credits."""
    if value.strip() == "-":
        return 0
    return numeric_if_possible(value)


def extract_records(input_path: str | Path) -> list[dict[str, int | str]]:
    """Extract all course records from a transcript PDF."""
    all_records = []
    current_year = None

    with pdfplumber.open(input_path) as pdf:
        page_data = []
        for page_no, page in enumerate(pdf.pages, 1):
            words = cast(
                list[Word],
                page.extract_words(
                    x_tolerance=1, y_tolerance=2, keep_blank_chars=False
                ),
            )
            page_data.append((page_no, page.width, words))

        geometry = detect_column_geometry(
            [(page_width, words) for _, page_width, words in page_data]
        )
        print_column_geometry(geometry)

        for page_no, _, words in page_data:
            sections = year_sections(words)

            for side in ("L", "R"):
                records = parse_side(
                    words=words,
                    side=side,
                    page_no=page_no,
                    sections=sections,
                    geometry=geometry,
                    initial_year=current_year,
                )
                all_records.extend(records)

            if sections:
                current_year = sections[-1][1]

    return all_records


def column_position(dataframe: pd.DataFrame, column: str) -> int:
    """Return the position of a uniquely named DataFrame column."""
    return cast(int, dataframe.columns.get_loc(column))


def build_dataframe(
    records: list[dict[str, int | str]], catalog: CourseCatalog
) -> pd.DataFrame:
    """Build and normalize the output DataFrame."""
    dataframe = pd.DataFrame(records)

    # Remove obvious false detections if any slipped through.
    dataframe = dataframe[
        dataframe["Course"].str.match(r"^[A-Z]{3,5}\d{4}$", na=False)
    ].copy()

    dataframe["Credits"] = dataframe["Credits"].map(credits_value)
    dataframe["HP"] = dataframe["HP"].map(numeric_if_possible)

    dataframe.insert(
        column_position(dataframe, "Session") + 1,
        "Approx. Term Start",
        dataframe["Session"].map(approximate_session_start),
    )

    prefix_rules = catalog["prefixes"]
    title_rules = catalog["titles"]
    dataframe.insert(
        column_position(dataframe, "Course") + 1,
        "Course Title",
        dataframe["Course"].map(
            lambda course: course_title(course, prefix_rules, title_rules)
        ),
    )
    dataframe.insert(
        column_position(dataframe, "Course Title") + 1,
        "ABET Category",
        dataframe["Course"].map(
            lambda course: classify_abet_category(course, prefix_rules)
        ),
    )

    # Preserve source order so a user can easily restore it after sorting.
    dataframe.insert(0, "Original Row", range(1, len(dataframe) + 1))

    return dataframe


def write_excel(dataframe: pd.DataFrame, output_path: str | Path) -> None:
    """Write the DataFrame to XLSX and freeze the header row."""
    with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
        dataframe.to_excel(writer, index=False)
        worksheet = writer.sheets["Sheet1"]
        worksheet.freeze_panes = "A2"

        term_start_col = column_position(dataframe, "Approx. Term Start") + 1
        for row in range(2, len(dataframe) + 2):
            worksheet.cell(row=row, column=term_start_col).number_format = "m/d/yyyy"


def main() -> None:
    """Run the transcript-to-Excel converter."""
    args = parse_args()
    input_path = Path(args.input)
    output_path = infer_output_path(input_path)

    # Preserve the historical default output name explicitly.
    if args.input == DEFAULT_PDF:
        output_path = Path(DEFAULT_OUT)

    if output_path.exists():
        raise FileExistsError(
            f"Refusing to overwrite existing output file: {output_path}"
        )

    catalog = load_course_catalog(args.catalog)
    records = extract_records(input_path)
    dataframe = build_dataframe(records, catalog)
    write_excel(dataframe, output_path)

    print(dataframe.to_string(index=False))
    print()
    print(f"Wrote {len(dataframe)} records to {output_path}")


if __name__ == "__main__":
    main()
