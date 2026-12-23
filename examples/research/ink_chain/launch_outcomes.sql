-- What happened to tokens launched on Ink from 7 to 21 December 2026, by launchpad.
-- peak = the highest price of a swap worth $5 or more, divided by the price of the token's first swap.
-- "with 10 buyers" = at least 10 different wallets bought it; the multiples are over those tokens only.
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
launches AS (
    SELECT token, any(venue) AS launchpad
    FROM ink.launchpad_creations FINAL
    WHERE block_timestamp >= '2026-12-07 00:00:00' AND block_timestamp < '2026-12-22 00:00:00'
    GROUP BY token
),
trades AS (
    SELECT l.launchpad AS launchpad, l.token AS token, p.transaction_from AS wallet, p.usd AS usd,
        p.token_out = l.token AS is_buy, (p.block_number, p.log_index) AS position,
        p.usd / if(is_buy, p.amount_out, p.amount_in) AS price
    FROM priced AS p
    INNER JOIN launches AS l ON l.token = if(p.token_out IN (SELECT token FROM launches), p.token_out, p.token_in)
    WHERE p.usd > 0
),
tokens AS (
    SELECT launchpad, token, uniqExactIf(wallet, is_buy) AS buyers, sum(usd) AS volume,
        maxIf(price, usd >= 5) / argMin(price, position) AS peak,
        argMax(price, position) / maxIf(price, usd >= 5) AS now_vs_peak
    FROM trades GROUP BY launchpad, token
)
SELECT l.launchpad AS launchpad, count() AS launched,
    countIf(t.buyers > 0) AS ever_bought,
    countIf(t.buyers >= 10) AS with_10_buyers,
    round(medianExactIf(t.peak, t.buyers >= 10), 1) AS median_peak_x,
    round(quantileExactIf(0.9)(t.peak, t.buyers >= 10), 1) AS top_10pct_peak_x,
    round(maxIf(t.peak, t.buyers >= 10)) AS best_peak_x,
    round(medianExactIf(t.now_vs_peak, t.buyers >= 10) * 100) AS median_now_pct_of_peak,
    round(sum(t.volume) / 1e3) AS volume_usd_k
FROM launches AS l
LEFT JOIN tokens AS t ON t.token = l.token
GROUP BY launchpad
HAVING with_10_buyers >= 5
ORDER BY launched DESC
