"""Evaluate a selected LakbayG training dataset against challenge.csv.

Default v1 run:
    python ai/scripts/evaluate_challenge.py

Evaluate v2 without overwriting v1 outputs:
    python ai/scripts/evaluate_challenge.py \
        --dataset ai/dataset/intents_v2.csv --name v2

The model and vocabulary are fitted on the selected training dataset only.
The challenge dataset is used only for prediction and metric calculation.
Because challenge.csv has already guided iterative improvements, treat it as a
development/validation set, not a final untouched test set.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sklearn.feature_extraction.text import CountVectorizer
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    precision_recall_fscore_support,
)
from sklearn.naive_bayes import MultinomialNB


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_TRAIN_DATASET = "ai/dataset/intents.csv"
DEFAULT_CHALLENGE_DATASET = "ai/dataset/challenge.csv"
RESULTS_DIR = PROJECT_ROOT / "ai" / "results"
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
NB_ALPHA = 1.0
NGRAM_RANGE = (1, 2)
TOKEN_PATTERN = r"(?u)\b[a-z0-9]+\b"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Evaluate a LakbayG classifier on challenge.csv."
    )
    parser.add_argument(
        "--dataset",
        default=DEFAULT_TRAIN_DATASET,
        help=(
            "Training CSV path, relative to the repository root or absolute. "
            f"Default: {DEFAULT_TRAIN_DATASET}"
        ),
    )
    parser.add_argument(
        "--challenge-dataset",
        default=DEFAULT_CHALLENGE_DATASET,
        help=(
            "Challenge CSV path, relative to the repository root or absolute. "
            f"Default: {DEFAULT_CHALLENGE_DATASET}"
        ),
    )
    parser.add_argument(
        "--name",
        default="v1",
        help="Run name used to keep result files separate (default: v1).",
    )
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9_-]+", args.name):
        parser.error("--name may contain only letters, numbers, hyphens and underscores.")
    return args


def resolve_path(value: str) -> Path:
    path = Path(value).expanduser()
    return path.resolve() if path.is_absolute() else (PROJECT_ROOT / path).resolve()


def fail(message: str) -> None:
    raise ValueError(message)


def normalize_text(text: str) -> str:
    return " ".join(text.casefold().split())


def load_dataset(
    path: Path, dataset_name: str
) -> tuple[list[str], list[str], list[str]]:
    if not path.is_file():
        fail(
            f"{dataset_name} not found: {path}\n"
            f"Expected location: {path}"
        )

    try:
        with path.open("r", encoding="utf-8-sig", newline="") as file:
            reader = csv.DictReader(file)
            if reader.fieldnames != EXPECTED_COLUMNS:
                fail(
                    f"{dataset_name} has unexpected columns. Expected "
                    f"{EXPECTED_COLUMNS}; found {reader.fieldnames}."
                )
            rows = list(reader)
    except (OSError, UnicodeDecodeError, csv.Error) as error:
        fail(f"Could not read {dataset_name}: {error}")

    if not rows:
        fail(f"{dataset_name} is empty.")

    texts: list[str] = []
    labels: list[str] = []
    languages: list[str] = []
    seen_texts: set[str] = set()

    for row_number, row in enumerate(rows, start=2):
        if None in row:
            fail(
                f"{dataset_name}, CSV row {row_number}: extra fields found. "
                "Quote text containing commas with double quotes."
            )

        text = (row.get("text") or "").strip()
        label = (row.get("label") or "").strip()
        language = (row.get("language") or "").strip()
        if not text:
            fail(f"{dataset_name}, CSV row {row_number}: text is empty.")
        if label not in VALID_LABELS:
            fail(f"{dataset_name}, CSV row {row_number}: invalid label {label!r}.")
        if language not in VALID_LANGUAGES:
            fail(
                f"{dataset_name}, CSV row {row_number}: invalid language {language!r}."
            )

        normalized = normalize_text(text)
        if normalized in seen_texts:
            fail(
                f"{dataset_name}, CSV row {row_number}: duplicate text {text!r}."
            )
        seen_texts.add(normalized)
        texts.append(text)
        labels.append(label)
        languages.append(language)

    missing_labels = VALID_LABELS - set(labels)
    if missing_labels:
        fail(
            f"{dataset_name} is missing categories: "
            f"{', '.join(sorted(missing_labels))}."
        )
    missing_languages = VALID_LANGUAGES - set(languages)
    if missing_languages:
        fail(
            f"{dataset_name} is missing languages: "
            f"{', '.join(sorted(missing_languages))}."
        )
    return texts, labels, languages


def calculate_metrics(
    y_true: list[str], y_pred: list[str], label_order: list[str]
) -> dict[str, float]:
    precision, recall, f1, _ = precision_recall_fscore_support(
        y_true,
        y_pred,
        labels=label_order,
        average="macro",
        zero_division=0,
    )
    return {
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "macro_precision": float(precision),
        "macro_recall": float(recall),
        "macro_f1": float(f1),
    }


def evaluate_by_language(
    y_true: list[str],
    y_pred: list[str],
    languages: list[str],
    label_order: list[str],
) -> dict[str, dict[str, float]]:
    metrics: dict[str, dict[str, float]] = {}
    for language in sorted(VALID_LANGUAGES):
        indices = [i for i, value in enumerate(languages) if value == language]
        if indices:
            metrics[language] = calculate_metrics(
                [y_true[i] for i in indices],
                [y_pred[i] for i in indices],
                label_order,
            )
    return metrics


def main() -> None:
    args = parse_args()
    train_path = resolve_path(args.dataset)
    challenge_path = resolve_path(args.challenge_dataset)
    run_name = args.name
    evaluation_path = RESULTS_DIR / f"challenge_evaluation_{run_name}.json"
    errors_path = RESULTS_DIR / f"challenge_misclassified_examples_{run_name}.csv"

    train_texts, train_labels, _train_languages = load_dataset(
        train_path, "Training dataset"
    )
    challenge_texts, challenge_labels, challenge_languages = load_dataset(
        challenge_path, "Challenge dataset"
    )

    train_text_set = {normalize_text(text) for text in train_texts}
    challenge_text_set = {normalize_text(text) for text in challenge_texts}
    overlap = train_text_set & challenge_text_set
    if overlap:
        examples = sorted(overlap)[:5]
        fail(
            f"Found {len(overlap)} text(s) duplicated between the selected training "
            "dataset and challenge dataset after case/whitespace normalization. "
            f"Examples: {examples}"
        )

    label_order = sorted(VALID_LABELS)
    vectorizer = CountVectorizer(
        lowercase=True,
        strip_accents=None,
        token_pattern=TOKEN_PATTERN,
        ngram_range=NGRAM_RANGE,
    )
    X_train = vectorizer.fit_transform(train_texts)
    X_challenge = vectorizer.transform(challenge_texts)

    model = MultinomialNB(alpha=NB_ALPHA)
    model.fit(X_train, train_labels)
    predictions = model.predict(X_challenge).tolist()
    probabilities = model.predict_proba(X_challenge)

    overall_metrics = calculate_metrics(
        challenge_labels, predictions, label_order
    )
    language_metrics = evaluate_by_language(
        challenge_labels, predictions, challenge_languages, label_order
    )
    report = classification_report(
        challenge_labels,
        predictions,
        labels=label_order,
        target_names=label_order,
        zero_division=0,
        output_dict=True,
    )
    matrix = confusion_matrix(
        challenge_labels, predictions, labels=label_order
    )

    errors: list[dict[str, str | int]] = []
    for index, (expected, predicted) in enumerate(
        zip(challenge_labels, predictions)
    ):
        if expected == predicted:
            continue
        ranked_indices = probabilities[index].argsort()[::-1]
        top_index = int(ranked_indices[0])
        second_index = int(ranked_indices[1])
        errors.append(
            {
                "challenge_csv_row": index + 2,
                "language": challenge_languages[index],
                "text": challenge_texts[index],
                "expected_label": expected,
                "predicted_label": predicted,
                "predicted_probability": f"{probabilities[index][top_index]:.6f}",
                "second_choice_label": str(model.classes_[second_index]),
                "second_choice_probability": (
                    f"{probabilities[index][second_index]:.6f}"
                ),
            }
        )

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    error_fields = [
        "challenge_csv_row",
        "language",
        "text",
        "expected_label",
        "predicted_label",
        "predicted_probability",
        "second_choice_label",
        "second_choice_probability",
    ]
    with errors_path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=error_fields)
        writer.writeheader()
        writer.writerows(errors)

    try:
        train_reference = str(train_path.relative_to(PROJECT_ROOT))
    except ValueError:
        train_reference = str(train_path)
    try:
        challenge_reference = str(challenge_path.relative_to(PROJECT_ROOT))
    except ValueError:
        challenge_reference = str(challenge_path)

    evaluation: dict[str, Any] = {
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "run_name": run_name,
        "algorithm": "Multinomial Naive Bayes",
        "training_dataset": train_reference,
        "training_dataset_type": "synthetic_seed_examples",
        "challenge_dataset": challenge_reference,
        "challenge_dataset_type": "synthetic_independently_authored_examples",
        "training_examples": len(train_texts),
        "challenge_examples": len(challenge_texts),
        "vocabulary_size": len(vectorizer.vocabulary_),
        "vectorizer": {
            "type": "CountVectorizer",
            "ngram_range": list(NGRAM_RANGE),
            "token_pattern": TOKEN_PATTERN,
        },
        "smoothing_alpha": NB_ALPHA,
        "labels_in_order": label_order,
        "overall_metrics": overall_metrics,
        "metrics_by_language": language_metrics,
        "classification_report": report,
        "confusion_matrix": {
            "labels_in_order": label_order,
            "values": matrix.tolist(),
        },
        "misclassified_examples": len(errors),
        "outputs": {
            "evaluation": str(evaluation_path.relative_to(PROJECT_ROOT)),
            "misclassified_examples": str(errors_path.relative_to(PROJECT_ROOT)),
        },
        "limitations": [
            "Both datasets contain synthetic examples rather than real user queries.",
            "The challenge examples were authored separately but are not an independently collected human benchmark.",
            "The challenge set has been used during iterative development and must not be reported as a final untouched test set.",
            "These metrics are not evidence of real-world performance.",
            "Naive Bayes predict_proba values are model scores and are not necessarily calibrated confidence estimates.",
            "The classifier predicts apparent intent only; it does not determine eligibility or verify current government procedures.",
        ],
    }
    evaluation_path.write_text(
        json.dumps(evaluation, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    print("LAKBAYG CHALLENGE EVALUATION")
    print("----------------------------")
    print(f"Run name:           {run_name}")
    print(f"Training dataset:   {train_reference}")
    print(f"Challenge dataset:  {challenge_reference}")
    print(f"Training examples:  {len(train_texts)}")
    print(f"Challenge examples: {len(challenge_texts)}")
    print(f"Categories:         {len(label_order)}")
    print(f"Vocabulary size:    {len(vectorizer.vocabulary_)}")
    print("Challenge data:     not used for fitting")

    print("\nOVERALL CHALLENGE METRICS")
    print("-------------------------")
    print(f"Accuracy:          {overall_metrics['accuracy']:.4f}")
    print(f"Macro precision:   {overall_metrics['macro_precision']:.4f}")
    print(f"Macro recall:      {overall_metrics['macro_recall']:.4f}")
    print(f"Macro F1-score:    {overall_metrics['macro_f1']:.4f}")

    print("\nMETRICS BY LANGUAGE")
    print("-------------------")
    for language, metrics in language_metrics.items():
        print(
            f"{language}: accuracy={metrics['accuracy']:.4f}, "
            f"macro_f1={metrics['macro_f1']:.4f}"
        )

    print("\nCLASSIFICATION REPORT")
    print("---------------------")
    print(
        classification_report(
            challenge_labels,
            predictions,
            labels=label_order,
            target_names=label_order,
            zero_division=0,
        )
    )

    print("\nCONFUSION MATRIX (rows=actual, columns=predicted)")
    print("------------------------------------------------")
    print(f"Labels: {label_order}")
    for label, row in zip(label_order, matrix.tolist()):
        print(f"{label}: {row}")

    print("\nERROR ANALYSIS")
    print("--------------")
    print(f"Misclassified examples: {len(errors)} / {len(challenge_texts)}")
    print(f"Misclassified CSV: {errors_path}")

    print("\nOUTPUT FILES")
    print("------------")
    print(f"Evaluation JSON: {evaluation_path}")
    print(f"Misclassified CSV: {errors_path}")
    print(
        "\nReminder: challenge.csv has been used during iterative development. "
        "Use a new untouched dataset for final evaluation."
    )


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, csv.Error) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        raise SystemExit(1)
