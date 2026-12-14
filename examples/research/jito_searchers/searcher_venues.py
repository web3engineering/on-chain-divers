"""What else do the searchers trade? Their swaps on 12 Dec 2026 on the DEX tables we index.

Searchers as in creating_auction.py (12 Dec 12:00 to 13 Dec 12:00 UTC).
"""

import ocd

W_FROM, W_TO = "toDateTime('2026-12-12 12:00:00', 'UTC')", "toDateTime('2026-12-13 12:00:00', 'UTC')"
GOSSIP = "examples/research/jito_searchers/leader_clients_2026-12-13.json"
AUCTIONS = "examples/research/jito_searchers/auction_validators_2026-12-13.json"

wallets = sorted(ocd.searchers(ocd.creating_slot_buys(W_FROM, W_TO, GOSSIP, AUCTIONS)))
venues = ocd.query(
    """
    SELECT 'Pump.fun' AS venue, uniqExact(signing_wallet) AS searchers, count() AS swaps
        FROM pumpfun_v2_swaps WHERE block_date_utc = '2026-12-12' AND signing_wallet IN {w:Array(String)}
    UNION ALL SELECT 'PumpSwap', uniqExact(signing_wallet), count()
        FROM pumpswap_all_swaps WHERE block_date_utc = '2026-12-12' AND signing_wallet IN {w:Array(String)}
    UNION ALL SELECT 'Raydium CLMM', uniqExact(signing_wallet), count()
        FROM raydium_clmm_swaps WHERE block_date_utc = '2026-12-12' AND signing_wallet IN {w:Array(String)}
    UNION ALL SELECT 'Raydium LaunchLab', uniqExact(signers[1]), count()
        FROM raydium_launchpad_swaps WHERE block_date_utc = '2026-12-12' AND signers[1] IN {w:Array(String)}
    UNION ALL SELECT 'Meteora DLMM', uniqExact(signing_wallet), count()
        FROM meteora_swaps WHERE block_date = '2026-12-12' AND signing_wallet IN {w:Array(String)}
    UNION ALL SELECT 'Meteora DBC', uniqExact(signer), count()
        FROM meteora_dynamic_bonding_swaps WHERE block_date_utc = '2026-12-12' AND signer IN {w:Array(String)}
    """,
    {"w": wallets},
)
ocd.show(sorted(venues, key=lambda r: -r["swaps"]))
