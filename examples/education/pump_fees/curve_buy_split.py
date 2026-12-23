"""Where the SOL of one Pump.fun buy went, lamport by lamport.

The transaction is read from a public RPC. The fee numbers come from the TradeEvent that
the Pump.fun program writes into the log, the rest from the balance changes.
"""

import ocd

SIGNATURE = "te9NQaMn3jc5ZVsVU8e3kMMjxMzHPSFxVA7cmvgTKAJ27nqjcfrz1eTRZEzd9Xg3fi1oj8FoSepRp37SRcTmsU3"

tx = ocd.rpc("getTransaction", [SIGNATURE, {"encoding": "jsonParsed", "maxSupportedTransactionVersion": 1}],
             url=ocd.ARCHIVE_RPC_URL)
event = ocd.pump_trade_events(tx)[0]

# The buyer is the first account. Its balance change is everything the trade cost.
paid = tx["meta"]["preBalances"][0] - tx["meta"]["postBalances"][0]
network = tx["meta"]["fee"]
curve = event["quote_amount"]            # what the bonding curve prices the tokens at
protocol = event["fee"]                  # Pump.fun, includes the buyback part
creator = event["creator_fee"]           # the creator, or the holders on a Holder Rewards coin
others = paid - network - curve - protocol - creator   # paid outside Pump.fun: terminal, tips

rows = [
    {"item": "buyer paid in total", "lamports": paid},
    {"item": "priced on the curve", "lamports": curve},
    {"item": f"protocol fee, {event['fee_basis_points']} bps", "lamports": protocol},
    {"item": "  of it: buyback", "lamports": event["buyback_fee"]},
    {"item": f"creator fee, {event['creator_fee_basis_points']} bps", "lamports": creator},
    {"item": "  of it: holder rewards", "lamports": event["holder_rewards"]},
    {"item": "network fee", "lamports": network},
    {"item": "other receivers (trading terminal)", "lamports": others},
]
for row in rows:
    row["pct_of_curve_amount"] = round(100 * row["lamports"] / curve, 2)
ocd.show(rows)
