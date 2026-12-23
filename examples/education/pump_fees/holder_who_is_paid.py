"""Holder Rewards of one coin: which traders were ever paid, by how long they held.

Same coin and same payouts as holder_rounds.py. Every wallet that traded the coin on the
bonding curve is put into a group by its longest unbroken holding period.
"""

import json
from collections import defaultdict
from pathlib import Path

import ocd

MINT = "4Sa3HHLyueJiDMNfo9UvQk5qddxxK5jXjazvc1CDpump"

trades = ocd.query("""
    SELECT toUnixTimestamp(block_time) AS time, signing_wallet AS wallet,
        if(direction = 'buy', 1, -1) * toInt64(base_coin_amount) AS tokens
    FROM pumpfun_v2_swaps
    WHERE block_date_utc BETWEEN '2026-12-20' AND '2026-12-23' AND base_coin = %(mint)s AND failed = 0
    ORDER BY slot, tx_idx, ix_idx
""", {"mint": MINT})
last_trade = trades[-1]["time"]

# Longest time each wallet held the coin without going back to zero.
balance, since, longest = defaultdict(int), {}, defaultdict(int)
for trade in trades:
    wallet = trade["wallet"]
    balance[wallet] += trade["tokens"]
    if balance[wallet] > 0:
        since.setdefault(wallet, trade["time"])
    elif wallet in since:
        longest[wallet] = max(longest[wallet], trade["time"] - since.pop(wallet))
for wallet, start in since.items():  # still holding at the end
    longest[wallet] = max(longest[wallet], last_trade - start)

paid = defaultdict(int)
for payout in ocd.sol_gains(json.loads(Path(__file__).with_name("holder_payouts.json").read_text())):
    for wallet, lamports in payout["gains"].items():
        paid[wallet] += lamports

GROUPS = [("under 1 minute", 60), ("1 to 10 minutes", 600), ("10 to 60 minutes", 3600),
          ("1 to 6 hours", 6 * 3600), ("over 6 hours", float("inf"))]
rows = [{"longest_hold": name, "wallets": 0, "ever_paid": 0, "paid_sol": 0.0} for name, _ in GROUPS]
for wallet in balance:
    row = next(row for row, (_, limit) in zip(rows, GROUPS) if longest[wallet] < limit)
    row["wallets"] += 1
    row["ever_paid"] += wallet in paid
    row["paid_sol"] += paid.get(wallet, 0) / 1e9
for row in rows:
    row["pct_paid"] = round(100 * row["ever_paid"] / row["wallets"])
    row["paid_sol"] = round(row["paid_sol"], 2)
ocd.show(rows)
