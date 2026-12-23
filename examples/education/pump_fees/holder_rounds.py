"""Holder Rewards of one coin: every payout round, and how long the paid wallets had held.

On a Holder Rewards coin the creator fee of each trade goes to a vault of the coin, and an
operator of Pump.fun pays the vault out to holders from time to time. The payouts are read
from the public RPC (their signatures are in holder_payouts.json), the holdings come from
our table of bonding-curve trades.
"""

import json
import statistics
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import ocd

MINT = "4Sa3HHLyueJiDMNfo9UvQk5qddxxK5jXjazvc1CDpump"

trades = ocd.query("""
    SELECT toUnixTimestamp(block_time) AS time, signing_wallet AS wallet,
        if(direction = 'buy', 1, -1) * toInt64(base_coin_amount) AS tokens,
        quote_coin_amount / base_coin_amount AS price
    FROM pumpfun_v2_swaps
    WHERE block_date_utc BETWEEN '2026-12-20' AND '2026-12-23' AND base_coin = %(mint)s AND failed = 0
    ORDER BY slot, tx_idx, ix_idx
""", {"mint": MINT})

# For every wallet: its token balance after each of its trades, and when it last started from zero.
history = defaultdict(list)
for trade in trades:
    balance, since = history[trade["wallet"]][-1][1:] if history[trade["wallet"]] else (0, None)
    balance += trade["tokens"]
    since = None if balance <= 0 else (since or trade["time"])
    history[trade["wallet"]].append((trade["time"], balance, since))


def holding(wallet: str, at: int) -> tuple[int, int | None]:
    """Token balance of the wallet at a moment, and since when it has held without a break."""
    state = (0, None)
    for time, balance, since in history.get(wallet, []):
        if time > at:
            break
        state = (balance, since)
    return state


# One round is paid in a few transactions within seconds; join them.
rounds = []
for payout in sorted(ocd.sol_gains(json.loads(Path(__file__).with_name("holder_payouts.json").read_text())),
                     key=lambda payout: payout["time"]):
    if not rounds or payout["time"] - rounds[-1]["time"] > 10:
        rounds.append({"time": payout["time"], "paid": {}})
    rounds[-1]["paid"].update(payout["gains"])

rows = []
for round_ in rounds:
    price = [trade["price"] for trade in trades if trade["time"] <= round_["time"]][-1]
    held, share = [], []
    for wallet, lamports in round_["paid"].items():
        balance, since = holding(wallet, round_["time"])
        if balance > 0:
            held.append((round_["time"] - since) / 60)
            share.append(100 * lamports / (balance * price))
    rows.append({
        "round_utc": datetime.fromtimestamp(round_["time"], timezone.utc).strftime("%d %b %H:%M"),
        "paid_sol": round(sum(round_["paid"].values()) / 1e9, 3),
        "wallets_paid": len(round_["paid"]),
        "shortest_hold_min": round(min(held), 1),
        "median_hold_min": round(statistics.median(held)),
        "payout_pct_of_holding": round(statistics.median(share), 2),
    })
ocd.show(rows)
