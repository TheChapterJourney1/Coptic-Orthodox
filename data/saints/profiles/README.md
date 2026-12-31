# Saint profile data

This directory contains curated Arabic profiles for the Coptic Orthodox "Saint of the Day" feature.

## Data contract

- `index.json` is the local profile registry.
- Every `recordKey` must match an exact record in `data/saints/calendar/index.json`.
- Profiles shown in the daily-saints section must map to records classified as `saint` with `displayInDailySaints: true`.
- Each profile contains sourced sections. A source link is attached to each factual section where possible.
- `reflection` blocks are clearly identified as spiritual readings derived from the cited life or Scripture, not as quotations from a patristic commentary.
- Where sources are brief, the profile stays brief and states that further research is needed. No missing biographical details are invented.
- Distinct saints with similar names or conflicting commemorations are kept separate rather than merged.
- Images are not assigned unless reuse rights and attribution are verified.

## Review status

The current research branch contains the first 100 curated profiles. The registry is still under review and is not published to `main` until the automated build and browser checks pass and the pull request is reviewed.
