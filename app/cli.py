"""Admin commands.

python -m app.cli create-key --name "Acme Health" --scope read
python -m app.cli revoke-key --name "Acme Health"
"""

import argparse
import sys

from sqlalchemy import update

from app.db import SessionLocal
from app.models import ApiKey
from app.security import hash_key, new_key


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    sub = parser.add_subparsers(dest="command", required=True)

    create = sub.add_parser("create-key", help="Issue a new API key (printed once, never stored)")
    create.add_argument("--name", required=True)
    create.add_argument("--scope", choices=["read", "write"], required=True)

    revoke = sub.add_parser("revoke-key", help="Revoke every key with this name")
    revoke.add_argument("--name", required=True)

    args = parser.parse_args(argv)
    with SessionLocal() as session:
        if args.command == "create-key":
            raw = new_key()
            session.add(ApiKey(name=args.name, key_hash=hash_key(raw), scope=args.scope))
            session.commit()
            print(f"Created {args.scope} key for {args.name}. Store it now, it won't be shown again:\n{raw}")
            return 0

        result = session.execute(update(ApiKey).where(ApiKey.name == args.name).values(revoked=True))
        session.commit()
        if result.rowcount == 0:
            print(f"No keys named {args.name}", file=sys.stderr)
            return 1
        print(f"Revoked {result.rowcount} key(s) for {args.name}")
        return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
