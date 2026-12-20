# Local-First SHA-256 Hash-Chained Ledger & File Integrity Engine

A zero-dependency, offline-first Python command-line tool for creating tamper-evident append-only JSONL audit logs, cryptographic SHA-256 file digests, and SQLite WAL-mode query indexes.

## Key Features
* **Append-Only Cryptographic Chaining:** Every record links `prev_hash` to `record_hash` using canonical sorted-key JSON serialization and SHA-256.
* **Artifact Integrity Binding:** Optionally hashes external files in 64 KB streaming chunks (`--file`) and seals their digest inside the ledger entry.
* **Deterministic Verification:** Re-computes every link from genesis (`0` * 64) to tip to detect modified, deleted, or reordered records.
* **SQLite WAL Indexing:** Materializes verified JSONL chains into a local SQLite database configured with Write-Ahead Logging (`PRAGMA journal_mode=WAL`).

## Quick Start
```bash
# 1. Append a genesis record
python3 hashchain_audit_cli.py append --type "INIT" --data '{"note":"genesis"}'

# 2. Append a record bound to a local file's SHA-256 digest
python3 hashchain_audit_cli.py append --type "RELEASE_SEAL" --file README.md

# 3. Verify full chain integrity
python3 hashchain_audit_cli.py verify

# 4. Build SQLite WAL index
python3 hashchain_audit_cli.py index
```
