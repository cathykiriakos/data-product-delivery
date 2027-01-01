# ADR 0022: The use case's expiry is one column with one meaning in every domain

Date: 2026-12-31
Status: Accepted

## Context

The `use_case` table stores each intake whole and keeps a few columns beside it as projections for listing. One of them was `irb_expiry`, filled from the education fact of that name. ADR 0018 called it an education projection in a shared schema and said it should become a generic column when the manifest next changed; ADR 0020 noted that it was empty for every legal intake, and it was empty for every finance intake too. Nothing read the column back: the use case summary did not carry it, and the policy checks read the intake, not the table. It was a column that only the education pack wrote and that nobody used.

## Decision

1. **The column is `expires_on`.** It is the earliest date on which something the project relies on lapses, and it is computed the same way for every pack: the minimum of the expiry of each data use agreement on the intake and of each expiry fact of the active pack. In education that is the data use agreement or the IRB approval, whichever comes first. In legal and finance it is the agreement, until a pack marks a date fact. `Governance.earliest_expiry()` is the one place that works it out, and both repository implementations call it. The manifest is at version 5.
2. **A pack marks its expiry dates in `facts.yaml`.** A date fact may carry `expiry: true`. The flag means the date is when an authority lapses: an ethics approval, a court order, a licence. Only a date fact may carry it, and the schema refuses it on a choice or text fact. The education pack marks `irb_expiry`; the legal and finance packs mark nothing yet, because neither records a date of its own. A pack that adds one, a protective order's expiry or a licence's renewal date, adds the flag and the column follows with no code change.
3. **The summary carries it.** `UseCaseSummary` gains `expires_on`, so the column is read back as well as written, and the saved projects list has what it needs to show the date or sort by it. The Streamlit app does not show it yet.

## Consequences

- A database set up at manifest version 4 needs `--recreate`, as with every manifest change so far. No shared database exists yet, so nothing is migrated. The intake JSON is unchanged, so a stored intake reloads as before.
- The intake contract is unchanged at 3.0.0. `expiry` is a property of a fact's declaration in the pack, not of its recorded value, so the facts travel exactly as they did.
- The education, legal and finance demos are byte-identical: the column is written to the database and appears in no artifact.
- A policy check that needs the expiry of a specific thing still reads that thing: `irb_current` reads `governance.domain_facts.irb_expiry` and `agreements_current` reads the agreements. `expires_on` is for listing, and it says nothing about which authority lapses first.
