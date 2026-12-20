#!/usr/bin/env python3
"""
Local-First SHA-256 Hash-Chained Ledger and File Integrity Engine
Zero-dependency Python CLI for append-only JSONL hash chaining,
SQLite WAL indexing, and deterministic file SHA-256 verification.
"""
import argparse, hashlib, json, os, sqlite3, sys
from datetime import datetime, timezone

GENESIS_HASH = "0" * 64

def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def canonical_json(obj: dict) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)

def hash_file(filepath: str) -> str:
    h = hashlib.sha256()
    with open(filepath, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()

def append_record(ledger_path: str, event_type: str, payload: dict, artifact_path: str = None):
    prev_hash = GENESIS_HASH
    seq = 1
    if os.path.exists(ledger_path) and os.path.getsize(ledger_path) > 0:
        with open(ledger_path, "r", encoding="utf-8") as f:
            lines = [ln.strip() for ln in f if ln.strip()]
            if lines:
                last = json.loads(lines[-1])
                prev_hash = last["record_hash"]
                seq = int(last["seq"]) + 1

    artifact_hash = hash_file(artifact_path) if artifact_path else None
    ts = datetime.now(timezone.utc).isoformat()
    body = {
        "seq": seq,
        "timestamp": ts,
        "event_type": event_type,
        "payload": payload,
        "artifact_hash": artifact_hash,
        "prev_hash": prev_hash,
    }
    record_hash = sha256_bytes(canonical_json(body).encode("utf-8"))
    body["record_hash"] = record_hash

    with open(ledger_path, "a", encoding="utf-8") as f:
        f.write(canonical_json(body) + "\n")
    print(json.dumps({"status": "APPENDED", "seq": seq, "record_hash": record_hash}))

def verify_chain(ledger_path: str):
    if not os.path.exists(ledger_path):
        print(json.dumps({"status": "EMPTY", "valid": True, "records": 0}))
        return
    expected_prev = GENESIS_HASH
    count = 0
    with open(ledger_path, "r", encoding="utf-8") as f:
        for line_num, line in enumerate(f, start=1):
            line = line.strip()
            if not line:
                continue
            rec = json.loads(line)
            if rec.get("prev_hash") != expected_prev:
                raise RuntimeError(f"BROKEN_LINK at line {line_num}")
            check_body = {
                "seq": rec["seq"],
                "timestamp": rec["timestamp"],
                "event_type": rec["event_type"],
                "payload": rec["payload"],
                "artifact_hash": rec.get("artifact_hash"),
                "prev_hash": rec["prev_hash"],
            }
            computed = sha256_bytes(canonical_json(check_body).encode("utf-8"))
            if computed != rec.get("record_hash"):
                raise RuntimeError(f"HASH_MISMATCH at line {line_num}")
            expected_prev = computed
            count += 1
    print(json.dumps({"status": "VERIFIED_OK", "valid": True, "records": count, "tip_hash": expected_prev}))

def build_sqlite_index(ledger_path: str, db_path: str):
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("CREATE TABLE IF NOT EXISTS chain_index(seq INTEGER PRIMARY KEY,timestamp TEXT,event_type TEXT,artifact_hash TEXT,prev_hash TEXT,record_hash TEXT UNIQUE);")
    if os.path.exists(ledger_path):
        with open(ledger_path, "r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    rec = json.loads(line)
                    conn.execute("INSERT OR IGNORE INTO chain_index VALUES(?,?,?,?,?,?);", (rec["seq"], rec["timestamp"], rec["event_type"], rec.get("artifact_hash"), rec["prev_hash"], rec["record_hash"]))
    conn.commit()
    conn.close()
    print(json.dumps({"status": "INDEX_BUILT", "sqlite_db": db_path}))

if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Local-First SHA-256 Hash-Chained Ledger CLI")
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("append")
    a.add_argument("--ledger", default="audit_chain.jsonl")
    a.add_argument("--type", required=True)
    a.add_argument("--data", default="{}")
    a.add_argument("--file", default=None)
    v = sub.add_parser("verify")
    v.add_argument("--ledger", default="audit_chain.jsonl")
    i = sub.add_parser("index")
    i.add_argument("--ledger", default="audit_chain.jsonl")
    i.add_argument("--db", default="audit_index.db")
    args = p.parse_args()
    if args.cmd == "append":
        append_record(args.ledger, args.type, json.loads(args.data), args.file)
    elif args.cmd == "verify":
        verify_chain(args.ledger)
    elif args.cmd == "index":
        build_sqlite_index(args.ledger, args.db)
