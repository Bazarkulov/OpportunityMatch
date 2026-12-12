# How matching works

Matching has two independent steps, so "can I apply?" is never mixed up with "is it a good fit?".

## Step 1: eligibility (`backend/eligibility.py`)

Five rules each give **pass**, **fail** or **unknown**:

| Rule | Compared | Example |
|---|---|---|
| Degree | profile degree vs listed degrees | "BS", "Bachelor" and "Bachelor's" are the same level |
| Major | profile major vs listed fields | "CS" = Computer Science; "Mechanical Engineering" satisfies "Engineering"; if the listing accepts "related fields", an unlisted major is *unknown*, not *fail* |
| Nationality | allowed list and/or excluded list | "Kazakhstani" = Kazakhstan; "international students only" excludes South Korea |
| GPA | as a percentage of its scale | 4.0/4.5 = 88.9% meets 3.5/4.0 = 87.5% |
| Languages | ranked levels | basic (1) < conversational (2) < professional fluency (3) < native (4) |

Result: any **fail** → *not eligible*; otherwise any **unknown** → *uncertain*; otherwise *eligible*.
Missing information never counts against the student.

## Step 2: relevance score (`backend/matching.py`)

```text
score = 100 × Σ (weight × component),   each component between 0 and 1
```

| Component | Weight | Calculation |
|---|---|---|
| Exact skill overlap | 20% | share of the listing's skills the student lists |
| Skill similarity | 15% | text similarity between skill lists |
| Major ↔ field | 20% | text similarity between major and the listing's fields |
| Interests ↔ topics | 20% | text similarity between interests and fields + keywords |
| Opportunity type | 10% | 1 if it matches a preferred type ("Internship" also matches "Research Internship") |
| Location | 10% | 1 if a preferred location appears in the listing's location |
| Remote | 5% | 1 if it fits the preference, or either side is unknown |

**Text similarity** uses feature hashing and cosine similarity: common abbreviations are expanded
("AI" → "artificial intelligence"), text is split into words and word pairs, each is hashed into one of
512 slots, and the two count vectors are compared by the cosine of their angle (1 = same words,
0 = no shared words). It measures shared words, not meaning. `SimilarityProvider` is the extension point
for an embedding model such as Sentence Transformers.

Three components are all-or-nothing and word overlap between short lists is small, so scores are best
read as a **ranking**, not an absolute percentage.
