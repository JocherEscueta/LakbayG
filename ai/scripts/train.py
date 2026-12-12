"""Train and evaluate LakbayG's Multinomial Naive Bayes intent classifier.

Default run (v1):
    python ai/scripts/train.py

Train v2 without overwriting v1 artifacts:
    python ai/scripts/train.py --dataset ai/dataset/intents_v2.csv --name v2

The script evaluates on a stratified held-out split, then refits the deployment
model on every row in the selected training dataset. Challenge data is never
loaded by this script.

All current examples are synthetic. Reported metrics are prototype results,
not evidence of real-world performance.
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
from sklearn.model_selection import train_test_split
from sklearn.naive_bayes import MultinomialNB


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATASET = "ai/dataset/intents.csv"
RESULTS_DIR = PROJECT_ROOT / "ai" / "results"
MODEL_DIR = PROJECT_ROOT / "assets" / "ai"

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


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Train a LakbayG Multinomial Naive Bayes intent classifier."
    )
    parser.add_argument(
        "--dataset",
        default=DEFAULT_DATASET,
        help=(
            "Training CSV path, relative to the repository root or absolute. "
            f"Default: {DEFAULT_DATASET}"
        ),
    )
    parser.add_argument(
        "--name",
        default="v1",
        help=(
            "Run name used to keep result/model files separate (letters, "
            "numbers, hyphen, underscore). Default: v1"
        ),
    )
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9_-]+", args.name):
        parser.error("--name may contain only letters, numbers, hyphens and underscores.")
    return args


def resolve_path(value: str) -> Path:
    path = Path(value).expanduser()
    return path.resolve() if path.is_absolute() else (PROJECT_ROOT / path).resolve()


def fail(message: str) -> None:
    print(f"ERROR: {message}", file=sys.stderr)
    raise SystemExit(1)


def load_dataset(path: Path) -> tuple[list[str], list[str], list[str]]:
    if not path.is_file():
        fail(
            f"Dataset not found: {path}\n"
            "Check the --dataset path and make sure the CSV is inside your repository."
        )

    try:
        with path.open("r", encoding="utf-8-sig", newline="") as file:
            reader = csv.DictReader(file)
            if reader.fieldnames != EXPECTED_COLUMNS:
                fail(
                    "Unexpected CSV columns. Expected: "
                    f"{', '.join(EXPECTED_COLUMNS)}; found: {reader.fieldnames}"
                )
            rows = list(reader)
    except (OSError, UnicodeDecodeError, csv.Error) as error:
        fail(f"Could not read dataset: {error}")

    if not rows:
        fail("Dataset is empty.")

    texts: list[str] = []
    labels: list[str] = []
    languages: list[str] = []
    seen_texts: set[str] = set()

    for row_number, row in enumerate(rows, start=2):
        if None in row:
            fail(
                f"CSV row {row_number} contains extra fields. "
                "Quote text containing commas with double quotes."
            )

        text = (row.get("text") or "").strip()
        label = (row.get("label") or "").strip()
        language = (row.get("language") or "").strip()

        if not text:
            fail(f"CSV row {row_number}: text is empty.")
        if label not in VALID_LABELS:
            fail(f"CSV row {row_number}: invalid label {label!r}.")
        if language not in VALID_LANGUAGES:
            fail(f"CSV row {row_number}: invalid language {language!r}.")

        normalized = " ".join(text.casefold().split())
        if normalized in seen_texts:
            fail(f"CSV row {row_number}: duplicate text {text!r}.")
        seen_texts.add(normalized)

        texts.append(text)
        labels.append(label)
        languages.append(language)

    missing_labels = VALID_LABELS - set(labels)
    if missing_labels:
        fail(f"Dataset is missing labels: {', '.join(sorted(missing_labels))}")

    missing_languages = VALID_LANGUAGES - set(languages)
    if missing_languages:
        fail(f"Dataset is missing language codes: {', '.join(sorted(missing_languages))}")

    # The split is stratified by label + language, so every combination needs
    # enough rows to appear in both train and test partitions.
    strata = [f"{label}__{language}" for label, language in zip(labels, languages)]
    stratum_counts: dict[str, int] = {}
    for stratum in strata:
        stratum_counts[stratum] = stratum_counts.get(stratum, 0) + 1
    too_small = {key: count for key, count in stratum_counts.items() if count < 2}
    if too_small:
        fail(
            "Each label/language combination needs at least two examples for "
            f"stratified splitting. Too-small groups: {too_small}"
        )

    return texts, labels, languages


def make_vectorizer() -> CountVectorizer:
    return CountVectorizer(
        lowercase=True,
        strip_accents=None,
        token_pattern=TOKEN_PATTERN,
        ngram_range=NGRAM_RANGE,
    )


def calculate_metrics(
    y_true: list[str], y_pred: list[str], labels: list[str]
) -> dict[str, float]:
    precision, recall, f1, _ = precision_recall_fscore_support(
        y_true,
        y_pred,
        labels=labels,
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
    labels: list[str],
) -> dict[str, dict[str, float]]:
    results: dict[str, dict[str, float]] = {}
    for language in sorted(VALID_LANGUAGES):
        indices = [i for i, value in enumerate(languages) if value == language]
        if not indices:
            continue
        results[language] = calculate_metrics(
            [y_true[i] for i in indices],
            [y_pred[i] for i in indices],
            labels,
        )
    return results


def export_json_model(
    vectorizer: CountVectorizer,
    model: MultinomialNB,
    dataset_size: int,
    dataset_path: Path,
    run_name: str,
    evaluation: dict[str, Any],
    model_path: Path,
) -> None:
    ordered_vocabulary = sorted(
        vectorizer.vocabulary_.items(), key=lambda item: item[1]
    )
    try:
        dataset_reference = str(dataset_path.relative_to(PROJECT_ROOT))
    except ValueError:
        dataset_reference = str(dataset_path)

    model_data = {
        "format_version": 1,
        "model_name": f"LakbayG Intent Classifier ({run_name})",
        "algorithm": "Multinomial Naive Bayes",
        "description": (
            "Word-count Multinomial Naive Bayes model for routing user descriptions "
            "to LakbayG service-intent categories."
        ),
        "tokenization": {
            "lowercase": True,
            "token_pattern": TOKEN_PATTERN,
            "ngram_range": [NGRAM_RANGE[0], NGRAM_RANGE[1]],
            "notes": (
                "Dart inference must use the same lowercase ASCII token and "
                "word n-gram rules."
            ),
        },
        "smoothing_alpha": NB_ALPHA,
        "classes": model.classes_.tolist(),
        "class_log_prior": model.class_log_prior_.tolist(),
        "vocabulary": {term: int(index) for term, index in ordered_vocabulary},
        "feature_log_prob": model.feature_log_prob_.tolist(),
        "training_data": {
            "dataset": dataset_reference,
            "run_name": run_name,
            "examples": dataset_size,
            "source_type": "synthetic_seed_examples",
            "language_codes": sorted(VALID_LANGUAGES),
        },
        "evaluation_reference": {
            "note": (
                "Metrics are from a held-out split of synthetic examples. "
                "They are for prototype debugging, not evidence of real-world performance."
            ),
            "split": {
                "test_size": TEST_SIZE,
                "random_state": RANDOM_STATE,
                "stratification": "label + language",
            },
            "metrics": evaluation,
        },
    }

    model_path.parent.mkdir(parents=True, exist_ok=True)
    model_path.write_text(
        json.dumps(model_data, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def main() -> None:
    args = parse_args()
    dataset_path = resolve_path(args.dataset)
    run_name = args.name
    evaluation_path = RESULTS_DIR / f"evaluation_{run_name}.json"
    model_path = MODEL_DIR / f"intent_model_{run_name}.json"

    texts, labels, languages = load_dataset(dataset_path)
    label_order = sorted(set(labels))
    strata = [f"{label}__{language}" for label, language in zip(labels, languages)]

    (
        X_train,
        X_test,
        y_train,
        y_test,
        _language_train,
        language_test,
    ) = train_test_split(
        texts,
        labels,
        languages,
        test_size=TEST_SIZE,
        random_state=RANDOM_STATE,
        stratify=strata,
    )

    print("LAKBAYG MULTINOMIAL NAIVE BAYES")
    print("-------------------------------")
    print(f"Run name: {run_name}")
    print(f"Dataset: {dataset_path}")
    print(f"Dataset examples: {len(texts)}")
    print(f"Training examples: {len(X_train)}")
    print(f"Test examples: {len(X_test)}")
    print(f"Categories: {len(label_order)}")
    print(f"Vectorizer: CountVectorizer, n-grams={NGRAM_RANGE}")
    print(f"Smoothing alpha: {NB_ALPHA}")

    # Fit vocabulary and classifier on the training partition only.
    evaluation_vectorizer = make_vectorizer()
    X_train_counts = evaluation_vectorizer.fit_transform(X_train)
    X_test_counts = evaluation_vectorizer.transform(X_test)
    evaluation_model = MultinomialNB(alpha=NB_ALPHA)
    evaluation_model.fit(X_train_counts, y_train)
    predictions = evaluation_model.predict(X_test_counts).tolist()

    overall_metrics = calculate_metrics(y_test, predictions, label_order)
    language_metrics = evaluate_by_language(
        y_test, predictions, language_test, label_order
    )
    report = classification_report(
        y_test,
        predictions,
        labels=label_order,
        target_names=label_order,
        zero_division=0,
        output_dict=True,
    )
    matrix = confusion_matrix(y_test, predictions, labels=label_order)

    print("\nHELD-OUT TEST METRICS")
    print("---------------------")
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
            y_test,
            predictions,
            labels=label_order,
            target_names=label_order,
            zero_division=0,
        )
    )

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    try:
        dataset_reference = str(dataset_path.relative_to(PROJECT_ROOT))
    except ValueError:
        dataset_reference = str(dataset_path)

    evaluation_results = {
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "run_name": run_name,
        "dataset": dataset_reference,
        "dataset_type": "synthetic_seed_examples",
        "total_examples": len(texts),
        "train_examples": len(X_train),
        "test_examples": len(X_test),
        "random_state": RANDOM_STATE,
        "test_size": TEST_SIZE,
        "stratification": "label + language",
        "algorithm": "Multinomial Naive Bayes",
        "vectorizer": {
            "type": "CountVectorizer",
            "ngram_range": list(NGRAM_RANGE),
            "token_pattern": TOKEN_PATTERN,
        },
        "smoothing_alpha": NB_ALPHA,
        "labels": label_order,
        "overall_metrics": overall_metrics,
        "metrics_by_language": language_metrics,
        "classification_report": report,
        "confusion_matrix": {
            "labels_in_order": label_order,
            "values": matrix.tolist(),
        },
        "limitation": (
            "The dataset contains synthetic examples. Similar or templated phrases "
            "across the split can make these metrics optimistic. Do not interpret "
            "them as real-world performance."
        ),
    }
    evaluation_path.write_text(
        json.dumps(evaluation_results, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    # Refit a deployment model on every example in the selected training dataset.
    deployment_vectorizer = make_vectorizer()
    all_counts = deployment_vectorizer.fit_transform(texts)
    deployment_model = MultinomialNB(alpha=NB_ALPHA)
    deployment_model.fit(all_counts, labels)
    export_json_model(
        deployment_vectorizer,
        deployment_model,
        dataset_size=len(texts),
        dataset_path=dataset_path,
        run_name=run_name,
        evaluation=overall_metrics,
        model_path=model_path,
    )

    print("\nOUTPUT FILES")
    print("------------")
    print(f"Evaluation results: {evaluation_path}")
    print(f"Flutter model JSON: {model_path}")
    print(f"Vocabulary size: {len(deployment_vectorizer.vocabulary_)}")
    print("\nTraining and evaluation completed.")
    print(
        "Reminder: examples are synthetic. The challenge set is not used by this script."
    )


if __name__ == "__main__":
    main()
