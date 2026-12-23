"""One buy of a Pump.fun coin that is priced in a token with a 1% transfer fee.

All amounts are in the smallest unit of the quote token. The token program keeps the
transfer fee from every transfer, so Pump.fun asks the buyer to send more.
"""

import ocd

SIGNATURE = "FcT1Ayk7WqW51yu3wLZhh3Lrj8odC37CBvWSJvGGVtABdVufrsWuoVqnztDfXFuGiUhf23oRMwNaVo3cTuAnKie"

tx = ocd.rpc("getTransaction", [SIGNATURE, {"encoding": "jsonParsed", "maxSupportedTransactionVersion": 1}],
             url=ocd.ARCHIVE_RPC_URL)
event = ocd.pump_trade_events(tx)[0]

# What left the buyer's token account, from the token balances before and after.
buyer = event["user"]
balance = {}
for side, sign in (("preTokenBalances", 1), ("postTokenBalances", -1)):
    for entry in tx["meta"][side]:
        if entry["owner"] == buyer and entry["mint"] == event["quote_mint"]:
            balance[side] = int(entry["uiTokenAmount"]["amount"])
sent = balance["preTokenBalances"] - balance["postTokenBalances"]

curve = event["quote_amount"]
rows = [
    {"item": "buyer sent", "amount": sent},
    {"item": "priced on the curve", "amount": curve},
    {"item": f"protocol fee, {event['fee_basis_points']} bps", "amount": event["fee"]},
    {"item": f"holder rewards, {event['holder_rewards_bps']} bps", "amount": event["holder_rewards"]},
    {"item": "transfer fee of the quote token", "amount": event["quote_transfer_fee"]},
    {"item": "sum of the four lines above", "amount": curve + event["fee"] + event["creator_fee"] + event["quote_transfer_fee"]},
]
for row in rows:
    row["pct_of_curve_amount"] = round(100 * row["amount"] / curve, 2)
ocd.show(rows)
