"""How much SOL do the searchers hold? Balances read from the RPC now.

Searchers as in creating_auction.py (12 Dec 12:00 to 13 Dec 12:00 UTC).
"""

from statistics import median

import ocd

W_FROM, W_TO = "toDateTime('2026-12-12 12:00:00', 'UTC')", "toDateTime('2026-12-13 12:00:00', 'UTC')"
GOSSIP = "examples/research/jito_searchers/leader_clients_2026-12-13.json"
AUCTIONS = "examples/research/jito_searchers/auction_validators_2026-12-13.json"

wallets = sorted(ocd.searchers(ocd.creating_slot_buys(W_FROM, W_TO, GOSSIP, AUCTIONS)))
sol = []
for i in range(0, len(wallets), 100):
    accounts = ocd.rpc("getMultipleAccounts", [wallets[i:i + 100], {"encoding": "base64", "dataSlice": {"offset": 0, "length": 0}}])
    sol += [(a or {}).get("lamports", 0) / 1e9 for a in accounts["value"]]

ocd.show([{
    "searchers": len(sol), "total_sol": round(sum(sol)), "median_sol": round(median(sol), 1),
    "with_10_sol_or_more": sum(v >= 10 for v in sol), "with_100_sol_or_more": sum(v >= 100 for v in sol),
    "largest_sol": round(max(sol)),
}])
