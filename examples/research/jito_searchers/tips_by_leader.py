"""Who builds the slots, and how much Jito tip is paid in them, from 12 Dec 12:00 to 13 Dec 12:00 UTC.

A tip is a plain SOL transfer to one of Jito's tip accounts, so it is paid whoever
builds the block. Only Jito-based leaders run the block engine that sells bundles. BAM = validators
that run 40 ms auctions, measured from shreds (auction_validators.py); Jito =
Jito-Solana in gossip on 13 Dec 2026 without auctions; other = everyone else.
"""

import ocd

GOSSIP = "examples/research/jito_searchers/leader_clients_2026-12-13.json"
AUCTIONS = "examples/research/jito_searchers/auction_validators_2026-12-13.json"

rows = ocd.query(
    f"""
    WITH
        toDateTime('2026-12-12 12:00:00', 'UTC') AS day_from,
        toDateTime('2026-12-13 12:00:00', 'UTC') AS day_to,
        leaders AS ({ocd.leaders_sql("day_from", "day_to")}),
        tips AS (
            SELECT slot, count() AS tips, sum(amount) AS lamports, groupUniqArray(sender) AS senders
            FROM jito_tips
            WHERE block_time >= day_from AND block_time < day_to
            GROUP BY slot
        )
    SELECT
        l.client AS leader_client,
        count() AS slots,
        round(count() / sum(count()) OVER () * 100, 1) AS pct_of_slots,
        sum(t.tips) AS tips,
        round(sum(t.lamports) / 1e9, 1) AS tips_sol,
        round(sum(t.lamports) / sum(sum(t.lamports)) OVER () * 100, 1) AS pct_of_tips_sol,
        round(sum(t.lamports) / count() / 1e9, 5) AS sol_per_slot,
        length(groupUniqArrayArray(t.senders)) AS tip_senders
    FROM leaders AS l
    LEFT JOIN tips AS t ON t.slot = l.slot
    GROUP BY leader_client
    ORDER BY tips_sol DESC
    """,
    ocd.client_params(GOSSIP, AUCTIONS),
)
ocd.show(rows)
