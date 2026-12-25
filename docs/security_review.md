# First-slice security review — 24 December 2026

Publication is limited to verified source, synthetic tests, configuration and sanitized documentation after the final staged-content review. Confidential inputs and generated output remain local. The user has explicitly authorized the initial sanitized source commit and push to `main`; remaining Release 1.0 development was subsequently authorized; public private-data deployment is prohibited.

## Controls reviewed

- `.gitignore` excludes `private/`, data/output/report directories, client file classes, generated databases/Parquet, credentials and optional source API keys.
- `scripts/check_repository.py` examines both tracked files and nonignored candidate files; it rejects confidential paths/file classes even if force-added. This is run by CI before dependency installation.
- `scripts/security_review.py` checks every existing file below `private/` using Git's ignore matcher, verifies no prohibited file is in the index, and scans candidate file contents and the current database tables/views for known source names, phone numbers and local key bytes. It never prints matching values. The literal TEST name placeholder is excluded because it is not a person and otherwise matches every test command. This targeted scan does not establish absence of every possible form of PII.
- `.dockerignore` allowlists application/test files and adds explicit sensitive-format, private-directory and credential exclusions inside those directories too. Neither `private/` nor generated outputs are sent to the build context. The Docker image is built without client data or keys.
- Docker execution uses a read-only filesystem and read-only input bind mount; output is the sole persistent writable bind mount. Host UID/GID matching permits access to private 0700 directories and 0600 key files without making them world-readable. Test-only containers have no client input mount.
- CI uses synthetic fixtures only, with no client secrets, source files, private databases or artifact upload. GitHub Actions runs on source pushes and must be checked for the published commit; no client data is provided to it.

## Evidence

The local review command is `.venv/bin/python scripts/security_review.py`. Its sanitized evidence is stored only at `private/security_review.json`; run it again immediately before staging any future commit. The source-token scan covers candidate files as well as tracked files. The final publication review also checks staged blob contents, file types, source identifiers and credential patterns before the commit.

Docker image filesystem inspection verifies application contents contain no private data formats, private directory, key file or input mount. Full pipeline checksums/reconciliation are verified again after container execution; input bytes remain unchanged. Build and container test results are recorded in `FIRST_SLICE_STATUS.md`.

Source acquisition receipts contain only public request details and responses and remain ignored. No authentication token, CAPTCHA answer or API key was used or copied into source. The manual market export resolved acquisition without bypassing authentication. Raw source responses and the export remain ignored.

## Remaining gate

Security review does not grant final UAT/production acceptance or authorize public exposure of client data. The user explicitly authorized this initial source publication to `main`; subsequent changes still require appropriate review and authorization. Never force-add client data, private outputs or source keys, including in a private repository.
