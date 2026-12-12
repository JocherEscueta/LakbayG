# LakbayG AI Intent Classifier

This folder contains the Python machine-learning workflow for LakbayG's offline, AI-assisted government-service finder. It includes the synthetic training datasets, validation/training/evaluation scripts, and recorded experiment results.

The selected algorithm is **Multinomial Naive Bayes**. The model classifies a short English, Filipino, or Taglish description into one of six intent labels. Flutter runs the exported model locally using Dart; no remote AI API or Python server is required at runtime.

## 1. Problem and scope

LakbayG guides users through a small set of government-document journeys. Before the AI feature, the user had to begin by selecting an option in a fixed questionnaire. The classifier adds a natural-language entry point: users can describe what they need, review the model's suggested intent, and continue into the existing questionnaire.

The model is deliberately limited to the service categories that the current catalog can route:

1. PNP clearance.
2. NBI clearance.
3. Clearance request with no agency specified.
4. General/local birth-record copy request.
5. Explicit PSA-issued birth certificate request.
6. Other government service outside the supported journeys.

It does not generate procedures, decide eligibility, verify identity, or replace the application's follow-up questions and referral safeguards.

## 2. Algorithm: Multinomial Naive Bayes

### Why this algorithm

Multinomial Naive Bayes is a supervised probabilistic classifier commonly used with discrete word-count features for text classification. It is lightweight and suitable for a small vocabulary-based model. The scikit-learn documentation describes `MultinomialNB` as appropriate for discrete features such as word counts.

