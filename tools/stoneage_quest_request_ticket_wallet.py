"""One- and two-ticket debit amounts on disposable PC creation drafts.

These are isolated integer checks. No tax, shop, account, player save or
client message. Underfunded drafts are controls for the debit helper only.
"""
import argparse
from pathlib import Path
import struct

from tools import stoneage_quest_request_ticket_service as service
from tools import stoneage_quest_request_two_birth as birth
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_probe import RAM, STACK, digest, symbols
from tools.stoneage_quest_request_relay import serialize

DEBIT = "__CHAR_DelGold"
STATUS = "_CHAR_send_P_StatusString"
DENIED = "_CHAR_talkToCli"
PRICES = (200, 400)
CONTROLS = (99, 199, 200, 399, 400)
OBS = "5ac73315ad0d8a6f828337080211bfa6ae9abcef18f9ad353a23da56eeabdfd8"


class _Wallet(birth._Birth):
    native_functions = frozenset((DEBIT, birth.GET))

    def visit(self, cpu, pc, size, user):
        if pc in self.allowed:
            return
        ret, a, b, c, d = self.read(cpu.reg_read(self.sp), 5)
        name = self.names.get(pc)
        require(ret in self.allowed, "unreviewed debit site")
        if name == "_sprintf":
            require(RAM + 0x30000 < a <= STACK-32 and c == self.price, "different shortfall")
            self.write(a, b"\0")
        elif name == STATUS:
            require((a, b) == (0, 0x200000), "different status")
        elif name == DENIED:
            require(a == 0 and b == 0xffffffff and not self.string(c) and d == 4, "different denial")
        else:
            raise ValueError("unreviewed debit helper")
        self.notices.append(name)
        cpu.reg_write(self.ax, 0)
        cpu.reg_write(self.sp, cpu.reg_read(self.sp)+4)
        cpu.reg_write(self.ip, ret)

    def observe(self, draft, i, balance, price):
        require(len(draft) == 0x24a4 and struct.unpack_from("<I", draft, 40) == (birth.LIMIT,)
                and struct.unpack_from("<I", draft, 320) == (0,) and price in PRICES, "draft or price")
        self.write(birth.ACTOR, draft)
        self.cpu.mem_write(0x6c63f0, birth._words([birth.ACTOR]))
        self.cpu.mem_write(0x5ab500, birth._words([1]))
        if balance != birth.LIMIT:
            require(i == 3 and balance in CONTROLS, "unauthorized balance control")
            self.write(birth.ACTOR+40, birth._words([balance]))
        self.notices, self.price = [], price
        require(self.call(birth.GET, 0, 9) == balance, "starting balance")
        rc = self.call(DEBIT, 0, 0, 0, price)
        after = self.call(birth.GET, 0, 9)
        actual = bytes(self.cpu.mem_read(birth.ACTOR, len(draft)))
        require(actual == draft[:40] + birth._words([after]) + draft[44:]
                and self.notices == ([STATUS] if rc else ["_sprintf", DENIED]), "unexpected debit effects")
        return [i, balance, price, rc, after]


def _cases():
    for i in range(1, 5):
        for price in PRICES:
            yield i, birth.LIMIT, price
    for balance in CONTROLS:
        for price in PRICES:
            yield 3, balance, price


def _measure(root):
    drafts = {}

    def capture(i, data):
        drafts[i+1] = data

    birth._check(birth._measure(root, capture))
    raw = birth.checked(root, "gmsv.exe", (1897867, birth.EXE_EXPECTED_SHA))
    probe = _Wallet(raw, symbols(raw))
    return [probe.observe(drafts[i], i, b, p) for i, b, p in _cases()]


def _check(rows):
    expected = [[i, b, p, int(b >= p), b-p if b >= p else b] for i, b, p in _cases()]
    require(digest(rows) == OBS and serialize(rows) == serialize(expected), "changed debit")
    return rows


def report(root=None):
    quotes = service.report()
    require({c[5] for c in quotes["checks"] if c[6]} == set(PRICES)
            and all(d["gold"] == birth.LIMIT for d in birth.report()["drafts"]), "price or draft drift")
    rows = _measure(Path(root).resolve()) if root is not None else [
        [i, b, p, int(b >= p), b-p if b >= p else b] for i, b, p in _cases()]
    return dict(schema="stoneage.quest.request-ticket-wallet.r1", actor_sha256=birth.OBS,
                service_sha256=service.OBS, observations_sha256=OBS, carrier_sha256=birth.EXE_EXPECTED_SHA,
                columns=["birth", "initial", "amount", "returned", "remaining"],
                original_drafts=8, balance_controls=10, field79=0, rows=_check(rows),
                limits=dict(tax=False, purchase=False, issued=False, live_cap=False,
                            real_wallet=False, client_send=False, player_write=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    print(serialize(report(cli.parse_args().root)))
