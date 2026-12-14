"""Does a Jito tip move a buy ahead of a rival that bid a higher priority fee?

We pair buy attempts on the same token in the same burst of the same slot: one
with a Jito tip of at least 0.0001 SOL (in the transaction or the one right after
it), one without a tip but with a higher priority fee per compute unit. If blocks
were ordered by priority fee alone, the tipped buy would never come first.
`tip_outbids` marks pairs where priority fee + tip, per requested compute unit,
is higher for the tipped buy. Leaders as in tips_by_leader.py. Window: 13 Dec 2026, 08:00-09:00 UTC.
"""

import ocd

T_FROM, T_TO = "toDateTime('2026-12-13 08:00:00', 'UTC')", "toDateTime('2026-12-13 09:00:00', 'UTC')"
GOSSIP = "examples/research/jito_searchers/leader_clients_2026-12-13.json"
AUCTIONS = "examples/research/jito_searchers/auction_validators_2026-12-13.json"

buys = ocd.query(
    f"""
    WITH
        leaders AS ({ocd.leaders_sql(T_FROM, T_TO)}),
        bursts AS ({ocd.bursts_sql(T_FROM, T_TO)}),
        tips AS (
            SELECT slot, tx_idx, sum(amount) AS tip
            FROM jito_tips WHERE block_time >= {T_FROM} AND block_time < {T_TO}
            GROUP BY slot, tx_idx
        )
    SELECT b.slot AS slot, b.tx_idx AS tx_idx, x.burst AS burst, b.base_coin AS mint,
        b.signing_wallet AS wallet, b.provided_gas_fee AS priority, l.client AS leader_client,
        greatest(t0.tip, t1.tip) AS tip,
        b.provided_gas_fee + greatest(t0.tip, t1.tip) * 1e6 / greatest(b.provided_gas_limit, 1) AS paid_per_cu
    FROM pumpfun_v2_swaps AS b
    JOIN bursts AS x ON x.slot = b.slot AND x.tx_idx = b.tx_idx
    JOIN leaders AS l ON l.slot = b.slot
    LEFT JOIN tips AS t0 ON t0.slot = b.slot AND t0.tx_idx = b.tx_idx
    LEFT JOIN tips AS t1 ON t1.slot = b.slot AND t1.tx_idx = b.tx_idx + 1
    WHERE b.block_time >= {T_FROM} AND b.block_time < {T_TO}
      AND b.direction = 'buy' AND b.parent_program = ''
    """,
    ocd.client_params(GOSSIP, AUCTIONS),
)

groups: dict[tuple, list] = {}
for b in buys:
    groups.setdefault((b["slot"], b["burst"], b["mint"]), []).append(b)
counts: dict[tuple, list] = {}
for group in groups.values():
    for t in group:
        if t["tip"] < 100_000:
            continue
        for u in group:
            if u["tip"] == 0 and u["priority"] > t["priority"] and u["wallet"] != t["wallet"]:
                c = counts.setdefault((t["leader_client"], int(t["paid_per_cu"] > u["paid_per_cu"])), [0, 0])
                c[0] += 1
                c[1] += t["tx_idx"] < u["tx_idx"]
ocd.show([{"leader_client": k[0], "tip_outbids": k[1], "pairs": n, "pct_tipped_buy_first": round(100 * first / n, 1)}
          for k, (n, first) in sorted(counts.items())])
