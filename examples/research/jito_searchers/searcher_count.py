"""How many searchers are there, and how many meet on one launch?

Searchers and same-auction buys as in creating_auction.py (24 hours).
"""

from collections import Counter
from statistics import median

import ocd

W_FROM, W_TO = "toDateTime('2026-12-12 12:00:00', 'UTC')", "toDateTime('2026-12-13 12:00:00', 'UTC')"
GOSSIP = "examples/research/jito_searchers/leader_clients_2026-12-13.json"
AUCTIONS = "examples/research/jito_searchers/auction_validators_2026-12-13.json"

rows = ocd.creating_slot_buys(W_FROM, W_TO, GOSSIP, AUCTIONS)
searchers = ocd.searchers(rows)
x = [r for r in rows if r["wallet"] in searchers and ocd.same_auction(r)]
by_wallet = Counter(r["wallet"] for r in x)
per_launch = Counter()
for wallet, mint in {(r["wallet"], r["mint"]) for r in x}:
    per_launch[mint] += 1
launches = {r["mint"] for r in rows if r["slot_kind"] == "BAM auction"}
ocd.show([{
    "searchers": len(searchers), "same_auction_buys": len(x),
    "pct_by_top_10": round(100 * sum(n for _, n in by_wallet.most_common(10)) / len(x), 1),
    "bam_auction_launches": len(launches), "launches_with_a_searcher": len(per_launch),
    "median_searchers_per_launch": median(per_launch.values()), "most_on_one_launch": max(per_launch.values()),
}])
