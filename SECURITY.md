# Security

## Supported use

Forgepath's demo path uses synthetic data and a local DuckDB file. It does not
ship credentials. Do not point it at a production warehouse until you have
reviewed the profiles and removed the portfolio guard that requires
`is_synthetic = true`.

## Reporting a vulnerability

Contact the maintainer privately with the subject "Forgepath security".
Describe the impact and a proof of concept. Do not open a public issue for an
unfixed vulnerability.

## What to include

- The command you ran and the target (`dev`, `snowflake`, or `bigquery`).
- Whether any real extract was loaded.
- What an attacker could read or change.

## Secrets

Snowflake passwords and BigQuery key files belong in the environment or a
secret manager. Do not commit them. `.env` is gitignored. `.env.example` lists
the names only.
