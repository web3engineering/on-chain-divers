"""How much money sits in Ink's DEX pools? The 12 deepest pools at midnight UTC on 23 December 2026.

Uniswap v3, Velodrome Slipstream and Uniswap v4 pools keep liquidity in price ranges. We rebuild
what each pool holds from two things the indexer stores: every liquidity change (which range, how
much) and the pool's last price. Only stablecoins, ETH and kBTC get a USD value, so `liquidity_usd`
is the value of those tokens in the pool. Pools with no swap since 7 December are not counted.
"""

from collections import defaultdict

import ocd

AT = "2026-12-23 00:00:00"
STABLES = ["0x0200c29006150606b650577bbe7b6248f58470c1", "0x2d270e6886d130d724215a266106e6832161eaed",
           "0xe343167631d89b6ffc58b88d6b7fb0228795491d", "0xf1815bd50389c46847f0bda824ec8da914045d14"]
WETH, ETH = "0x4200000000000000000000000000000000000006", "0x0000000000000000000000000000000000000000"
KBTC = "0x73e0c0d45e048d25fc26fa3159b0aa04bfa4db98"

# Last price of every pool, and its two tokens. v4 pools are keyed by (pool id, PoolManager).
pools = ocd.evm_query(f"""
    SELECT s.venue AS venue, s.pool AS pool, s.pool_manager AS manager, toString(s.sqrt_price) AS sqrt_price,
        p.token0 AS token0, p.token1 AS token1
    FROM (
        SELECT venue, pool, pool_manager, argMax(sqrt_price_x96, block_number) AS sqrt_price
        FROM ink.pool_snapshots WHERE block_timestamp <= '{AT}' GROUP BY venue, pool, pool_manager
    ) AS s
    INNER JOIN (
        SELECT pool_address AS pool, '' AS manager, token0, token1 FROM ink.uniswap_v3_pools FINAL
        UNION ALL
        SELECT pool_id, contract_address, currency0, currency1 FROM ink.uniswap_v4_pools FINAL
    ) AS p ON p.pool = s.pool AND p.manager = s.pool_manager
""")

# Net liquidity that starts (+) or ends (-) at each tick of each pool.
ticks = defaultdict(list)
for r in ocd.evm_query(f"""
    SELECT pool, manager, e.1 AS tick, toString(sum(e.2)) AS liquidity_net
    FROM (
        SELECT pool_id AS pool, contract_address AS manager,
            arrayJoin([(tick_lower, liquidity_delta), (tick_upper, -liquidity_delta)]) AS e
        FROM ink.uniswap_v4_liquidity FINAL WHERE block_timestamp < '{AT}'
        UNION ALL
        SELECT pool_address, '', arrayJoin([(tick_lower, liquidity_delta), (tick_upper, -liquidity_delta)])
        FROM ink.uniswap_v3_liquidity FINAL WHERE kind != 'collect' AND block_timestamp < '{AT}'
    )
    GROUP BY pool, manager, tick HAVING sum(e.2) != 0 ORDER BY pool, manager, tick
"""):
    ticks[r["pool"], r["manager"]].append((r["tick"], int(r["liquidity_net"])))

tokens = {r["token"]: r for r in ocd.evm_query(
    "SELECT token_address AS token, any(symbol) AS symbol, any(decimals) AS decimals FROM ink.tokens FINAL GROUP BY token")}
last = ocd.evm_query(f"""
    SELECT median(if(token_in = '{WETH}', amount_out / amount_in, amount_in / amount_out) * 1e12) AS eth_usd
    FROM ink.swaps FINAL
    WHERE block_timestamp >= toDateTime('{AT}') - INTERVAL 1 HOUR AND block_timestamp < '{AT}'
      AND ((token_in = '{WETH}' AND token_out IN {STABLES}) OR (token_out = '{WETH}' AND token_in IN {STABLES}))
""")[0]
btc = ocd.evm_query(f"""
    SELECT median(if(token_in = '{KBTC}', amount_out / amount_in, amount_in / amount_out) * 1e2) AS btc_usd
    FROM ink.swaps FINAL
    WHERE block_timestamp >= toDateTime('{AT}') - INTERVAL 1 HOUR AND block_timestamp < '{AT}'
      AND ((token_in = '{KBTC}' AND token_out IN {STABLES}) OR (token_out = '{KBTC}' AND token_in IN {STABLES}))
""")[0]
usd = {s: 1.0 for s in STABLES} | {WETH: last["eth_usd"], ETH: last["eth_usd"], KBTC: btc["btc_usd"]}


def holdings(sqrt_price: float, pool_ticks: list[tuple[int, int]]) -> tuple[float, float]:
    """Raw amounts of token0 and token1 in a pool: walk the ranges below, around and above the price."""
    amount0 = amount1 = 0.0
    liquidity = 0
    for (tick, net), (next_tick, _) in zip(pool_ticks, pool_ticks[1:]):
        liquidity += net
        low, high = 1.0001 ** (tick / 2), 1.0001 ** (next_tick / 2)
        if sqrt_price <= low:      # range above the price: all token0
            amount0 += liquidity * (1 / low - 1 / high)
        elif sqrt_price >= high:   # range below the price: all token1
            amount1 += liquidity * (high - low)
        else:
            amount0 += liquidity * (1 / sqrt_price - 1 / high)
            amount1 += liquidity * (sqrt_price - low)
    return amount0, amount1


rows = []
by_venue = defaultdict(float)
for p in pools:
    amount0, amount1 = holdings(int(p["sqrt_price"]) / 2**96, ticks[p["pool"], p["manager"]])
    t0, t1 = tokens.get(p["token0"]), tokens.get(p["token1"])
    if not t0 or not t1:
        continue
    value = sum(amount / 10 ** t["decimals"] * usd.get(token, 0)
                for amount, t, token in ((amount0, t0, p["token0"]), (amount1, t1, p["token1"])))
    by_venue[p["venue"]] += value
    rows.append({"pair": f"{t0['symbol']} / {t1['symbol']}", "venue": p["venue"],
                 "liquidity_usd_k": round(value / 1e3),
                 "tokens_valued": "both" if p["token0"] in usd and p["token1"] in usd else "one of two"})

rows.sort(key=lambda r: -r["liquidity_usd_k"])
total = sum(by_venue.values())
summary = [{"pair": f"all {len(rows)} active pools", "venue": "all", "liquidity_usd_k": round(total / 1e3),
            "tokens_valued": ""}]
summary += [{"pair": "all pools", "venue": v, "liquidity_usd_k": round(x / 1e3), "tokens_valued": ""}
            for v, x in sorted(by_venue.items(), key=lambda kv: -kv[1])]
ocd.show(summary + rows[:12])
