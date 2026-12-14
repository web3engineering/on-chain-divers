"""Inside one burst, are trades on the same token ordered by priority fee?

For every pair of neighbouring Pump.fun trades on the same token in the same burst
we check whether the later one bid the same or less (µlamports per compute unit).
A list sorted by priority fee scores 100 %, a random order about 50 %.
Leaders as in tips_by_leader.py. Window: 13 Dec 2026, 08:00-09:00 UTC.
"""

import ocd

T_FROM, T_TO = "toDateTime('2026-12-13 08:00:00', 'UTC')", "toDateTime('2026-12-13 09:00:00', 'UTC')"
GOSSIP = "examples/research/jito_searchers/leader_clients_2026-12-13.json"
AUCTIONS = "examples/research/jito_searchers/auction_validators_2026-12-13.json"

rows = ocd.query(
    f"""
    WITH
        leaders AS ({ocd.leaders_sql(T_FROM, T_TO)}),
        bursts AS ({ocd.bursts_sql(T_FROM, T_TO)}),
        trades AS (
            SELECT slot, tx_idx, any(base_coin) AS mint, any(provided_gas_fee) AS priority
            FROM pumpfun_v2_swaps
            WHERE block_time >= {T_FROM} AND block_time < {T_TO} AND parent_program = ''
            GROUP BY slot, tx_idx
        ),
        neighbours AS (
            SELECT b.slot AS slot, t.priority AS priority,
                lagInFrame(toNullable(t.priority), 1, NULL) OVER (
                    PARTITION BY b.slot, b.burst, t.mint ORDER BY b.tx_idx
                    ROWS BETWEEN 1 PRECEDING AND CURRENT ROW) AS previous
            FROM bursts AS b
            JOIN trades AS t ON t.slot = b.slot AND t.tx_idx = b.tx_idx
        )
    SELECT
        l.client AS leader_client,
        count() AS pairs,
        round(countIf(n.priority <= n.previous) / count() * 100, 1) AS pct_same_or_lower,
        round(countIf(n.priority > n.previous) / count() * 100, 1) AS pct_higher
    FROM neighbours AS n
    JOIN leaders AS l ON l.slot = n.slot
    WHERE n.previous IS NOT NULL
    GROUP BY leader_client
    ORDER BY pct_same_or_lower DESC
    """,
    ocd.client_params(GOSSIP, AUCTIONS),
)
ocd.show(rows)
