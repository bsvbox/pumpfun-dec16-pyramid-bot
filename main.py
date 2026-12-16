#!/usr/bin/env python3
"""Pyramid momentum bot for pumpfun-replay/v2.

Protocol: hello, then batch messages (seq, slot, events, marks, fills,
account); reply one JSON line per batch echoing seq with orders.
Strategy: enter small on confirmed momentum (price up from first sight,
several buys from distinct users), pyramid two adds as price confirms,
exit on stop, take-profit, trailing drop, or time stop. Deterministic.
"""
import sys, json

LAMPORTS = 1_000_000_000
ENTRY = 50_000_000          # 0.05 SOL initial
ADD = 50_000_000            # 0.05 SOL per pyramid add
MAX_POS = 5
STOP = 0.75                 # -25% from average entry price
TAKE = 2.5                  # +150%
TRAIL_ARM = 1.8             # arm trailing after +80%
TRAIL_DROP = 0.65           # sell if 35% below peak
TIME_STOP_SLOTS = 1500      # ~10 minutes
ADD1 = 1.4
ADD2 = 2.0

coins = {}   # mint -> dict(first_price, price, buys, users:set, real_sol, born_slot)
pos = {}     # mint -> dict(entry_price, peak, adds, born_slot, pending)
order_n = 0

def price_of(v_sol, v_tok):
    try:
        vs, vt = int(v_sol), int(v_tok)
    except Exception:
        return 0.0
    return vs / vt if vt > 0 else 0.0

def oid(prefix):
    global order_n
    order_n += 1
    return f"{prefix}{order_n}"

def main():
    out = sys.stdout
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except Exception:
            continue
        t = msg.get("type")
        if t == "hello":
            continue
        if t == "done":
            break
        if t != "batch":
            continue
        seq = msg.get("seq", 0)
        slot = msg.get("slot", 0)
        account = msg.get("account") or {}
        held = {p["mint"]: p for p in account.get("positions", [])}
        cash = int(account.get("cash_lamports", 0))

        for ev in msg.get("events", []):
            mint = ev.get("mint")
            if not mint:
                continue
            p = price_of(ev.get("virtual_sol_reserves", 0),
                         ev.get("virtual_token_reserves", 0))
            c = coins.get(mint)
            if c is None:
                c = coins[mint] = {"first": p, "price": p, "buys": 0,
                                   "users": set(), "real": 0, "born": slot,
                                   "sells": 0}
            if p > 0:
                if c["first"] <= 0:
                    c["first"] = p
                c["price"] = p
            try:
                c["real"] = int(ev.get("real_sol_reserves", 0))
            except Exception:
                pass
            if ev.get("event") == "TradeEvent":
                if ev.get("is_buy"):
                    c["buys"] += 1
                    if ev.get("user"):
                        c["users"].add(ev["user"])
                else:
                    c["sells"] += 1
        for mk in msg.get("marks", []):
            mint = mk.get("mint")
            p = price_of(mk.get("virtual_quote_reserves", 0),
                         mk.get("virtual_token_reserves", 0))
            if mint in coins and p > 0:
                coins[mint]["price"] = p
            elif mint and p > 0:
                coins[mint] = {"first": p, "price": p, "buys": 0,
                               "users": set(), "real": 0, "born": slot,
                               "sells": 0}

        # sync positions with account truth
        for mint in list(pos):
            if mint not in held and slot - pos[mint]["born"] > 10:
                del pos[mint]

        orders = []

        # exits and pyramid adds
        for mint, st in list(pos.items()):
            c = coins.get(mint)
            if not c or c["price"] <= 0 or mint not in held:
                continue
            ratio = c["price"] / st["entry"] if st["entry"] > 0 else 1.0
            st["peak"] = max(st["peak"], ratio)
            sell = False
            if ratio <= STOP:
                sell = True
            elif ratio >= TAKE:
                sell = True
            elif st["peak"] >= TRAIL_ARM and ratio <= st["peak"] * TRAIL_DROP:
                sell = True
            elif slot - st["born"] >= TIME_STOP_SLOTS:
                sell = True
            if sell:
                orders.append({"side": "sell", "client_id": oid("s"),
                               "mint": mint,
                               "token_amount": str(held[mint]["token_amount"]),
                               "max_slippage_bps": 1500})
                del pos[mint]
                continue
            if st["adds"] == 0 and ratio >= ADD1 and cash >= ADD:
                orders.append({"side": "buy", "client_id": oid("a"),
                               "mint": mint, "quote_lamports": str(ADD),
                               "max_slippage_bps": 1000})
                st["adds"] = 1
                cash -= ADD
            elif st["adds"] == 1 and ratio >= ADD2 and cash >= ADD:
                orders.append({"side": "buy", "client_id": oid("a"),
                               "mint": mint, "quote_lamports": str(ADD),
                               "max_slippage_bps": 1000})
                st["adds"] = 2
                cash -= ADD

        # entries: confirmed momentum, small size, up to MAX_POS
        if len(pos) < MAX_POS and cash >= ENTRY:
            cands = []
            for mint, c in coins.items():
                if mint in pos or mint in held:
                    continue
                if c["first"] <= 0 or c["price"] <= 0:
                    continue
                gain = c["price"] / c["first"]
                if gain < 1.35 or gain > 4.0:
                    continue
                if c["buys"] < 6 or len(c["users"]) < 4:
                    continue
                if c["sells"] > c["buys"]:
                    continue
                if not (300_000_000 <= c["real"] <= 60 * LAMPORTS):
                    continue
                if slot - c["born"] > 3000:
                    continue
                cands.append((gain, mint))
            cands.sort(reverse=True)
            for gain, mint in cands:
                if len(pos) >= MAX_POS or cash < ENTRY or len(orders) >= 14:
                    break
                orders.append({"side": "buy", "client_id": oid("b"),
                               "mint": mint, "quote_lamports": str(ENTRY),
                               "max_slippage_bps": 1000})
                pos[mint] = {"entry": coins[mint]["price"], "peak": 1.0,
                             "adds": 0, "born": slot}
                cash -= ENTRY

        out.write(json.dumps({"type": "reply", "seq": seq,
                              "orders": orders[:16]}) + "\n")
        out.flush()

if __name__ == "__main__":
    main()
