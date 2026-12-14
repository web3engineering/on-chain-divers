"""Who funded the searchers? The first SOL transfer into each empty searcher wallet.

Searchers as in creating_auction.py (12 Dec 12:00 to 13 Dec 12:00 UTC). Our funding
table keeps about 30 days, so older wallets show no funder. A funder that sent SOL to
10,000+ new wallets in those days is counted as an exchange; otherwise as a rich wallet
(1,000+ SOL now) or a small wallet.
"""

import ocd

W_FROM, W_TO = "toDateTime('2026-12-12 12:00:00', 'UTC')", "toDateTime('2026-12-13 12:00:00', 'UTC')"
GOSSIP = "examples/research/jito_searchers/leader_clients_2026-12-13.json"
AUCTIONS = "examples/research/jito_searchers/auction_validators_2026-12-13.json"

wallets = sorted(ocd.searchers(ocd.creating_slot_buys(W_FROM, W_TO, GOSSIP, AUCTIONS)))
funders = ocd.query(
    """
    WITH first AS (
        SELECT dst_wallet AS wallet, argMin(src_wallet, (slot, tx_idx)) AS funder
        FROM indexer3_sol_fundings
        WHERE dst_wallet IN {w:Array(String)} AND dst_pre_balance = 0
        GROUP BY dst_wallet
    )
    SELECT f.wallet AS wallet, f.funder AS funder, ifNull(o.fan_out, 0) AS fan_out
    FROM first AS f
    LEFT JOIN (
        SELECT src_wallet, uniqExact(dst_wallet) AS fan_out
        FROM indexer3_sol_fundings
        WHERE src_wallet GLOBAL IN (SELECT funder FROM first) AND dst_pre_balance = 0
        GROUP BY src_wallet
    ) AS o ON o.src_wallet = f.funder
    """,
    {"w": wallets},
)

addresses = sorted({r["funder"] for r in funders})
funder_sol = {}
for i in range(0, len(addresses), 100):
    chunk = addresses[i:i + 100]
    accounts = ocd.rpc("getMultipleAccounts", [chunk, {"encoding": "base64", "dataSlice": {"offset": 0, "length": 0}}])
    funder_sol.update({a: (acc or {}).get("lamports", 0) / 1e9 for a, acc in zip(chunk, accounts["value"])})

kinds: dict[str, list] = {}
for r in funders:
    kind = ("exchange" if r["fan_out"] >= 10_000
            else "rich wallet" if funder_sol[r["funder"]] >= 1_000 else "small wallet")
    kinds.setdefault(kind, []).append(r["funder"])
out = [{"first_funder": k, "searchers": len(v), "distinct_funders": len(set(v))}
       for k, v in sorted(kinds.items(), key=lambda kv: -len(kv[1]))]
out.append({"first_funder": "not in table", "searchers": len(wallets) - len(funders), "distinct_funders": None})
ocd.show(out)
