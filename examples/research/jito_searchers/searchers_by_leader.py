"""Do searchers buy only on BAM? Their buys in creation slots, by the kind of slot.

Searchers as in creating_auction.py. For every launch in 24 hours: whether a searcher
bought in the slot where the token was created (after the create), by slot kind:
'BAM auction' (a validator that runs auctions, in a slot that shows them), 'BAM
fallback' (such a validator in a slot without them), 'Jito' and 'other'.
"""

from statistics import median

import ocd

W_FROM, W_TO = "toDateTime('2026-12-12 12:00:00', 'UTC')", "toDateTime('2026-12-13 12:00:00', 'UTC')"
GOSSIP = "examples/research/jito_searchers/leader_clients_2026-12-13.json"
AUCTIONS = "examples/research/jito_searchers/auction_validators_2026-12-13.json"

rows = ocd.creating_slot_buys(W_FROM, W_TO, GOSSIP, AUCTIONS)
searchers = ocd.searchers(rows)

launches: dict[str, set] = {}
for r in rows:
    launches.setdefault(r["slot_kind"], set()).add(r["mint"])
buys: dict[str, list] = {}
for r in rows:
    if r["wallet"] in searchers and not r["before_create"]:
        buys.setdefault(r["slot_kind"], []).append(r)

total = sum(len(m) for m in launches.values())
out = []
for k in sorted(launches, key=lambda k: -len(launches[k])):
    b = buys.get(k, [])
    tips = [r["tip"] / 1e9 for r in b if r["tip"] > 0]
    out.append({
        "slot_kind": k, "launches": len(launches[k]), "pct_of_launches": round(100 * len(launches[k]) / total, 1),
        "searcher_buys": len(b),
        "pct_launches_with_one": round(100 * len({r["mint"] for r in b}) / len(launches[k]), 2),
        "pct_landed_ok": round(100 * sum(not r["failed"] for r in b) / len(b), 1) if b else None,
        "pct_with_jito_tip": round(100 * len(tips) / len(b), 1) if b else None,
        "median_tip_sol": round(median(tips), 6) if tips else None,
    })
ocd.show(out)
