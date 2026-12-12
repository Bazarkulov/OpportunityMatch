# Collectors

`python -m backend.collect` runs every configured source. One failing source does not stop the others;
each run is logged in `collection_runs`.

| Source | Interface | Default boards |
|---|---|---|
| Greenhouse | Public Job Board API | figma, waymo, stripe, robinhood, databricks, coinbase, jumptrading, imc, point72, pinterest, lyft, airbnb, cloudflare, roblox, duolingo, datadog, asana, twitch, brex |
| Lever | Public Postings API | palantir, zoox, xcimer, anybotics, hermeus |
| Curated | `data/curated_opportunities.json` | 20 sample scholarships, fellowships and programs |

Boards are configurable with `GREENHOUSE_BOARDS` and `LEVER_SITES` (comma-separated). The defaults were
chosen because they publish student roles; a board that no longer exists simply reports an error.

## Which job-board postings are kept

A posting is kept when its **title** names a student role (intern, co-op, student, graduate, new grad,
fellow, scholar, research assistant, trainee, apprentice, PhD, early career), unless the title also names a
senior role (senior, staff, principal, manager, director, recruiter, dean) without "intern". Otherwise the
description must say the role itself is for students ("currently enrolled", "currently pursuing",
"expected graduation", "this internship"). Single words in descriptions are not enough, because
experienced-hire postings mention "internship experience" or "new grads welcome".

## Curated file format

Checked by `python -m backend.validation` before it is loaded. In `eligibility`, `null` means "not
published" and `[]` means "no restriction".

```json
{
  "id": "unique-id", "title": "…", "organization": "…", "opportunity_type": "Scholarship",
  "description": "…", "location": "Seoul, South Korea", "remote": false, "deadline": "2027-01-15",
  "source_url": "https://…", "funding": "Full tuition", "sample": true,
  "eligibility": {"degree_levels": ["Bachelor's"], "accepted_majors": [], "nationalities": [],
                  "excluded_nationalities": ["South Korea"], "minimum_gpa": 3.0,
                  "language_requirements": {"English": "Professional Fluency"}},
  "matching": {"required_skills": [], "preferred_skills": [], "fields": ["Engineering"], "keywords": []}
}
```

## Lifecycle

Rows are updated by `(source, external_id)`. A fingerprint of organization, title and location skips the
same job arriving from a second source. Listings that a source stops publishing, and listings whose deadline
has passed, become inactive (hidden, not deleted).

Only public, unauthenticated GET endpoints are used. No login pages, CAPTCHAs or application endpoints.
