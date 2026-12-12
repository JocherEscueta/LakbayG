"""Validate the LakbayG intent-classification dataset.

Expected location inside the repository:
    ai/scripts/validate_dataset.py
    ai/dataset/intents.csv

Run from the repository root:
    python ai/scripts/validate_dataset.py
"""

from __future__ import annotations

import csv
import re
import sys
from collections import Counter
from pathlib import Path

DATASET_PATH = Path(__file__).resolve().parents[1] / "dataset" / "intents.csv"

EXPECTED_COLUMNS = ["text", "label", "language"]
VALID_LABELS = {
    "pnp_clearance",
    "nbi_clearance",
    "clearance_unspecified",
    "birth_record",
    "psa_referral",
    "other_referral",
}
VALID_LANGUAGES = {"en", "fil", "tl"}


def normalize_text(value: str) -> str:
    """Normalize whitespace and casing for duplicate detection."""
    return re.sub(r"\s+", " ", value).strip().casefold()


def fail(message: str) -> None:
    print(f"ERROR: {message}", file=sys.stderr)
    raise SystemExit(1)


def main() -> None:
    if not DATASET_PATH.is_file():
        fail(
            f"Dataset not found: {DATASET_PATH}\n"
            "Place intents.csv inside ai/dataset/ in your repository."
        )

    try:
        with DATASET_PATH.open("r", encoding="utf-8-sig", newline="") as file:
            reader = csv.DictReader(file)

            if reader.fieldnames != EXPECTED_COLUMNS:
                fail(
                    "Unexpected CSV columns.\n"
                    f"Expected: {', '.join(EXPECTED_COLUMNS)}\n"
                    f"Found: {reader.fieldnames}"
                )

            rows = []
            for row in reader:
                # DictReader stores extra comma-separated values under key None.
                if None in row:
                    fail(
                        f"Malformed row near CSV line {reader.line_num}: "
                        "it contains more fields than the header. "
                        "Quote text fields that contain commas."
                    )
                rows.append(row)

    except UnicodeDecodeError:
        fail("The CSV is not valid UTF-8. Save intents.csv using UTF-8 encoding.")
    except csv.Error as error:
        fail(f"Could not parse the CSV: {error}")

    if not rows:
        fail("The dataset is empty.")

    label_counts: Counter[str] = Counter()
    language_counts: Counter[str] = Counter()
    label_language_counts: Counter[tuple[str, str]] = Counter()
    seen_texts: dict[str, int] = {}
    errors: list[str] = []

    for row_number, row in enumerate(rows, start=2):
        text = (row.get("text") or "").strip()
        label = (row.get("label") or "").strip()
        language = (row.get("language") or "").strip()

        if not text:
            errors.append(f"CSV row {row_number}: text is empty")
            continue

        if label not in VALID_LABELS:
            errors.append(
                f"CSV row {row_number}: invalid label {label!r}; "
                f"allowed labels are {sorted(VALID_LABELS)}"
            )
            continue

        if language not in VALID_LANGUAGES:
            errors.append(
                f"CSV row {row_number}: invalid language {language!r}; "
                f"allowed languages are {sorted(VALID_LANGUAGES)}"
            )
            continue

        normalized = normalize_text(text)
        if normalized in seen_texts:
            errors.append(
                f"CSV row {row_number}: duplicate text also found at "
                f"CSV row {seen_texts[normalized]}: {text!r}"
            )
        else:
            seen_texts[normalized] = row_number

        label_counts[label] += 1
        language_counts[language] += 1
        label_language_counts[(label, language)] += 1

    missing_labels = VALID_LABELS - set(label_counts)
    missing_languages = VALID_LANGUAGES - set(language_counts)

    if missing_labels:
        errors.append(f"Missing labels: {', '.join(sorted(missing_labels))}")
    if missing_languages:
        errors.append(
            f"Missing language codes: {', '.join(sorted(missing_languages))}"
        )

    if errors:
        print("DATASET VALIDATION FAILED")
        print("------------------------")
        for error in errors:
            print(f"- {error}")
        print(f"\nFound {len(errors)} issue(s) in {len(rows)} data row(s).")
        raise SystemExit(1)

    print("DATASET VALIDATION PASSED")
    print("-------------------------")
    print(f"Dataset: {DATASET_PATH}")
    print(f"Total examples: {len(rows)}")

    print("\nExamples per category:")
    for label in sorted(VALID_LABELS):
        print(f"  {label}: {label_counts[label]}")

    print("\nExamples per language:")
    for language in sorted(VALID_LANGUAGES):
        print(f"  {language}: {language_counts[language]}")

    print("\nCategory/language distribution:")
    print(f"  {'LABEL':<24} {'en':>6} {'fil':>6} {'tl':>6} {'total':>7}")
    for label in sorted(VALID_LABELS):
        counts = [label_language_counts[(label, lang)] for lang in ("en", "fil", "tl")]
        print(
            f"  {label:<24} {counts[0]:>6} {counts[1]:>6} "
            f"{counts[2]:>6} {sum(counts):>7}"
        )

    # Balance is reported as a warning rather than a failure so the dataset
    # can grow without requiring every class to have exactly the same size.
    if len(set(label_counts.values())) > 1:
        print("\nWARNING: Category counts are not balanced.")
    if any(
        len({label_language_counts[(label, lang)] for lang in VALID_LANGUAGES}) > 1
        for label in VALID_LABELS
    ):
        print("WARNING: At least one category has an uneven language distribution.")

    print("\nNo empty fields, invalid labels/languages, or duplicate texts found.")


if __name__ == "__main__":
    main()
