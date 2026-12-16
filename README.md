# Pyramid Momentum Paper Bot

Deterministic paper-trading bot for the pumpfun-replay/v2 protocol.

Strategy: enter 0.05 SOL on confirmed momentum (price at least +35% from
first sight, at least 6 buys from at least 4 distinct users, sells not
dominating, real reserves between 0.3 and 60 SOL), pyramid two 0.05 SOL
adds at +40% and +100%, exit on a -25% stop, +150% take-profit, a 35%
trailing drop after +80%, or a 1500-slot time stop. At most 5 open
positions. Paper money only.

![make.fun](https://make.fun/badge.svg)

Run: `python3 main.py` reads hello/batch lines on stdin and replies with
one orders line per batch.
