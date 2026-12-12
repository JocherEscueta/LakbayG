# LakbayG Intent Dataset

## Overview

`intents.csv` is the initial labeled dataset for the LakbayG natural-language service-intent classifier. It is intended for a Multinomial Naive Bayes prototype.

The dataset contains **360 synthetic seed examples** across six routing labels and three language styles. It was authored for development and must not be presented as real user data or as a validated benchmark.

## CSV schema

| Column | Meaning |
|---|---|
| `text` | A sample user request or description. |
| `label` | The expected LakbayG routing intent. |
| `language` | `en` = English, `fil` = Filipino, `tl` = Taglish / Tagalog-English code-switching. |

## Label definitions

| Label | Meaning | Intended app handling |
|---|---|---|
| `pnp_clearance` | The user explicitly asks for a PNP / National Police Clearance. | Enter the PNP clearance flow, while retaining eligibility and scope checks. |
| `nbi_clearance` | The user explicitly asks for an NBI Clearance. | Enter the NBI clearance flow, while retaining eligibility and scope checks. |
| `clearance_unspecified` | The user asks for a clearance but does not name PNP, NBI, or another issuing agency. | Ask which clearance or agency is required; do not guess. |
| `birth_record` | The user asks for a birth certificate or birth record without explicitly requesting a PSA-issued copy. | Enter the birth-record flow and clarify the registration location / type as the app requires. |
| `psa_referral` | The user explicitly asks for a PSA-issued birth certificate or uses the older NSO wording. | Show the app's PSA referral; do not imply that LakbayG has a complete PSA procedure. |
| `other_referral` | The request is outside the currently supported journeys, or the user cannot identify the needed document/service. | Use the app's general referral / unsure handling. |

## Dataset balance

| Label | Examples |
|---|---:|
| `pnp_clearance` | 60 |
| `nbi_clearance` | 60 |
| `clearance_unspecified` | 60 |
| `birth_record` | 60 |
| `psa_referral` | 60 |
| `other_referral` | 60 |
| **Total** | **360** |

Each label has 20 English, 20 Filipino, and 20 Taglish examples. Exact case-insensitive duplicate sentences were removed.

## Annotation rules

1. Use `pnp_clearance` only when the request identifies PNP, Philippine National Police, National Police Clearance, or a police clearance clearly referring to PNP.
2. Use `nbi_clearance` only when NBI or National Bureau of Investigation is explicitly identified.
3. Use `clearance_unspecified` when a clearance is requested but the issuing agency or clearance type is not identified. The model must not infer NBI or PNP from an employment purpose alone.
4. Use `birth_record` for a general birth-certificate / birth-record request when PSA is not explicitly named. The next app step should clarify whether the user needs a PSA-issued document or a local civil-registry record.
5. Use `psa_referral` when the request explicitly names PSA / Philippine Statistics Authority, PSA Serbilis, or the former NSO name.
6. Use `other_referral` for unsupported services (for example, passports, driver's licenses, marriage records, IDs, permits) and requests where the user does not know what service they need.
7. The label describes the user's likely intent only. It does **not** establish eligibility, verify identity, or confirm that a particular government procedure is available.

## Important limitations

- All entries are synthetic examples, not collected or surveyed user queries.
- The dataset is balanced by label and language by construction; this does not represent actual user traffic.
- Similar vocabulary may occur across labels. Ambiguous requests should remain ambiguous rather than being forced into a specific agency.
- A random train/test split can overstate performance when semantically similar synthetic examples appear in both sets. Before reporting results, review examples for near-duplicates and use a fixed, documented split. Consider a separate manually written challenge set that is not used during model development.
- Report the dataset as a prototype seed dataset. Do not claim that its metrics establish production readiness or real-world Filipino-language accuracy.
