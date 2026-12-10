# Changelog

## 1.0.1

Documentation only. No change to credit rules, the simulator, or the marts.

- README rewritten for a recruiter skim and an engineer read: plain-English
  opening, data flow with file names, synthetic-data notes, reproduce
  commands next to the measured numbers, decisions, limitations, and a glossary.
- `docs/decisions.md` records the choices that are easy to "fix" and shouldn't be.
- Why-comments on the residue rule, the W-shape fallback, Shapley clipping,
  identity priority, and why ad clicks have no cookie.

## 1.0.0

First public slice of Forgepath for the fictional company Lumenforge.

- Synthetic fiscal year of ads, web, webinars, sequencer events, SDR meetings,
  and CRM opportunities, generated from seed 42.
- dbt on DuckDB, with Snowflake and BigQuery profiles and dispatched SQL.
- Identity stitching on email, cookie, gclid, and LinkedIn click id, rolled to
  the account.
- Sourced and influenced windows at 90, 180, and 365 days.
- First-touch, last-touch, linear, U-shaped, W-shaped, and time decay
  (half-lives 7, 14, 30) in SQL.
- Markov removal effect and Shapley in Python, normalised so every model
  reconciles to closed-won revenue and created pipeline.
- Channel unit economics: CAC, ROAS, cost per opportunity, payback.
- Streamlit view with a model switcher and a budget what-if.
- Tests: pytest, dbt singular tests, ruff, sqlfluff. `make demo` runs offline.
