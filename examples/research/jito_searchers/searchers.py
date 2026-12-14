"""The 15 most active searchers.

Searchers and same-auction buys as in creating_auction.py (24 hours). For each: its
same-auction buys, how many landed and carried a Jito tip, its tips, the creators it hit,
and all its buys in creation slots by slot kind.
"""

import ocd

W_FROM, W_TO = "toDateTime('2026-12-12 12:00:00', 'UTC')", "toDateTime('2026-12-13 12:00:00', 'UTC')"
GOSSIP = "examples/research/jito_searchers/leader_clients_2026-12-13.json"
AUCTIONS = "examples/research/jito_searchers/auction_validators_2026-12-13.json"

rows = ocd.creating_slot_buys(W_FROM, W_TO, GOSSIP, AUCTIONS)
searchers = ocd.searchers(rows)
stats: dict[str, dict] = {}
for r in rows:
    if r["wallet"] not in searchers or r["before_create"]:
        continue
    s = stats.setdefault(r["wallet"], {"same_auction": 0, "ok": 0, "tipped": 0, "tips": 0, "creators": set(),
                                       "on_bam_auction": 0, "on_other_slots": 0})
    s["on_bam_auction" if r["slot_kind"] == "BAM auction" else "on_other_slots"] += 1
    if ocd.same_auction(r):
        s["same_auction"] += 1
        s["ok"] += not r["failed"]
        s["tipped"] += r["tip"] > 0
        s["tips"] += r["tip"]
        s["creators"].add(r["creator"])

top = sorted(stats.items(), key=lambda kv: (-kv[1]["same_auction"], kv[0]))[:15]
ocd.show([{
    "wallet": w, "same_auction_buys": s["same_auction"],
    "pct_ok": round(100 * s["ok"] / s["same_auction"]), "pct_tipped": round(100 * s["tipped"] / s["same_auction"]),
    "tips_sol": round(s["tips"] / 1e9, 4), "creators": len(s["creators"]),
    "creation_slot_buys_bam_auction": s["on_bam_auction"], "creation_slot_buys_other": s["on_other_slots"],
} for w, s in top])
