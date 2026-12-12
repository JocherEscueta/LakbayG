# LakbayG Intent Classification Challenge Dataset

## Purpose

`challenge.csv` is a separate evaluation set for testing the LakbayG intent classifier on wording that was not copied from the initial `intents.csv` seed examples. It must **not** be included in model training, vocabulary fitting, or hyperparameter tuning.

## Schema

| Column | Meaning |
|---|---|
| `text` | A user-style request or description. |
| `label` | Expected LakbayG intent class. |
| `language` | `en` = English, `fil` = Filipino, `tl` = Taglish. |

The file intentionally uses the same three-column schema as `intents.csv` so the same text preprocessing and classifier can be applied.

## Class definitions

| Label | Use when the request... |
|---|---|
| `pnp_clearance` | Explicitly identifies the Philippine National Police / PNP as the required clearance issuer. |
| `nbi_clearance` | Explicitly identifies the NBI / National Bureau of Investigation as the required clearance issuer. |
| `clearance_unspecified` | Mentions a clearance but does not identify PNP, NBI, or another issuer. |
| `birth_record` | Requests a birth record or local civil-registry copy without explicitly requesting a PSA-issued certificate. |
| `psa_referral` | Explicitly requests a PSA / Philippine Statistics Authority / NSO-issued birth certificate. |
| `other_referral` | Requests a different government service or document, or cannot identify the needed service. |

## Composition

- 120 total examples.
- 20 examples per class.
- Each class has 6-7 examples per language, depending on the class.
- 40 examples per language overall.
- No exact normalized text duplicates within this file or against the initial seed dataset at the time it was prepared.

## Evaluation guidance

1. Keep this file outside the training process.
2. Train the model using `intents.csv` only.
3. Load the trained model and evaluate predictions on `challenge.csv`.
4. Report overall and per-class precision, recall, F1-score, and the confusion matrix. Also report metrics by language where useful.
5. Inspect errors and record them. Do not add challenge examples to `intents.csv` and then continue reporting results on the same challenge set as independent evaluation.

## Limitations

These are synthetic, manually composed examples, not real user submissions and not an independently collected human benchmark. Although the wording was prepared separately from the seed examples, it was created for this project and may still reflect the authors' assumptions about how users phrase requests. A future evaluation should include consented, privacy-reviewed, real or human-authored test queries, with labels reviewed by a person familiar with LakbayG's actual service scope.

The labels classify the user's apparent intent only. They do not establish eligibility, verify identity, confirm current government procedures, or guarantee that LakbayG supports the requested case. Existing questionnaire checks and referral safeguards must remain in place.
