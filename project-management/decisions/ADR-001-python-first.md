# ADR-001: Python only for the app

**Date:** 23 December 2026 (recorded the same day)
**Status:** Accepted

## Context

An external proposal recommended Next.js and TypeScript for the front end, FastAPI for the back end, PostgreSQL with pgvector, n8n for workflows, Docker and cloud hosting. The ten tools already existed in standard-library Python.

## Options

| Option | For | Against |
|---|---|---|
| Proposed stack | Familiar keywords for a job search; scales to many users | Needs Node, Docker and a database server installed; could not be run or tested where it was being built; much more to explain |
| FastAPI with SQLite | One `pip install`; a known framework | A dependency to install and keep working for little gain at this size |
| **Standard-library Python (chosen)** | One command to start; nothing to install; all of it testable; the whole app can be read in an afternoon | No keyword value; single user; pages rendered on the server with no rich interaction |

## Decision

Standard-library Python: `http.server` for the app, plain files for data, no packages.

## Consequences

- Anyone with Python can run it, which matters more for a portfolio than scale.
- There is no login and one user at a time. The server listens on 127.0.0.1 only.
- Pages are simple. Interaction beyond links and forms is limited to the two decision pages on the website.

## What would change this decision

- More than one user at a time, or real authentication.
- Documents numbering in the thousands, where rebuilding the index on start would be slow.
- A team maintaining it, for whom a framework's conventions would save time.
