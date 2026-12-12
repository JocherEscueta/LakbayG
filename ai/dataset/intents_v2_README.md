# LakbayG Intent Dataset v2

## Purpose

`intents_v2.csv` is an expanded version of the initial synthetic seed dataset. It retains all 360 examples from `intents.csv` and adds 120 newly authored examples (20 per intent class). The new examples broaden wording and target confusion patterns observed during the first challenge evaluation.

This is a development dataset for model iteration. It is not a real-user dataset and it is not a final independent test set.

## Schema

| Column | Meaning |
|---|---|
| `text` | A user-style service request or description. |
| `label` | Expected LakbayG intent class. |
| `language` | `en` = English, `fil` = Filipino, `tl` = Taglish. |

## Class definitions

| Label | Use when the request... |
|---|---|
| `pnp_clearance` | Explicitly identifies the Philippine National Police / PNP as the required clearance issuer. |
| `nbi_clearance` | Explicitly identifies the NBI / National Bureau of Investigation as the required clearance issuer. |
| `clearance_unspecified` | Mentions a clearance but does not identify PNP, NBI, or another issuer. |
| `birth_record` | Requests a birth record or local civil-registry copy without explicitly requesting a PSA-issued certificate. |
| `psa_referral` | Explicitly requests a PSA / Philippine Statistics Authority / NSO-issued birth certificate. |
| `other_referral` | Requests a different government service or document outside the app's supported journeys. |

When a request is ambiguous, label the apparent intent conservatively. A generic clearance request is `clearance_unspecified`, not PNP or NBI. A request for a PSA birth certificate is `psa_referral`. Requests for marriage, death, land-title, passport, driver-license, voter-registration, or similar services are `other_referral`.

## Composition

- 480 total examples.
- 80 examples per intent class.
- 160 examples per language overall.
- Each class contains 20 English, 20 Filipino, and 20 Taglish examples after expansion.
- 360 examples retained from `intents.csv`.
- 120 additional examples, 20 per class.
- New examples were checked for exact normalized-text duplicates against `intents.csv` and `challenge.csv`.

## What changed in v2

The 120 added examples were authored to broaden expression patterns, especially:

- Alternative references to the Philippine National Police and National Bureau of Investigation.
- Generic clearance requests that do not name an issuing agency.
- Local civil-registry birth-record requests versus explicit PSA-issued birth certificates.
- Unsupported services that contain words such as `record`, `certificate`, or `registry`, including land titles, marriage records, death certificates, passports, voter registration, and IDs.

## Evaluation guidance

1. Preserve `intents.csv` as the v1 baseline.
2. Train a v2 model using `intents_v2.csv` only.
3. The existing `challenge.csv` may be used as a development/validation set to inspect whether the known error patterns improve.
4. Because the challenge results have already been inspected and are guiding dataset changes, do not describe `challenge.csv` as an untouched final test set.
5. Before making final performance claims, create a new blind test set whose examples are not used for training, dataset edits, or tuning.
6. Report per-class and per-language precision, recall, F1-score, accuracy, and confusion matrix. Inspect examples as well as aggregate metrics.

## Limitations

All examples are synthetic and manually authored. Even separately composed examples may reflect the authors' assumptions and wording habits. Metrics from these files are suitable for prototype development and coursework demonstrations, but they are not evidence of real-world accuracy. Real-world evaluation would require consented, privacy-reviewed queries and human-reviewed labels.

The classifier predicts apparent intent only. It does not determine eligibility, verify identity, confirm current government procedures, or guarantee that LakbayG supports the user's case. Existing questionnaire checks and referral safeguards must remain in place.
