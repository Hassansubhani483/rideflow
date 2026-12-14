# RideFlow

A Flask and MySQL coursework application for ride booking and administration.

## Problem and motivation

This Database Systems coursework project explores a Flask and MySQL coursework application for ride booking and administration. The portfolio copy documents the implementation and its limits without claiming production readiness.

## Approach

Server-rendered Flask routes use a MySQL schema, stored procedures and role-based session checks.

**Stack:** Python, Flask, MySQL, Bootstrap.

## Dataset

MySQL schema and stored procedures are included under sql/. The original row-data dump is withheld because its synthetic provenance is unverified. Start with an empty local database.

## Results

Two Flask test-client checks passed: login GET returns 200; unauthenticated dashboard redirects. Python source parses. No live MySQL, TLS or end-to-end booking transaction was tested. See [VALIDATION.md](VALIDATION.md).

## Install and run

Run from the repository root unless the notebook instructions say otherwise. C/POSIX projects target Linux or WSL; install the compiler/development libraries required by the build file. Python projects should use a fresh virtual environment.

```bash
python -m pip install -r requirements.txt
# Configure variables from .env.example in your shell (the file is not auto-loaded).
mysql -u root -p < sql/schema.sql
mysql -u root -p rideflow < sql/procedures.sql
python src/app.py
```

Python requirements specify compatible ranges, not a fully pinned training environment. Only checks in VALIDATION.md have been run; full training and database integration are not implied.

## Project structure

- `.env.example`
- `.gitignore`
- `data /`
- `LICENSE`
- `requirements.txt`
- `results /`
- `sql /`
- `src /`
- `tests /`

## Limitations and future work

Coursework prototype; no production authentication/security audit. Database integration requires a local MySQL instance and suitable records. Original source has a malformed opening docstring; the portfolio copy repairs that syntax without redesigning routes.

TODO: confirm exact dataset release/licensing, team contributions and any missing input files before making new empirical claims. See [AUDIT.md](AUDIT.md).

## Author and course

Hassan Subhani — BS Artificial Intelligence, FAST-NUCES. Course: Database Systems; source: Google Classroom coursework/local submission copies.

[GitHub](https://github.com/Hassansubhani483) · LinkedIn: TODO — provide your verified profile URL.

Original algorithms are retained. Portfolio changes cover packaging, configuration, documentation and checks. Course scaffolding and third-party dependencies retain their original rights; MIT covers original contributions only. Existing AI-assistance disclosures are preserved where available; this portfolio cleanup was AI-assisted. TODO: confirm individual/team roles.
