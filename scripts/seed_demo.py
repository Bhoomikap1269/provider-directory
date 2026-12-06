"""Loads a few sample providers and prints one read key and one write key. For local demos only."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import select  # noqa: E402

from app.db import SessionLocal  # noqa: E402
from app.models import ApiKey, Location, Provider  # noqa: E402
from app.security import hash_key, new_key  # noqa: E402

SAMPLES = [
    ("1234567893", "Ana", "Diaz", "MD", "Family Medicine", "IN", "Indianapolis", "46204", True),
    ("1245319599", "Ben", "Okafor", "DO", "Cardiology", "IN", "Carmel", "46032", True),
    ("1003000126", "Carla", "Nguyen", "NP", "Pediatrics", "OH", "Columbus", "43215", False),
]


def main() -> None:
    with SessionLocal() as s:
        for npi, first, last, cred, spec, state, city, zip_code, accepting in SAMPLES:
            if s.scalar(select(Provider).where(Provider.npi == npi)):
                continue
            s.add(
                Provider(
                    npi=npi,
                    first_name=first,
                    last_name=last,
                    credential=cred,
                    specialty=spec,
                    accepting_new_patients=accepting,
                    locations=[
                        Location(address_line1="100 Main St", city=city, state=state, zip=zip_code, is_primary=True)
                    ],
                )
            )
        keys = {}
        for scope in ("read", "write"):
            raw = new_key()
            s.add(ApiKey(name=f"demo {scope}", key_hash=hash_key(raw), scope=scope))
            keys[scope] = raw
        s.commit()
    print(f"Loaded {len(SAMPLES)} sample providers.")
    print(f"Read key:  {keys['read']}")
    print(f"Write key: {keys['write']}")


if __name__ == "__main__":
    main()
