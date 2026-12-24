"""What wallet 6Z91…VtAb made on Pump.fun and PumpSwap in 30 days, 24 Nov to 24 Dec 2026 UTC.

Cash flow in SOL, SOL-quoted trades only. On the bonding curve the amount in the table is the
pool side, so the 1.25% fee is added to buys and taken off sells; on PumpSwap the amount is
what the wallet paid or received. Costs: the transaction fee of every transaction, failed
ones too, and tips, counted as every top-level SOL transfer of at most 0.2 SOL in a
transaction that succeeded (a failed transaction pays no tip).
"""

import ocd

WALLET = "6Z91Dgiz9E44bMW11rQuMBjt1NwwPoQGXFNZieGfVtAb"
WSOL = "So11111111111111111111111111111111111111112"
TIPS = """arraySum(arrayFilter(x -> x <= 200000000, arrayMap(t -> toUInt64OrZero(JSONExtractString(t, 'lamports')),
              JSONExtractArrayRaw(any(top_level_transfers_json)))))"""

curve = ocd.query(
    f"""
    SELECT 'Pump.fun curve' AS venue, count() AS transactions, countIf(bad = 1) AS failed,
        round(sumIf(quote, side = 'buy' AND bad = 0) * 1.0125 / 1e9) AS bought_sol,
        round(sumIf(quote, side = 'sell' AND bad = 0) * 0.9875 / 1e9) AS sold_sol,
        round(sum(fee) / 1e9) AS tx_fees_sol,
        round(sumIf(tips, bad = 0) / 1e9) AS tips_sol
    FROM (
        SELECT slot, tx_idx, any(direction) AS side, max(failed) AS bad, sum(quote_coin_amount) AS quote,
            any(s.fee) AS fee, {TIPS} AS tips
        FROM pumpfun_v2_swaps AS s
        WHERE block_date_utc >= '2026-11-24' AND block_date_utc < '2026-12-24'
          AND signing_wallet = {{wallet:String}} AND quote_coin = {{wsol:String}}
        GROUP BY slot, tx_idx
    )
    """,
    {"wallet": WALLET, "wsol": WSOL},
)
amm = ocd.query(
    f"""
    SELECT 'PumpSwap' AS venue, count() AS transactions, 0 AS failed,
        round(sumIf(quote, side IN ('buy', 'B')) / 1e9) AS bought_sol,
        round(sumIf(quote, side IN ('sell', 'S')) / 1e9) AS sold_sol,
        round(sum(fee) / 1e9) AS tx_fees_sol,
        round(sum(tips) / 1e9) AS tips_sol
    FROM (
        SELECT slot, tx_idx, any(direction) AS side, sum(user_quote_amount) AS quote, any(s.fee) AS fee, {TIPS} AS tips
        FROM pumpswap_all_swaps AS s
        WHERE block_date_utc >= '2026-11-24' AND block_date_utc < '2026-12-24'
          AND signing_wallet = {{wallet:String}} AND quote_token = {{wsol:String}}
        GROUP BY slot, tx_idx
    )
    """,
    {"wallet": WALLET, "wsol": WSOL},
)
price = ocd.query(
    """
    SELECT avg(price_usd) * 1000 AS usd FROM solana_quote_prices
    WHERE quote_token = {wsol:String} AND date >= '2026-11-24' AND date < '2026-12-24'
    """,
    {"wsol": WSOL},
)[0]["usd"]
rows = curve + amm
rows.append({"venue": "Total", **{k: sum(r[k] for r in rows) for k in rows[0] if k != "venue"}})
for r in rows:
    r["net_sol"] = r["sold_sol"] - r["bought_sol"] - r["tx_fees_sol"] - r["tips_sol"]
    r["net_usd"] = round(r["net_sol"] * price / 1000) * 1000
ocd.show(rows)
