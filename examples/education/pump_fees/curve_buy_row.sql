-- The same buy in pumpfun_v2_swaps. quote_coin_amount is the amount priced on the curve,
-- before fees. The table has no column for the protocol and creator fee, so we
-- compute them: each fee is rounded up on its own.
SELECT
    quote_coin_amount                      AS curve_lamports,
    toUInt64(ceil(curve_lamports * 95 / 10000)) AS protocol_fee,
    toUInt64(ceil(curve_lamports * 30 / 10000)) AS creator_fee,
    holder_rewards,
    block0_fee,
    curve_lamports + protocol_fee + creator_fee AS paid_to_pump,
    fee                                    AS network_fee
FROM pumpfun_v2_swaps
WHERE block_date_utc = '2026-12-23'
  AND signature = 'te9NQaMn3jc5ZVsVU8e3kMMjxMzHPSFxVA7cmvgTKAJ27nqjcfrz1eTRZEzd9Xg3fi1oj8FoSepRp37SRcTmsU3'
