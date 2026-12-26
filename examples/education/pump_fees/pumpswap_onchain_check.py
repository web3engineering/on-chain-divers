"""Check our PumpSwap rows against the chain: the trades of the figure, read back from a public RPC.

For every trade we compare token balance changes in the transaction with what the
columns say should have happened:

  pool's quote vault   = +pool_quote_amount + fees_retained_in_pool   (buy)
                         -pool_quote_amount + fees_retained_in_pool   (sell)
  pool's base vault    = -base_token_amount (buy), +base_token_amount (sell)
  paid out in the trade = protocol_fee + coin_creator_fees + cash_back_fees - fees_retained_in_pool
                          (everything that left for Pump.fun, the buyback, the creator or the
                          trader's cashback account before the transaction ended)
"""

import time
from collections import defaultdict

import ocd

SIGNATURES = {
    "yL6XF9PhyqPhEWz7BE9nMj7jTj5jrNxU6zyRECxuBNYVXHovbwKAfsfMAkmdbyJA87FZxBR1maQRNW7sjHEwr7A": "1. v1 buy",
    "4M5n8n5qXNgxKCYBhFG74D4khcfaQAcFhL24uUBFSJUXW2snCHc35fQxNm5jUe5LsZoVgrKrNNoM8AaRZzDppUhf": "2. v2 buy",
    "5cTd6dhvLatzT7WSSr5CVPJ1QMoU7nzS3dwvt2yL2ER1Ky8HBbRtqyYVPtAeL3naRP2z35f9E4Uu2cBZVvepkBW6": "3. cashback sell",
    "3txwQ9upHRKmRArSCL95MCcQc1qCDXQ4wTy4GQtM7nfwCaSid9JgjmSX1dfUQzmBuFdDg6R91nFttFvkbVUedRpj": "4. Holder Rewards buy",
    "2ZHV8BoW9Jcsgv5wmtQmpmUryg9fgssfiLWnsCupHKQ3sEJCxbMPHkGKwJ5LDVe9MSAaXFNKWEj4b6VYiKjzaBox": "5. multi-hop",
}

swaps = ocd.query(
    """
    SELECT signature, hop, direction, pool, base_token, quote_token, user_quote_token_account,
           base_token_amount, pool_quote_amount, fees_retained_in_pool,
           protocol_fee, coin_creator_fees, cash_back_fees
    FROM pumpswap_all_swaps
    WHERE block_date_utc = '2026-12-23' AND signature IN %(signatures)s
    ORDER BY signature, hop
    """,
    {"signatures": list(SIGNATURES)},
)


def get_transaction(signature):
    for attempt in range(6):  # the public RPC limits requests; wait and ask again
        try:
            return ocd.rpc("getTransaction", [signature, {"encoding": "jsonParsed", "maxSupportedTransactionVersion": 1}],
                           url=ocd.ARCHIVE_RPC_URL)
        except Exception:
            time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"could not read {signature}")


def token_changes(tx):
    """(account, owner, mint) -> change of its token balance in this transaction."""
    keys = [k["pubkey"] for k in tx["transaction"]["message"]["accountKeys"]]
    change = defaultdict(int)
    for side, sign in (("preTokenBalances", -1), ("postTokenBalances", 1)):
        for b in tx["meta"][side]:
            change[(keys[b["accountIndex"]], b["owner"], b["mint"])] += sign * int(b["uiTokenAmount"]["amount"])
    return change


rows = []
for signature, trade in SIGNATURES.items():
    tx = get_transaction(signature)
    change = token_changes(tx)
    hops = [s for s in swaps if s["signature"] == signature]
    pools = {s["pool"] for s in hops}
    for s in hops:
        name = trade + (f", hop {s['hop']}" if s["hop"] else "")
        buy = s["direction"] == "B"
        vault_q = sum(v for (a, o, m), v in change.items() if o == s["pool"] and m == s["quote_token"])
        vault_b = sum(v for (a, o, m), v in change.items() if o == s["pool"] and m == s["base_token"])
        paid_out = sum(v for (a, o, m), v in change.items()
                       if v > 0 and m == s["quote_token"] and o not in pools and a != s["user_quote_token_account"])
        expected = [
            ("pool quote vault", vault_q, (1 if buy else -1) * s["pool_quote_amount"] + s["fees_retained_in_pool"]),
            ("pool base vault", vault_b, (-1 if buy else 1) * s["base_token_amount"]),
            ("paid out in the trade", paid_out,
             s["protocol_fee"] + s["coin_creator_fees"] + s["cash_back_fees"] - s["fees_retained_in_pool"]),
        ]
        for check, on_chain, from_table in expected:
            rows.append({"trade": name, "check": check, "on_chain": on_chain, "from_our_columns": from_table,
                         "match": "ok" if on_chain == from_table else "differs"})
    time.sleep(2)

ocd.show(rows)
