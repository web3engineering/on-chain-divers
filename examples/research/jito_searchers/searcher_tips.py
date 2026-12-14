"""Does a Jito tip decide whether a searcher's same-auction buy lands?

Searchers and same-auction buys as in creating_auction.py (24 hours).
"""

import ocd

W_FROM, W_TO = "toDateTime('2026-12-12 12:00:00', 'UTC')", "toDateTime('2026-12-13 12:00:00', 'UTC')"
GOSSIP = "examples/research/jito_searchers/leader_clients_2026-12-13.json"
AUCTIONS = "examples/research/jito_searchers/auction_validators_2026-12-13.json"

rows = ocd.creating_slot_buys(W_FROM, W_TO, GOSSIP, AUCTIONS)
searchers = ocd.searchers(rows)
x = [r for r in rows if r["wallet"] in searchers and ocd.same_auction(r)]

out = []
for label, group in (("tipped", [r for r in x if r["tip"] > 0]), ("not tipped", [r for r in x if r["tip"] == 0])):
    out.append({"buy": label, "attempts": len(group),
                "pct_landed_ok": round(100 * sum(not r["failed"] for r in group) / len(group), 1)})
ocd.show(out)
