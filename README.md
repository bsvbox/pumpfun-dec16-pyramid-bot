# Pyramid Momentum Paper Bot

Deterministic paper-trading bot for the pumpfun-replay/v2 protocol.

Strategy: enter 0.2 SOL on confirmed momentum (price at least +50% from
first sight, at least 12 buys from at least 8 distinct users, sells not
dominating, real reserves between 25 and 60 SOL), pyramid two 0.2 SOL
adds at +40% and +100%, exit on a -10% stop, +60% take-profit, a 35%
trailing drop after +80%, or a 450-slot time stop. At most 5 open
positions. Paper money only.

[![make.fun](https://make.fun/badge/u-bryanphan-pump-fun-6h-paper-sprint-dec-16-46375911.svg)](https://make.fun/bounty/u-bryanphan-pump-fun-6h-paper-sprint-dec-16-46375911)
[![rank](https://make.fun/badge/u-bryanphan-pump-fun-6h-paper-sprint-dec-16-46375911/bsvbox/pumpfun-dec16-pyramid-bot/rank.svg)](https://make.fun/bounty/u-bryanphan-pump-fun-6h-paper-sprint-dec-16-46375911)
[![reward](https://make.fun/badge/u-bryanphan-pump-fun-6h-paper-sprint-dec-16-46375911/bsvbox/pumpfun-dec16-pyramid-bot/reward.svg)](https://make.fun/bounty/u-bryanphan-pump-fun-6h-paper-sprint-dec-16-46375911)

Bounty: [Pump.fun 6H Paper Sprint Dec 16](https://make.fun/bounty/u-bryanphan-pump-fun-6h-paper-sprint-dec-16-46375911)

Run: `node main.ts` reads hello/batch lines on stdin and replies with
one orders line per batch.
