"""Who lands in the same BAM auction as the create?

Launches created in 24 hours on slots that show the BAM auction beat. Every buy attempt
by another wallet released in the same auction as the create, after it, split into:
bundle (inside the creator's Jito bundle); pre-create (wallets that tried to buy some
token before its create); self-snipe (funded by the creator or its funder, or seen on
one creator only); and the rest, searcher (ocd.searchers). For comparison, buys in the
next auction.
"""

import ocd

W_FROM, W_TO = "toDateTime('2026-12-12 12:00:00', 'UTC')", "toDateTime('2026-12-13 12:00:00', 'UTC')"
GOSSIP = "examples/research/jito_searchers/leader_clients_2026-12-13.json"
AUCTIONS = "examples/research/jito_searchers/auction_validators_2026-12-13.json"

rows = ocd.creating_slot_buys(W_FROM, W_TO, GOSSIP, AUCTIONS)
searchers = ocd.searchers(rows)
early = {r["wallet"] for r in rows if r["before_create"]}
auction = [r for r in rows if r["slot_kind"] == "BAM auction"]


def kind(r: dict) -> str | None:
    if r["burst_after_create"] == 1:
        return "5 next auction"
    if r["burst_after_create"] != 0 or r["before_create"]:
        return None
    if r["in_bundle"]:
        return "1 bundle"
    if r["wallet"] in searchers:
        return "4 searcher"
    if r["wallet"] in early:
        return "2 pre-create"
    return "3 self-snipe"


groups: dict[str, list] = {}
for r in auction:
    k = kind(r)
    if k:
        groups.setdefault(k, []).append(r)
ocd.show([{
    "buyer": k[2:], "attempts": len(g), "wallets": len({r["wallet"] for r in g}),
    "launches": len({r["mint"] for r in g}),
    "pct_landed_ok": round(100 * sum(not r["failed"] for r in g) / len(g), 1),
    "pct_with_jito_tip": round(100 * sum(r["tip"] > 0 for r in g) / len(g), 1),
} for k, g in sorted(groups.items())])
