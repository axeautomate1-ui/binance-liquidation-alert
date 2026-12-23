# binance-liquidation-alert

**How far are your Binance futures positions from liquidation? And a Telegram message before they get there.** One Python file, standard library only.

```
$ python blalert.py ETHUSDT 1543.82
Watching ETHUSDT short, liquidation 1543.82. Alerts at 10%, 5%, 2%. Ctrl+C to stop.
19:46:49  mark 1442.64  distance   7.01%
19:47:01  mark 1441.88  distance   7.07%
```

```
$ python blalert.py --positions
symbol        side       notional          mark    liq. price  distance  lev
BTCUSDT       long            230       46042.9       30355.1    34.07%  i125x
```

Binance liquidates on the **mark price**, not on the last traded price, so that is the price this tool watches. Your liquidation price also moves: funding, added margin and other cross positions shift it. A stop placed once does not follow it.

## Install

Python 3.8+ and nothing else.

```
git clone https://github.com/axeautomate1-ui/binance-liquidation-alert
cd binance-liquidation-alert
python blalert.py BTCUSDT 52000
```

## Usage

**One liquidation price, no API key.** Copy the liquidation price shown on your position in the Binance app:

```
python blalert.py BTCUSDT 52000              # long or short is detected from the price
python blalert.py ETHUSDT 3900 --every 5     # check every 5 seconds (default 10)
```

It alerts once at 10%, once at 5% and once at 2% from the liquidation price, then stops if the mark price reaches it.

**All your open positions, with an API key.** Binance only lets a key read futures positions when *Enable Futures* is ticked, and that permission also allows futures trading. This script never places, changes or cancels an order: it only reads. Tick *Enable Reading* and *Enable Futures*, leave everything else off (withdrawals, internal transfer, spot and margin), and keep the key on your own machine:

```
export BINANCE_API_KEY=...
export BINANCE_API_SECRET=...
python blalert.py --positions                # table, closest to liquidation first
python blalert.py --positions --watch 30     # re-check every 30 s and alert at 10/5/2 %
python blalert.py --positions --json         # machine-readable
python blalert.py --positions --demo         # Binance Demo Trading account
```

On Windows PowerShell use `$env:BINANCE_API_KEY="..."` instead of `export`.

## Telegram alerts

Set two variables and every alert is also sent to Telegram:

```
export TELEGRAM_TOKEN=123456:ABC...          # from @BotFather
export TELEGRAM_CHAT_ID=123456789            # your chat id
```

Without them, alerts go to the terminal (with a beep).

## What it shows

| column | meaning |
|---|---|
| `mark` | Binance's mark price, the price liquidations are based on |
| `liq. price` | the liquidation price Binance reports for the position right now |
| `distance` | how far the mark price has to move to reach it, as a percentage of mark |
| `lev` | leverage, `i` for isolated margin |

## Safety

Without a key it only calls Binance's public `premiumIndex` endpoint. With a key it only calls `positionRisk`, a read. It never places, changes or cancels an order. Your key is sent to Binance and nowhere else.

## Don't want to keep a terminal open?

[@PerpGuard_Bot](https://t.me/PerpGuard_Bot) on Telegram does the same thing, hosted, for free: send `/alert BTCUSDT 52000` and it messages you at 10%, 5% and 2% from your liquidation price. Nothing to install, no API key.

Run a trading group? Add [@PerpGuard_Bot](https://t.me/PerpGuard_Bot?startgroup=watch) to it and send `/watch BTCUSDT` there: the whole group gets a message when that contract's liquidations spike. [How it works](https://perpguard.com/binance-liquidation-alert-telegram-group).

It can also act instead of only warning: close to liquidation it moves free margin from your Futures wallet into the position so it survives the wick, and only closes part of it as a last resort. It refuses any key that can withdraw, and every order it places is reduce-only. More at [perpguard.com](https://perpguard.com).

*This tool is made by the PerpGuard team. It works on its own and does not require PerpGuard.*

## How to avoid liquidation on Binance Futures (short version)

1. **Know your liquidation price** and keep room between it and the mark price: lower leverage, isolated margin. At 10x a BTCUSDT long is liquidated after a drop of about 9.6%; at 20x after about 4.6%.
2. **Watch the mark price, not the last price.** Binance liquidates on the mark price; set stop-losses to trigger on it too. [Mark price vs last price, live](https://perpguard.com/binance-mark-price).
3. **Add margin before it is too late.** On an isolated position, adding margin moves the liquidation price away without closing anything. [How to add margin, with numbers](https://perpguard.com/binance-add-margin).
4. **Get warned while you are away.** [@PerpGuard_Bot](https://t.me/PerpGuard_Bot) on Telegram messages you at 10%, 5% and 2% from your liquidation price: send `/alert BTCUSDT 52000`. Free, no API key.
5. **Or let it act.** PerpGuard can also add free margin from your Futures wallet to the position automatically, and close it just before Binance would if nothing is left. Its API key can never withdraw. [Full guide](https://perpguard.com/binance-avoid-liquidation) · [en français](https://perpguard.com/fr/eviter-la-liquidation-binance).

## Further reading

- [Binance liquidation map, live](https://perpguard.com/binance-liquidation-map): estimated price levels where the next longs and shorts would be liquidated ([BTC](https://perpguard.com/binance-liquidation-map/BTCUSDT), [ETH](https://perpguard.com/binance-liquidation-map/ETHUSDT), [SOL](https://perpguard.com/binance-liquidation-map/SOLUSDT)); [open-source version](https://github.com/axeautomate1-ui/binance-liquidation-map)
- [How to add margin to a Binance Futures position](https://perpguard.com/binance-add-margin), and how far it moves the liquidation price
- [Stop-loss or liquidation: what each one costs](https://perpguard.com/binance-stop-loss-vs-liquidation)
- [Mark price vs last price, live: the price Binance liquidates on](https://perpguard.com/binance-mark-price)
- [Liquidated before your liquidation price?](https://perpguard.com/binance-liquidated-before-liquidation-price) Mark price, wrong chart, moving liquidation price
- [Binance margin call: what it means](https://perpguard.com/binance-margin-call)
- [Auto add margin to isolated positions (Python script, no dependencies)](https://gist.github.com/axeautomate1-ui/5ea91a7aff74c61eadba1046439c0f86): tops up the margin when the mark price gets close to the liquidation price, tested on the Binance demo
- [What Binance actually charges at liquidation (measured)](https://gist.github.com/axeautomate1-ui/07c33fdd830e722c8dfe0a5fc41f06a9): the clearance fee is capped at the margin left, so the position loses all of it
- [Best Binance liquidation alerts compared](https://perpguard.com/best-binance-liquidation-alert): six ways to be warned before liquidation, mark price or last price, warn or act

## License

MIT