Reference: [scikit-learn — MultinomialNB](https://scikit-learn.org/stable/modules/generated/sklearn.naive_bayes.MultinomialNB.html).

### Text representation

The training pipeline uses `CountVectorizer` to convert each input sentence into a sparse vector of feature counts.

Configuration used by this project:

| Setting | Value |
|---|---|
| Lowercase | Enabled |
| Token pattern | `(?u)\\b[a-z0-9]+\\b` |
| N-gram range | `(1, 2)` |
| Features | Unigrams and adjacent bigrams |
| Smoothing parameter | `alpha = 1.0` |

For example, the text `I need an NBI clearance` creates unigram features such as `need`, `nbi`, and `clearance`, together with adjacent bigrams such as `need an`, `an nbi`, and `nbi clearance`. Only features found in the learned vocabulary contribute to the score.

Reference: [scikit-learn — CountVectorizer](https://scikit-learn.org/stable/modules/generated/sklearn.feature_extraction.text.CountVectorizer.html).

### Classification principle

For a document represented by feature counts, Multinomial Naive Bayes estimates the class with the largest posterior probability. In log form, the class score used for classification can be expressed as:

\[
\log P(c) + \sum_i x_i \log P(w_i \mid c)
\]

where:

- \(c\) is a candidate intent class;
- \(x_i\) is the count of feature \(i\) in the input;
- \(P(c)\) is the class prior;
- \(P(w_i \mid c)\) is the class-conditional probability of a feature.

The additive smoothing parameter `alpha=1.0` prevents zero probability estimates for features that were not observed in a particular class during training.

The model selects the class with the highest score. The Dart implementation calculates a normalized score from the log scores for internal result handling. This score is **not a calibrated estimate of real-world confidence** and is not presented to the user as a confidence percentage.

## 3. Intent labels and routing

The class labels below are the labels used in `intents.csv`, `intents_v2.csv`, and the exported model.

| Label | Training label meaning | Existing questionnaire route |
|---|---|---|
| `pnp_clearance` | Explicit request for a PNP / Philippine National Police clearance. | `start` → `clearance` → `pnp` → `pnp-scope` |
| `nbi_clearance` | Explicit request for an NBI clearance. | `start` → `clearance` → `nbi` → `nbi-scope` |
| `clearance_unspecified` | Clearance requested, issuing agency not specified. | `start` → `clearance` → `unsure` → `clearance-referral` |
| `birth_record` | Birth-record/local civil-registry copy request without an explicit PSA-issued certificate request. | `start` → `birth` → `birth-type` |
| `psa_referral` | Explicit request for a PSA-issued birth certificate. | `start` → `birth` → `psa` → `psa-referral` |
| `other_referral` | A different government service or document outside the app's supported journeys. | `start` → `unsure` → `general-referral` |

The AI selects a starting point only. The existing questions remain responsible for clarifying the type of birth document, the issuing clearance agency, and whether the applicant fits the standard supported journey. For example, predicting `nbi_clearance` does not establish that the user is eligible for the standard first-time application flow.

## 4. Dataset documentation

All text examples currently used in this project are **synthetic and manually authored**. They are not a collection of actual user submissions.

### CSV schema

All dataset files use the same columns:

| Column | Description |
|---|---|
| `text` | A user-style request or description. |
| `label` | Expected intent label from the six categories. |
| `language` | `en` = English, `fil` = Filipino, `tl` = Taglish. |

### Files

| File | Examples | Purpose |
|---|---:|---|
| `dataset/intents.csv` | 360 | Original V1 synthetic seed dataset; retained as a baseline. |
| `dataset/intents_v2.csv` | 480 | Expanded V2 training dataset. It retains the V1 examples and adds 120 examples, 20 per class. |
| `dataset/challenge.csv` | 120 | Separately authored challenge/development evaluation examples. This file is not used by `train.py`. |
| `dataset/intents_README.md` | — | V1 dataset schema, labels and preparation notes. |
| `dataset/intents_v2_README.md` | — | V2 composition, label definitions and development notes. |
| `dataset/challenge_README.md` | — | Challenge-set construction, use and limitations. |

V2 contains 80 examples per class and 160 examples per language overall. The challenge dataset contains 20 examples per class and 40 examples per language overall.

### Dataset limitations

- Synthetic examples cannot represent the full variety of real user wording.
- A balanced dataset does not guarantee that the model is unbiased or accurate on actual users.
- Some phrases may reflect the authors' vocabulary and assumptions.
- The challenge set has been reviewed during model improvement. It is therefore a development/validation set, not an untouched final test set.
- A future real-world evaluation would require appropriately consented and privacy-reviewed text, with intent labels reviewed against LakbayG's actual scope.

## 5. Environment setup

The Python dependency used for model development is pinned in `requirements.txt`:

```text
scikit-learn==1.7.2
```

The project was set up with Python 3.10 in the development environment. From the repository root on Linux/macOS:

```bash
python3 -m venv ai/.venv
source ai/.venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r ai/requirements.txt
```

To activate the environment in a later terminal session:

```bash
source ai/.venv/bin/activate
```

## 6. Scripts and commands

Run the commands below from the repository root, not from inside `ai/`.

### Validate the original V1 dataset

```bash
python ai/scripts/validate_dataset.py
```

This validator checks the V1 CSV's required columns, empty values, allowed labels and language codes, duplicate text, and category/language counts. The training script also validates the selected dataset before fitting.

### Train V1

```bash
python ai/scripts/train.py --dataset ai/dataset/intents.csv --name v1
```

### Train V2 (selected deployment candidate)

```bash
python ai/scripts/train.py --dataset ai/dataset/intents_v2.csv --name v2
```

`train.py` performs these steps:

1. Loads and validates the selected training CSV.
2. Splits it into 75% training and 25% held-out testing partitions.
3. Stratifies by the combined label/language group using `random_state=42`.
4. Fits `CountVectorizer` on the training partition only.
5. Trains `MultinomialNB(alpha=1.0)` and calculates held-out metrics.
6. Writes the classification report, confusion matrix and metrics to `ai/results/evaluation_<name>.json`.
7. Re-fits a deployment vectorizer and classifier on all rows in the selected dataset.
8. Exports the deployment parameters to `assets/ai/intent_model_<name>.json`.

The challenge file is not loaded by `train.py`.

### Evaluate against the challenge dataset

V1:

```bash
python ai/scripts/evaluate_challenge.py --dataset ai/dataset/intents.csv --name v1
```

V2:

```bash
python ai/scripts/evaluate_challenge.py --dataset ai/dataset/intents_v2.csv --name v2
```

The evaluator fits the selected training data, predicts the challenge examples, and records overall metrics, per-language metrics, a classification report, a confusion matrix, and misclassified examples. The challenge examples are not used for fitting.

**Important:** Because the challenge results have already been inspected and used to guide V2 development, the challenge set must not be presented as an untouched final test set.

### Reproduce V1 error analysis

```bash
python ai/scripts/analyze_errors.py
```

This script reproduces the original V1 held-out split and writes `ai/results/misclassified_examples.csv`. It is a V1-specific diagnostic script.

## 7. Experiment results

The following are the recorded results for this project. Accuracy and macro F1 are included because accuracy alone can hide different per-class behavior.

### Internal held-out evaluation

| Metric | V1 (360 examples) | V2 (480 examples) |
|---|---:|---:|
| Training partition | 270 | 360 |
| Held-out test partition | 90 | 120 |
| Accuracy | 91.11% | 88.33% |
| Macro precision | 0.9206 | 0.8895 |
| Macro recall | 0.9111 | 0.8833 |
| Macro F1-score | 0.9105 | 0.8801 |

These internal splits have different examples and sample counts. V1 and V2 held-out metrics should not be treated as a perfectly controlled head-to-head test.

### Challenge/development evaluation

| Metric | V1 | V2 |
|---|---:|---:|
| Challenge examples | 120 | 120 |
| Correct predictions | 105 | 109 |
| Incorrect predictions | 15 | 11 |
| Accuracy | 87.50% | 90.83% |
| Macro precision | 0.8890 | 0.9111 |
| Macro recall | 0.8750 | 0.9083 |
| Macro F1-score | 0.8732 | 0.9084 |

V2 challenge accuracy by language:

| Language | Accuracy |
|---|---:|
| English (`en`) | 95.00% |
| Filipino (`fil`) | 87.50% |
| Taglish (`tl`) | 90.00% |

V2 challenge recall by class:

| Intent | Recall |
|---|---:|
| `birth_record` | 100% |
| `clearance_unspecified` | 90% |
| `nbi_clearance` | 85% |
| `other_referral` | 85% |
| `pnp_clearance` | 90% |
| `psa_referral` | 95% |

The V2 challenge result improved over V1 on this development set. This is useful for documenting the iteration, but it is not an unbiased estimate of performance on unseen real-world requests. The challenge set has influenced decisions made during model development.

### Result files

| Output | Description |
|---|---|
| `results/evaluation_v1.json` | V1 held-out evaluation. |
| `results/evaluation_v2.json` | V2 held-out evaluation. |
| `results/challenge_evaluation_v1.json` | V1 challenge/development evaluation. |
| `results/challenge_evaluation_v2.json` | V2 challenge/development evaluation. |
| `results/challenge_misclassified_examples_v1.csv` | V1 challenge errors. |
| `results/challenge_misclassified_examples_v2.csv` | V2 challenge errors. |

## 8. Flutter integration

### Exported model

Training V2 creates:

```text
assets/ai/intent_model_v2.json
```

The JSON file contains:

- model format version and algorithm name;
- tokenization configuration;
- class names and class log priors;
- learned vocabulary and feature indices;
- per-class feature log probabilities;
- training dataset and evaluation metadata.

The model JSON must be declared in the existing `flutter: assets:` section of the root `pubspec.yaml`, for example:

```yaml
flutter:
  assets:
    - assets/catalog.json
    - assets/ai/intent_model_v2.json
```

Do not create a second `flutter:` section if one already exists.

### Dart inference

`lib/ai/intent_classifier.dart` loads the JSON through Flutter's asset bundle and performs the same feature extraction and Multinomial Naive Bayes log-score calculation in Dart. The Dart tokenizer lowercases input and extracts ASCII alphanumeric tokens, then generates unigrams and adjacent bigrams. These rules must remain aligned with the Python `CountVectorizer` settings.

The JSON model is bundled with the app. Prediction therefore works offline and does not require Python at runtime.

### Navigation integration

`NavigationEngine.startFromIntent()` maps the six model labels onto existing questionnaire choices in `assets/catalog.json`. The Find Service screen shows the suggestion and requires the user to review and accept it before the route is applied. The regular questionnaire remains accessible.

The AI only determines the starting point. Existing questions determine the relevant document type, agency and supported application scope. The existing roadmap, referral, and source content remain the authority for guidance.

### Flutter tests and verification

From the repository root:

```bash
flutter pub get
flutter test test/ai
flutter analyze
flutter run
```

The AI tests cover model parsing/prediction and intent-to-navigation mappings. The application can also be tested on a connected Android device using the existing project workflow.

## 9. Limitations and future work

1. **Synthetic data:** Current accuracy values are based on synthetic, manually authored examples. Evaluation with consented, privacy-reviewed and human-labeled real queries is required before making real-world performance claims.
2. **Finite intent set:** The classifier has only six labels and does not understand arbitrary government-service requests beyond patterns represented in the training set.
3. **Language variation:** English, Filipino and Taglish examples are included, but slang, spelling errors, regional terms, code-switching and accented characters may affect token matching. The current tokenizer uses ASCII alphanumeric characters.
4. **Model scores:** The normalized score from the Naive Bayes log scores is not calibrated confidence and should not be treated as probability of correctness.
5. **Eligibility and official guidance:** An intent prediction is not an eligibility decision and does not validate current government instructions. Existing follow-up checks, sources and referrals must remain in use.
6. **Final independent evaluation:** The challenge set has been used during development. A new, untouched, human-reviewed test set is needed for a final independent performance estimate.

## 10. References

1. Scikit-learn developers. *MultinomialNB*. https://scikit-learn.org/stable/modules/generated/sklearn.naive_bayes.MultinomialNB.html
2. Scikit-learn developers. *CountVectorizer*. https://scikit-learn.org/stable/modules/generated/sklearn.feature_extraction.text.CountVectorizer.html
3. Scikit-learn developers. *Naive Bayes User Guide*. https://scikit-learn.org/stable/modules/naive_bayes.html
4. Scikit-learn developers. *confusion_matrix*. https://scikit-learn.org/stable/modules/generated/sklearn.metrics.confusion_matrix.html
5. Flutter documentation. *Adding assets and images*. https://docs.flutter.dev/ui/assets/assets-and-images
6. Flutter documentation. *Flutter pubspec options*. https://docs.flutter.dev/tools/pubspec
7. LakbayG project source files: `assets/catalog.json`, `docs/SOURCE_REGISTER.md`, and `docs/PROJECT_DOCUMENTATION.md`.

## 11. Reproducibility note

The Python training/evaluation scripts, CSV datasets, requirements file, and JSON result reports are kept under `ai/`. The deployable JSON model is kept under `assets/ai/` because Flutter bundles it as an application asset. Run the V2 training command again whenever the training dataset or model settings change, then run the Flutter AI tests before shipping the regenerated asset.
