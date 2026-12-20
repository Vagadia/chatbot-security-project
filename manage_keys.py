"""Issue, rotate, revoke and list company API keys.

Only a hash of each key is stored in the database; a new key is printed once and cannot be shown again.
The company must already have a policy in policies.json.

Usage: python manage_keys.py add|rotate|revoke <company>
       python manage_keys.py list"""
import json
import secrets
import sys
from pathlib import Path

import db


def main(argv):
    db.init_db()
    command = argv[0] if argv else ""
    if command == "list" and len(argv) == 1:
        for row in db.list_api_keys():
            status = f"revoked {row['revoked_at']}" if row["revoked_at"] else "active"
            print(f"{row['company']:<16} key id {row['key_id']}  created {row['created_at']}  {status}")
        return 0
    if command not in {"add", "rotate", "revoke"} or len(argv) != 2:
        print(__doc__)
        return 2
    company = argv[1]
    policies = json.loads(Path(__file__).with_name("policies.json").read_text(encoding="utf-8"))
    if company not in policies:
        print(f"Unknown company '{company}'. Add its policy to policies.json first.")
        return 1
    if command in {"rotate", "revoke"}:
        print(f"Revoked {db.revoke_api_keys(company)} key(s) for {company}.")
    if command in {"add", "rotate"}:
        key = "csg_" + secrets.token_urlsafe(32)
        db.add_api_key(company, db.hash_api_key(key))
        print(f"New API key for {company}. It is shown only once, so store it safely:\n{key}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
