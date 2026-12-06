#!/usr/bin/env python3
"""binance-liquidation-alert: how far are your Binance futures positions from
liquidation, and a Telegram message before they get there.

Standard library only (Python 3.8+). Two modes:

  python blalert.py BTCUSDT 52000          watch one liquidation price, no API key
  python blalert.py --positions            read your open positions (API key, used for reading only)

Liquidation on Binance USDⓈ-M futures happens on the mark price, so that is
the price this tool compares against. https://github.com/axeautomate1-ui/binance-liquidation-alert
"""

from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

API = "https://fapi.binance.com"
API_DEMO = "https://demo-fapi.binance.com"   # Binance "Demo Trading" accounts
LEVELS = (0.10, 0.05, 0.02)                  # alert at 10 %, 5 % and 2 % from liquidation
UA = {"User-Agent": "binance-liquidation-alert/1.0"}


# ------------------------------------------------------------------ Binance
def _get(url: str, headers: dict | None = None):
    req = urllib.request.Request(url, headers={**UA, **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        detail = e.read().decode(errors="replace")[:300]
        raise SystemExit(f"Binance answered {e.code}: {detail}")


def mark_prices(base: str) -> dict[str, float]:
    """Mark price of every USDⓈ-M contract, one public call."""
    return {x["symbol"]: float(x["markPrice"]) for x in _get(f"{base}/fapi/v1/premiumIndex")}


def positions(base: str, key: str, secret: str) -> list[dict]:
    """Open positions, read with an API key (Binance requires Enable Futures to read them; this script never trades)."""
    query = urllib.parse.urlencode({"timestamp": int(time.time() * 1000), "recvWindow": 10000})
    sig = hmac.new(secret.encode(), query.encode(), hashlib.sha256).hexdigest()
    rows = _get(f"{base}/fapi/v2/positionRisk?{query}&signature={sig}", {"X-MBX-APIKEY": key})
    out = []
    for p in rows:
        size = float(p["positionAmt"])
        liq = float(p["liquidationPrice"])
        if size == 0:
            continue
        mark = float(p["markPrice"])
        side = "long" if size > 0 else "short"
        out.append({"symbol": p["symbol"], "side": side, "size": abs(size), "mark": mark,
                    "liq": liq, "notional": abs(size) * mark,
                    "leverage": p.get("leverage", ""), "margin": p.get("marginType", ""),
                    "distance": distance(side, mark, liq) if liq > 0 else None})
    return sorted(out, key=lambda r: (r["distance"] is None, r["distance"] or 0))


def distance(side: str, mark: float, liq: float) -> float:
    """How far the mark price must move to reach liq, as a fraction of mark."""
    return (mark - liq) / mark if side == "long" else (liq - mark) / mark


# ------------------------------------------------------------------ alerts
def telegram(text: str) -> None:
    """Send to Telegram if TELEGRAM_TOKEN and TELEGRAM_CHAT_ID are set, else do nothing."""
    token, chat = os.environ.get("TELEGRAM_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if not token or not chat:
        return
    data = urllib.parse.urlencode({"chat_id": chat, "text": text}).encode()
    try:
        urllib.request.urlopen(urllib.request.Request(
            f"https://api.telegram.org/bot{token}/sendMessage", data=data, headers=UA), timeout=20)
    except Exception as e:                       # an alert that fails must not stop the watch
        print(f"  (Telegram failed: {e})", file=sys.stderr)


def level_crossed(d: float) -> int:
    """Index of the tightest level crossed (0 = 10 %, 2 = 2 %), -1 if none."""
    return sum(1 for lv in LEVELS if d <= lv) - 1


def alert(symbol: str, side: str, mark: float, liq: float, d: float) -> None:
    text = (f"{symbol} {side} is {d * 100:.2f}% from liquidation "
            f"(mark {mark:g}, liquidation {liq:g}). Add margin or reduce the position.")
    print("\a  ALERT: " + text)
    telegram("⚠️ " + text)


# ------------------------------------------------------------------ modes
def watch_one(base: str, symbol: str, liq: float, every: int) -> None:
    symbol = symbol.upper()
    marks = mark_prices(base)
    if symbol not in marks:
        raise SystemExit(f"{symbol} is not a Binance USD-M futures contract (e.g. BTCUSDT).")
    side = "long" if liq < marks[symbol] else "short"
    sent = level_crossed(distance(side, marks[symbol], liq))   # do not alert for levels already passed
    print(f"Watching {symbol} {side}, liquidation {liq:g}. Alerts at "
          + ", ".join(f"{lv:.0%}" for lv in LEVELS) + ". Ctrl+C to stop.")
    while True:
        mark = mark_prices(base)[symbol]
        d = distance(side, mark, liq)
        print(f"{time.strftime('%H:%M:%S')}  mark {mark:g}  distance {d * 100:6.2f}%")
        if d <= 0:
            alert(symbol, side, mark, liq, d)
            print("Mark price reached the liquidation price. Stopping.")
            return
        crossed = level_crossed(d)
        if crossed > sent:
            alert(symbol, side, mark, liq, d)
            sent = crossed
        time.sleep(every)


def show_positions(rows: list[dict], warn: float) -> None:
    if not rows:
        print("No open position.")
        return
    print(f"{'symbol':<14}{'side':<7}{'notional':>12}{'mark':>14}{'liq. price':>14}{'distance':>10}  lev")
    for r in rows:
        dist = "-" if r["distance"] is None else f"{r['distance'] * 100:.2f}%"
        flag = "  <-- close" if r["distance"] is not None and r["distance"] <= warn else ""
        lev = f"{'i' if r['margin'] == 'isolated' else ''}{r['leverage']}x"
        print(f"{r['symbol']:<14}{r['side']:<7}{r['notional']:>12,.0f}{r['mark']:>14g}"
              f"{r['liq']:>14g}{dist:>10}  {lev}{flag}")


def watch_positions(base: str, key: str, secret: str, every: int, warn: float, as_json: bool) -> None:
    sent: dict[tuple, int] = {}
    while True:
        rows = positions(base, key, secret)
        if as_json:
            print(json.dumps(rows, indent=2))
        else:
            print(time.strftime("%H:%M:%S"))
            show_positions(rows, warn)
        if not every:
            return
        for r in rows:
            if r["distance"] is None:
                continue
            k = (r["symbol"], r["side"])
            crossed = level_crossed(r["distance"])
            if crossed > sent.get(k, -1):
                alert(r["symbol"], r["side"], r["mark"], r["liq"], r["distance"])
            sent[k] = crossed                     # resets when the position moves away again
        time.sleep(every)


def main() -> None:
    ap = argparse.ArgumentParser(description="Distance to liquidation on Binance USD-M futures, with alerts.")
    ap.add_argument("symbol", nargs="?", help="contract, e.g. BTCUSDT")
    ap.add_argument("liq", nargs="?", type=float, help="your liquidation price (shown on the position in the Binance app)")
    ap.add_argument("--positions", action="store_true",
                    help="read open positions with BINANCE_API_KEY / BINANCE_API_SECRET (used for reading only)")
    ap.add_argument("--watch", type=int, default=0, metavar="SEC", help="with --positions: re-check every SEC seconds and alert")
    ap.add_argument("--every", type=int, default=10, metavar="SEC", help="single-price mode: check interval (default 10)")
    ap.add_argument("--warn", type=float, default=5, metavar="PCT", help="flag positions within PCT %% (default 5)")
    ap.add_argument("--json", action="store_true", help="machine-readable output (with --positions)")
    ap.add_argument("--demo", action="store_true", help="use Binance Demo Trading (demo-fapi.binance.com)")
    a = ap.parse_args()
    try:                                         # show each line at once, even when piped
        sys.stdout.reconfigure(line_buffering=True)
    except AttributeError:
        pass
    base = API_DEMO if a.demo else API
    try:
        if a.positions:
            key, secret = os.environ.get("BINANCE_API_KEY"), os.environ.get("BINANCE_API_SECRET")
            if not key or not secret:
                raise SystemExit("Set BINANCE_API_KEY and BINANCE_API_SECRET (Reading + Futures enabled; the script only reads).")
            watch_positions(base, key, secret, a.watch, a.warn / 100, a.json)
        elif a.symbol and a.liq:
            watch_one(base, a.symbol, a.liq, a.every)
        else:
            ap.print_help()
    except KeyboardInterrupt:
        print()


if __name__ == "__main__":
    main()
