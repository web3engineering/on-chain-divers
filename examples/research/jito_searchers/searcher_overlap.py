"""Do the same searchers meet on the same launches?

For searchers (as in creating_auction.py) with same-auction buys on at least five
launches in 24 hours: every pair, the launches they share, as a share of the launches
of the less active wallet of the two. Top 10 pairs.
"""

from itertools import combinations

import ocd

W_FROM, W_TO = "toDateTime('2026-12-12 12:00:00', 'UTC')", "toDateTime('2026-12-13 12:00:00', 'UTC')"
GOSSIP = "examples/research/jito_searchers/leader_clients_2026-12-13.json"
AUCTIONS = "examples/research/jito_searchers/auction_validators_2026-12-13.json"

rows = ocd.creating_slot_buys(W_FROM, W_TO, GOSSIP, AUCTIONS)
searchers = ocd.searchers(rows)
launches: dict[str, set] = {}
for r in rows:
    if r["wallet"] in searchers and ocd.same_auction(r):
        launches.setdefault(r["wallet"], set()).add(r["mint"])
busy = {w: m for w, m in launches.items() if len(m) >= 5}
pairs = []
for a, b in combinations(sorted(busy), 2):
    shared = len(busy[a] & busy[b])
    if shared:
        pairs.append({"wallet_a": a, "wallet_b": b, "launches_a": len(busy[a]), "launches_b": len(busy[b]),
                      "shared": shared, "overlap_pct": round(100 * shared / min(len(busy[a]), len(busy[b])))})
ocd.show(sorted(pairs, key=lambda p: (-p["overlap_pct"], -p["shared"]))[:10])
