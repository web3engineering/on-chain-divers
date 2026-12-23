-- The 12 pools with the most volume on Ink, 7 to 22 December 2026.
WITH
    -- USD₮0, USDC, USDG, USDC.e count as $1. WETH and native ETH get the hourly median price of
    -- their swaps against those stablecoins. A swap with neither on one side has no USD value.
    ['0x0200c29006150606b650577bbe7b6248f58470c1', '0x2d270e6886d130d724215a266106e6832161eaed',
     '0xe343167631d89b6ffc58b88d6b7fb0228795491d', '0xf1815bd50389c46847f0bda824ec8da914045d14'] AS stables,
    ['0x4200000000000000000000000000000000000006', '0x0000000000000000000000000000000000000000'] AS eth,
recent AS (
    SELECT * FROM ink.swaps FINAL
    WHERE block_timestamp >= '2026-12-07 00:00:00' AND block_timestamp < '2026-12-23 00:00:00'
),
eth_price AS (
    SELECT toStartOfHour(block_timestamp) AS hour,
        median(if(has(eth, token_in), amount_out / amount_in, amount_in / amount_out) * 1e12) AS eth_usd
    FROM recent
    WHERE (has(eth, token_in) AND has(stables, token_out) AND amount_out > 100e6)
       OR (has(eth, token_out) AND has(stables, token_in) AND amount_in > 100e6)
    GROUP BY hour
),
priced AS (
    SELECT s.*, multiIf(
        has(stables, token_in), amount_in / 1e6,
        has(stables, token_out), amount_out / 1e6,
        has(eth, token_in), amount_in / 1e18 * eth_usd,
        has(eth, token_out), amount_out / 1e18 * eth_usd,
        NULL) AS usd
    FROM recent AS s
    LEFT JOIN eth_price AS p ON p.hour = toStartOfHour(s.block_timestamp)
),
symbols AS (
    SELECT token_address, any(symbol) AS symbol FROM ink.tokens FINAL GROUP BY token_address
)
SELECT concat(any(a.symbol), ' / ', any(b.symbol)) AS pair, venue,
    round(sum(usd) / 1e6, 1) AS volume_usd_m, count() AS swaps,
    uniqExact(transaction_from) AS wallets, round(max(usd) / 1e3) AS largest_swap_usd_k
FROM priced AS p
LEFT JOIN symbols AS a ON a.token_address = least(p.token_in, p.token_out)
LEFT JOIN symbols AS b ON b.token_address = greatest(p.token_in, p.token_out)
GROUP BY venue, pool
ORDER BY volume_usd_m DESC
LIMIT 12
