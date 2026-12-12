"""Reproduce the held-out split and export misclassified LakbayG examples.

Run from the repository root:
    python ai/scripts/analyze_errors.py

This script deliberately repeats the split and model settings from train.py so
that the exported examples correspond to the reported evaluation.json metrics.
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

from sklearn.feature_extraction.text import CountVectorizer
from sklearn.model_selection import train_test_split
from sklearn.naive_bayes import MultinomialNB
from sklearn.metrics import accuracy_score, confusion_matrix

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATASET_PATH = PROJECT_ROOT / "ai" / "dataset" / "intents.csv"
OUTPUT_PATH = PROJECT_ROOT / "ai" / "results" / "misclassified_examples.csv"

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
RANDOM_STATE = 42
TEST_SIZE = 0.25
NB_ALPHA = 1.0
NGRAM_RANGE = (1, 2)
TOKEN_PATTERN = r"(?u)\b[a-z0-9]+\b"


def load_dataset() -> tuple[list[int], list[str], list[str], list[str]]:
    if not DATASET_PATH.is_file():
        raise FileNotFoundError(
            f"Dataset not found: {DATASET_PATH}\n"
            "Place intents.csv inside ai/dataset/."
        )

    row_numbers: list[int] = []
    texts: list[str] = []
    labels: list[str] = []
    languages: list[str] = []
    seen: set[str] = set()

    with DATASET_PATH.open("r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        if reader.fieldnames != EXPECTED_COLUMNS:
            raise ValueError(
                f"Expected CSV columns {EXPECTED_COLUMNS}; got {reader.fieldnames}."
            )

        for row_number, row in enumerate(reader, start=2):
            text = (row.get("text") or "").strip()
            label = (row.get("label") or "").strip()
            language = (row.get("language") or "").strip()

            if not text:
                raise ValueError(f"CSV row {row_number}: empty text.")
            if label not in VALID_LABELS:
                raise ValueError(f"CSV row {row_number}: invalid label {label!r}.")
            if language not in VALID_LANGUAGES:
                raise ValueError(f"CSV row {row_number}: invalid language {language!r}.")
            if None in row:
                raise ValueError(
                    f"CSV row {row_number}: extra columns; quote commas in text fields."
                )

            normalized = " ".join(text.casefold().split())
            if normalized in seen:
                raise ValueError(f"CSV row {row_number}: duplicate text {text!r}.")
            seen.add(normalized)

            row_numbers.append(row_number)
            texts.append(text)
            labels.append(label)
            languages.append(language)

    return row_numbers, texts, labels, languages


def main() -> None:
    row_numbers, texts, labels, languages = load_dataset()
    strata = [f"{label}__{language}" for label, language in zip(labels, languages)]

    (
        _train_rows,
        test_rows,
        X_train,
        X_test,
        y_train,
        y_test,
        _language_train,
        language_test,
    ) = train_test_split(
        row_numbers,
        texts,
        labels,
        languages,
        test_size=TEST_SIZE,
        random_state=RANDOM_STATE,
        stratify=strata,
    )

    vectorizer = CountVectorizer(
        lowercase=True,
        strip_accents=None,
        token_pattern=TOKEN_PATTERN,
        ngram_range=NGRAM_RANGE,
    )
    X_train_counts = vectorizer.fit_transform(X_train)
    X_test_counts = vectorizer.transform(X_test)

    model = MultinomialNB(alpha=NB_ALPHA)
    model.fit(X_train_counts, y_train)

    predictions = model.predict(X_test_counts).tolist()
    probabilities = model.predict_proba(X_test_counts)
    labels_in_order = sorted(set(labels))
    matrix = confusion_matrix(y_test, predictions, labels=labels_in_order)
    accuracy = accuracy_score(y_test, predictions)

    errors: list[dict[str, str | int]] = []
    for index, (expected, predicted) in enumerate(zip(y_test, predictions)):
        if expected == predicted:
            continue

        ranked_indices = probabilities[index].argsort()[::-1]
        top_index = int(ranked_indices[0])
        second_index = int(ranked_indices[1])
        errors.append(
            {
                "dataset_csv_row": test_rows[index],
                "language": language_test[index],
                "text": X_test[index],
                "expected_label": expected,
                "predicted_label": predicted,
                "predicted_probability": f"{probabilities[index][top_index]:.6f}",
                "second_choice_label": model.classes_[second_index],
                "second_choice_probability": f"{probabilities[index][second_index]:.6f}",
            }
        )

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "dataset_csv_row",
        "language",
        "text",
        "expected_label",
        "predicted_label",
        "predicted_probability",
        "second_choice_label",
        "second_choice_probability",
    ]
    with OUTPUT_PATH.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(errors)

    print("LAKBAYG ERROR ANALYSIS")
    print("----------------------")
    print(f"Dataset examples: {len(texts)}")
    print(f"Training examples: {len(X_train)}")
    print(f"Test examples: {len(X_test)}")
    print(f"Reproduced accuracy: {accuracy:.4f}")
    print(f"Misclassified examples: {len(errors)}")
    print("\nConfusion matrix (rows=actual, columns=predicted):")
    print(f"Labels: {labels_in_order}")
    for label, row in zip(labels_in_order, matrix.tolist()):
        print(f"{label}: {row}")

    print("\nMisclassified examples:")
    if not errors:
        print("None. All test examples were classified correctly.")
    else:
        for number, item in enumerate(errors, start=1):
            print(f"\n{number}. CSV row {item['dataset_csv_row']} ({item['language']})")
            print(f"   Text:      {item['text']}")
            print(f"   Expected:  {item['expected_label']}")
            print(f"   Predicted: {item['predicted_label']}")
            print(f"   Top probability: {item['predicted_probability']}")
            print(
                f"   Second choice: {item['second_choice_label']} "
                f"({item['second_choice_probability']})"
            )

    print(f"\nCSV saved to: {OUTPUT_PATH}")
    print(
        "Note: Naive Bayes probabilities are model scores, not calibrated "
        "real-world confidence estimates."
    )


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        raise SystemExit(1)
