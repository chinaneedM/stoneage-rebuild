"""Initial Stone for the recovered25 reference new-character profile only.

Do not synthesize a balance for legacy saves, or apply this value to other
versions. Exact original setup member stays local; no balance in CI reports.
"""
from hashlib import sha256
from pathlib import Path
import re

SETUP_BYTES=9715
SETUP_SHA256="b4936c103efb7b3cad359e5c85c7965187306883a68c0be712ece6c374e3b12d"


def parse_gold(raw):
    """Single ASCII GOLD assignment, ignoring comments and unrelated bytes."""
    values=[]
    for line in raw.splitlines():
        key,sep,value=line.split(b"#",1)[0].partition(b"=")
        if not sep or key.strip().upper()!=b"GOLD":
            continue
        token=value.strip()
        if re.fullmatch(rb"[0-9]+",token) is None or len(token)>10:
            raise ValueError("invalid new-character GOLD configuration")
        n=int(token)
        if not 0<=n<=2147483647:
            raise ValueError("new-character GOLD outside signed integer range")
        values.append(n)
    if len(values)!=1:
        raise ValueError("expected exactly one new-character GOLD configuration")
    return values[0]


def load_initial_stone(setup):
    with Path(setup).open("rb") as f:
        raw=f.read(SETUP_BYTES+1)
    if (len(raw),sha256(raw).hexdigest())!=(SETUP_BYTES,SETUP_SHA256):
        raise ValueError("recovered25 initial Stone setup identity mismatch")
    amount=parse_gold(raw)
    if amount<=0:
        raise ValueError("recovered25 source conflicts with positive fresh-start Stone receipt")
    return amount
