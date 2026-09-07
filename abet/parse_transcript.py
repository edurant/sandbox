#!/usr/bin/env python3

# TODO: For safety, we should fail fast if the OUT xlsx already exists instead of overwriting it.

import re

import pandas as pd
import pdfplumber

PDF = "Transcript 02.pdf"
OUT = "Transcript 02.xlsx"

# Geometry derived from this transcript format.
HALVES = {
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


def column_for_x(side, x):
    for name, (xmin, xmax) in HALVES[side]["cols"].items():
        if xmin <= x < xmax:
            return name
    return None


def join_words(words):
    """Join words preserving rough line structure."""
    if not words:
        return ""

    words = sorted(words, key=lambda w: (w["top"], w["x0"]))

    lines = []
    current = []
    current_y = None

    for w in words:
        if current_y is None or abs(w["top"] - current_y) <= 2.5:
            current.append(w)
            if current_y is None:
                current_y = w["top"]
        else:
            lines.append(" ".join(x["text"] for x in current))
            current = [w]
            current_y = w["top"]

    if current:
        lines.append(" ".join(x["text"] for x in current))

    return "\n".join(lines)


def detect_course_anchors(words, side):
    """
    Find course codes from words in the course column.

    Handles either:
        ICOM5047
    or:
        ICOM 5318
    """
    xmin, xmax = HALVES[side]["cols"]["course"]

    course_words = [w for w in words if xmin <= w["x0"] < xmax]
    course_words.sort(key=lambda w: (w["top"], w["x0"]))

    # Group words on approximately the same text line.
    line_groups = []

    for w in course_words:
        matched = False

        for group in line_groups:
            if abs(group[0]["top"] - w["top"]) <= 2.5:
                group.append(w)
                matched = True
                break

        if not matched:
            line_groups.append([w])

    anchors = []

    for group in line_groups:
        group.sort(key=lambda w: w["x0"])
        text = " ".join(w["text"] for w in group).strip()

        compact = re.sub(r"\s+", "", text)

        if text in IGNORE_COURSE_TEXT:
            continue

        if COURSE_RE.match(compact):
            anchors.append(
                {
                    "course": compact,
                    "top": sum(w["top"] for w in group) / len(group),
                    "words": group,
                }
            )

    return sorted(anchors, key=lambda a: a["top"])


def year_sections(words):
    """
    Find labels FIRST YEAR, SECOND YEAR, etc.

    Returns [(top, label), ...]
    """
    labels = []

    year_names = ["FIRST", "SECOND", "THIRD", "FOURTH", "FIFTH"]

    for w in words:
        if w["text"] in year_names:
            labels.append((w["top"], w["text"].title() + " Year"))

    return sorted(labels)


def year_for_y(y, sections):
    current = ""

    for top, label in sections:
        if y >= top:
            current = label
        else:
            break

    return current


def parse_side(words, side, page_no, sections):
    anchors = detect_course_anchors(words, side)

    records = []

    for i, anchor in enumerate(anchors):
        y = anchor["top"]

        prev_y = anchors[i - 1]["top"] if i else None
        next_y = anchors[i + 1]["top"] if i + 1 < len(anchors) else None

        # ------------------------------------------------------------
        # 1. Non-overlapping row boundaries.
        #
        # These are useful for fields such as Session, where text may
        # appear on more than one line (e.g. "Summer" and "21"), but
        # should still belong to exactly one course record.
        # ------------------------------------------------------------
        if prev_y is None:
            row_top = y - 12
        else:
            row_top = (prev_y + y) / 2

        if next_y is None:
            row_bottom = y + 12
        else:
            row_bottom = (y + next_y) / 2

        # ------------------------------------------------------------
        # 2. Broad prerequisite region.
        #
        # Prerequisite text can span several lines above and below the
        # principal course row, so allow it to extend past the normal
        # midpoint boundaries.
        # ------------------------------------------------------------
        prereq_top = row_top - 6
        prereq_bottom = row_bottom + 6

        # ------------------------------------------------------------
        # 3. Tight region for Credits, Grade, and HP.
        #
        # These fields are located very close to the course baseline.
        # A tight window prevents values from nearby tightly spaced
        # rows from being picked up multiple times.
        # ------------------------------------------------------------
        tight_top = y - 3.5
        tight_bottom = y + 3.5

        record = {
            "Year": year_for_y(y, sections),
            "Course": anchor["course"],
            "Pre/Co-Req": "",
            "Credits": "",
            "Grade": "",
            "HP": "",
            "Session": "",
            "Page": page_no,
            "Side": side,
        }

        for field, (xmin, xmax) in HALVES[side]["cols"].items():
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
                w
                for w in words
                if xmin <= w["x0"] < xmax and top_bound <= w["top"] < bottom_bound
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


all_records = []

with pdfplumber.open(PDF) as pdf:
    for page_no, page in enumerate(pdf.pages, 1):

        words = page.extract_words(
            x_tolerance=1,
            y_tolerance=2,
            keep_blank_chars=False,
        )

        sections = year_sections(words)

        for side in ("L", "R"):
            records = parse_side(
                words=words,
                side=side,
                page_no=page_no,
                sections=sections,
            )
            all_records.extend(records)


df = pd.DataFrame(all_records)

# Remove obvious false detections if any slipped through.
df = df[df["Course"].str.match(r"^[A-Z]{3,5}\d{4}$", na=False)].copy()

df.to_excel(OUT, index=False)

print(df.to_string(index=False))
print()
print(f"Wrote {len(df)} records to {OUT}")
