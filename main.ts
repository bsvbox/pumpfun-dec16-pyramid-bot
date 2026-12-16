// Pyramid momentum bot for pumpfun-replay/v2.
// hello, then batch messages (seq, slot, events, marks, fills, account);
// reply one JSON line per batch echoing seq with orders.
// Enter small on confirmed momentum, pyramid two adds, exit on stop,
// take-profit, trailing drop, or time stop. Deterministic, paper only.
import * as readline from "node:readline";

const LAMPORTS = 1_000_000_000;
const ENTRY = 200_000_000;
const ADD = 200_000_000;
const MAX_POS = 5;
const STOP = 0.9;
const TAKE = 1.6;
const TRAIL_ARM = 1.8;
const TRAIL_DROP = 0.65;
const TIME_STOP_SLOTS = 450;
const ADD1 = 1.4;
const ADD2 = 2.0;

type Coin = { first: number; price: number; buys: number; sells: number;
              users: Set<string>; real: number; born: number };
type Pos = { entry: number; peak: number; adds: number; born: number };

const coins = new Map<string, Coin>();
const pos = new Map<string, Pos>();
const attempted = new Set<string>();
let orderN = 0;
const oid = (p: string) => `${p}${++orderN}`;

function priceOf(vSol: unknown, vTok: unknown): number {
  const vs = Number(vSol), vt = Number(vTok);
  return vt > 0 && vs > 0 ? vs / vt : 0;
}

const rl = readline.createInterface({ input: process.stdin });
rl.on("line", (line: string) => {
  let msg: any;
  try { msg = JSON.parse(line); } catch { return; }
  if (msg.type === "hello") return;
  if (msg.type === "done") { process.exit(0); }
  if (msg.type !== "batch") return;
  const seq = msg.seq ?? 0;
  const slot = msg.slot ?? 0;
  const account = msg.account ?? {};
  const held = new Map<string, any>(
    (account.positions ?? []).map((p: any) => [p.mint, p]));
  let cash = Number(account.cash_lamports ?? 0);

  for (const ev of msg.events ?? []) {
    const mint = ev.mint;
    if (!mint) continue;
    const p = priceOf(ev.virtual_sol_reserves, ev.virtual_token_reserves);
    let c = coins.get(mint);
    if (!c) {
      c = { first: p, price: p, buys: 0, sells: 0, users: new Set(),
            real: 0, born: slot };
      coins.set(mint, c);
    }
    if (p > 0) { if (c.first <= 0) c.first = p; c.price = p; }
    const real = Number(ev.real_sol_reserves ?? 0);
    if (real > 0) c.real = real;
    if (ev.event === "TradeEvent") {
      if (ev.is_buy) { c.buys++; if (ev.user) c.users.add(ev.user); }
      else c.sells++;
    }
  }
  for (const mk of msg.marks ?? []) {
    const p = priceOf(mk.virtual_quote_reserves, mk.virtual_token_reserves);
    if (!mk.mint || p <= 0) continue;
    const c = coins.get(mk.mint);
    if (c) c.price = p;
    else coins.set(mk.mint, { first: p, price: p, buys: 0, sells: 0,
                              users: new Set(), real: 0, born: slot });
  }

  for (const [mint, st] of [...pos]) {
    if (!held.has(mint) && slot - st.born > 10) pos.delete(mint);
  }

  const orders: any[] = [];

  for (const [mint, st] of [...pos]) {
    const c = coins.get(mint);
    if (!c || c.price <= 0 || !held.has(mint)) continue;
    const ratio = st.entry > 0 ? c.price / st.entry : 1;
    st.peak = Math.max(st.peak, ratio);
    const sell = ratio <= STOP || ratio >= TAKE ||
      (st.peak >= TRAIL_ARM && ratio <= st.peak * TRAIL_DROP) ||
      slot - st.born >= TIME_STOP_SLOTS;
    if (sell) {
      orders.push({ side: "sell", client_id: oid("s"), mint,
                    token_amount: String(held.get(mint).token_amount),
                    max_slippage_bps: 1500 });
      pos.delete(mint);
      continue;
    }
    if (st.adds === 0 && ratio >= ADD1 && cash >= ADD) {
      orders.push({ side: "buy", client_id: oid("a"), mint,
                    quote_lamports: String(ADD), max_slippage_bps: 1000 });
      st.adds = 1; cash -= ADD;
    } else if (st.adds === 1 && ratio >= ADD2 && cash >= ADD) {
      orders.push({ side: "buy", client_id: oid("a"), mint,
                    quote_lamports: String(ADD), max_slippage_bps: 1000 });
      st.adds = 2; cash -= ADD;
    }
  }

  if (pos.size < MAX_POS && cash >= ENTRY) {
    const cands: [number, string][] = [];
    for (const [mint, c] of coins) {
      if (pos.has(mint) || held.has(mint) || attempted.has(mint)) continue;
      if (c.first <= 0 || c.price <= 0) continue;
      const gain = c.price / c.first;
      if (gain < 1.5 || gain > 5.0) continue;
      if (c.buys < 12 || c.users.size < 8) continue;
      if (c.sells > c.buys) continue;
      if (c.real < 25_000_000_000 || c.real > 60 * LAMPORTS) continue;
      if (slot - c.born > 3000) continue;
      cands.push([gain, mint]);
    }
    cands.sort((a, b) => b[0] - a[0]);
    for (const [, mint] of cands) {
      if (pos.size >= MAX_POS || cash < ENTRY || orders.length >= 14) break;
      orders.push({ side: "buy", client_id: oid("b"), mint,
                    quote_lamports: String(ENTRY), max_slippage_bps: 1000 });
      attempted.add(mint);
      pos.set(mint, { entry: coins.get(mint)!.price, peak: 1, adds: 0,
                      born: slot });
      cash -= ENTRY;
    }
  }

  process.stdout.write(JSON.stringify(
    { type: "reply", seq, orders: orders.slice(0, 16) }) + "\n");
});
