"""Does each searcher tip the same way every time?

For searchers (as in creating_auction.py) with at least three same-auction buys in 24
hours: how many always tip, never tip or tip only sometimes, the spread of the tips, and
how far one wallet's largest tip is from its smallest.
"""

from statistics import median, quantiles

import ocd

W_FROM, W_TO = "toDateTime('2026-12-12 12:00:00', 'UTC')", "toDateTime('2026-12-13 12:00:00', 'UTC')"
GOSSIP = "examples/research/jito_searchers/leader_clients_2026-12-13.json"
AUCTIONS = "examples/research/jito_searchers/auction_validators_2026-12-13.json"

rows = ocd.creating_slot_buys(W_FROM, W_TO, GOSSIP, AUCTIONS)
searchers = ocd.searchers(rows)
tips_by_wallet: dict[str, list] = {}
for r in rows:
    if r["wallet"] in searchers and ocd.same_auction(r):
        tips_by_wallet.setdefault(r["wallet"], []).append(r["tip"] / 1e9)

busy = [t for t in tips_by_wallet.values() if len(t) >= 3]
paid = sorted(v for t in tips_by_wallet.values() for v in t if v > 0)
deciles = quantiles(paid, n=10)
spread = [max(t) / min(v for v in t if v > 0) for t in busy if sum(v > 0 for v in t) >= 2]
ocd.show([{
    "searchers_3_plus_buys": len(busy),
    "always_tip": sum(all(v > 0 for v in t) for t in busy),
    "never_tip": sum(all(v == 0 for v in t) for t in busy),
    "sometimes": sum(any(v > 0 for v in t) and not all(v > 0 for v in t) for t in busy),
    "tip_p10_sol": round(deciles[0], 6),
    "tip_median_sol": round(median(paid), 6),
    "tip_p90_sol": round(deciles[-1], 6),
    "tip_max_sol": round(paid[-1], 4),
    "median_max_to_min": round(median(spread), 1) if spread else None,
}])
