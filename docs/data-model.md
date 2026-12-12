# Data model (PostgreSQL)

Tables are defined in `backend/models.py` (SQLAlchemy ORM) and created with `python -m backend.init_db`.
The equivalent SQL is in `docs/schema.sql` (generated, do not edit by hand).

```text
users ──1:1── student_profiles
  │
  └──1:N── saved_opportunities ──N:1── opportunities

collection_runs   (log of each collection run)
```

| Table | Purpose | Keys and constraints |
|---|---|---|
| `users` | Accounts | UUID primary key; `email` UNIQUE; password stored as salted PBKDF2 hash |
| `student_profiles` | Matching profile | `user_id` UNIQUE (one profile per user), `ON DELETE CASCADE`; CHECK `gpa <= gpa_scale`, `gpa_scale > 0`; lists and languages are JSONB |
| `opportunities` | Listings from all sources | UNIQUE `(source, external_id)`; `fingerprint` index for cross-source duplicates; index on `(active, deadline)`; CHECK `minimum_gpa >= 0` |
| `saved_opportunities` | Junction table: which user saved which listing | UNIQUE `(user_id, opportunity_id)`; both foreign keys `ON DELETE CASCADE` |
| `collection_runs` | Audit log of collection runs | CHECK on `status` |

## Design decisions

- **NULL vs empty list.** In requirement columns, `NULL` means the listing did not publish the requirement
  (eligibility becomes *uncertain*), while `[]` means it explicitly has no restriction.
- **JSONB for lists** (skills, interests, requirements): they are always read together with their row and never
  joined on, so separate tables would add joins without benefit. JSONB keeps them typed and indexable.
- **UUID keys**: ids in URLs cannot be guessed or enumerated.
- **Soft deletion of listings**: a listing that disappears from its source gets `active = false` instead of
  being deleted, so saved items and history stay valid. Listings whose deadline has passed are filtered out
  by every query immediately, and marked inactive at the next collection.
- **Upsert**: collection updates rows by `(source, external_id)` instead of inserting duplicates.
- **Raw text kept** (`raw_source_text`): extracted requirements can be checked against the original posting.
- **Constraints in the database**, not only in the API: invalid GPA values cannot be stored even by a script.

## Feed pipeline

`student profile → eligibility (pass / fail / unknown per rule) → relevance score → ranked feed`

Eligible and uncertain listings appear in the feed. Listings with a failed rule are left out unless
`include_ineligible=true`; the website loads them and shows them, with the failed rule, under the
"Not eligible" filter. Details: `docs/matching.md`.
