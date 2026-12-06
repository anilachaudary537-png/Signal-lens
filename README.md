# SignalLens

SignalLens turns a candlestick chart screenshot into a structured trade plan: direction, entry window, planned exit, stop-loss, take-profit, position sizing, and the evidence behind the call. It also runs the imported Trading Signal Generator rules on real exchange candles, so you can check the market without a screenshot.

It is a build-free web app. No account or npm install is required. Charts are analyzed in the browser, and your journal stays in this browser's local storage. Crypto live data is fetched through the local server first, with direct Binance and Binance.US fallbacks; forex and metals use the bundled Python proxy because Yahoo Finance does not send CORS headers.

**No model can guarantee a profitable trade. SignalLens is a technical-analysis workspace, not financial advice.**

---

## Run it

### Option 1 - open the files

Open `index.html` in a modern browser (Chrome, Edge, Firefox, or Safari). Screenshot analysis, the journal, and crypto live data work from the file system. Forex and metals live data need the local proxy below because the browser cannot call Yahoo Finance directly.

### Option 2 - built-in server (recommended)

On Windows, double-click `start.bat`. It starts the local server and opens the workspace automatically.

Or from this folder:

```powershell
python serve.py --open
```

`--open` launches the workspace after the server is listening. Without it, open the pages manually:

- Landing page: `http://127.0.0.1:4321/index.html`
- Workspace: `http://127.0.0.1:4321/app.html`

`serve.py` serves the static files and exposes two read-only endpoints, `/api/live/binance` and `/api/live/yahoo`, with symbol/interval allowlists and a short cache. Change the port with `python serve.py 8080`.

A plain `python -m http.server` works for crypto only; forex and metals will show a clear "start `python serve.py`" message.

---

## What it does

### Workspace

- **Overview** - latest engine call, next entry window, open risk, today's focus, recent signals, tracked performance.
- **Live signals** - fetch real OHLCV candles for crypto, forex, and metals, run the ZIP's exact SMA 50 / SMA 200 / RSI 14 / volume rules on the last closed candle, and save the result to the journal. Includes the source's manual calculator and a live alert watchlist.
- **New analysis** - upload, drag-and-drop, or paste a chart screenshot; pick symbol, timeframe, holding horizon, risk %, and account size; optionally set the last price to calibrate the inferred price axis.
- **Signals** - searchable journal with direction/outcome filters, notes, outcome marking, and CSV export.
- **Performance** - win rate, net R, average plan R:R, equity curve, outcome split, direction distribution, and a resolved-trade table. Sample records are excluded by default.
- **Settings** - profile, analysis defaults, live alert preferences, optional AI vision provider, backup import/export, sample removal, and clear-all.

### Trade timing

Every directional result includes a live timing card:

1. **Before entry** - a countdown to the next candle open, the entry window, and a **Mark entered** button.
2. **Entry window open** - the card switches to amber and counts down the remaining window time.
3. **After you mark entered** - the countdown switches to the planned close, showing the close clock time and planned hold. A **Mark outcome** shortcut jumps to the outcome controls.
4. **Window or close passed** - the card reports "Entry missed" or "Exit due" instead of pretending the plan is still live.

The entry timestamp is saved with the signal, appears in the detail drawer and printed plan, and can be undone. This is a manual trade tracker; SignalLens does not connect to a broker or place orders.

### Analysis engine

1. **Vision / extraction** (`vision.js`) - samples the image, finds the plot area, detects the candle palette (with manual override), and reconstructs open/high/low/close for each candle plus a quality score.
2. **Indicators** (`engine.js`, `signals.js`) - EMA 9/21, SMA 50, RSI 14, MACD, ATR, Bollinger Bands, support/resistance, swing structure, and candle formations.
3. **Confluence** (`signals.js`) - scores trend, momentum, patterns, key levels, and candle pressure. Low-confluence setups deliberately return **WAIT** instead of a forced direction.
4. **Classic rule check** (`signals.js`) - the imported rule set from `Trading_Signal_Generator.py`: fast/slow average cross, price versus both averages, RSI bands, volume confirmation, a **BUY / SELL / HOLD** verdict, a risk factor, and confirmation or conflict flags.
5. **Plan** (`signals.js`, `store.js`) - ATR-based stop and target, R:R, hold time from the holding horizon, entry window for the next candle, position size from account risk %, and a confidence/probability estimate.
6. **Presentation** (`chart.js`, `analyze-view.js`, `dashboard.js`) - reconstructed chart with levels, rationale list, indicator snapshot, classic rule card, risk checks, and outcome tracking.

### Classic rule check

The ZIP's Python generator asks for MA 50, MA 200, RSI, volume, and average volume, then applies three rules. SignalLens adapts the same logic to a reconstructed chart window:

- **Averages** - EMA 21 is the fast average and SMA 50 is the slow average. If a chart has fewer than 50 candles, the slow period falls back to 30 then 20. The source rule set uses 50/200 daily averages; screenshots rarely contain 200 candles, so the periods are labeled on the card.
- **Cross** - fast above slow is a **Golden cross**, fast below slow is a **Death cross**. Price versus both averages is shown as a percentage.
- **RSI** - below 70 supports the buy filter; above 70 is treated as overbought and can trigger the sell rule. Zones run from extreme oversold through neutral to extreme overbought. An RSI below 30 is shown in amber as **oversold / bounce risk**, not as a green bullish confirmation, because a deeply oversold reading can snap back against a short.
- **Volume** - when the reconstructed series includes volume, the latest value is compared with the prior 20-candle average. Uploaded screenshots often have no volume pane, so the card states **Volume not visible** and skips that leg instead of inventing data.
- **Verdict** - **BUY** when price is above both averages, RSI is below 70, and volume confirms (if visible). **SELL** when price is below both averages or RSI is above 70. Otherwise **HOLD**.
- **Risk factor** - LOW / MEDIUM / HIGH from RSI extremes, distance from the slow average, and ATR volatility. Risk notes explain the grade.
- **Integration** - the rule verdict does not silently replace the engine call. Agreement adds a small confidence/probability bonus, conflict subtracts confidence and raises a risk flag, and **HOLD** makes no directional vote. The full rule card appears in the result, detail drawer, printed plan, and copied plan.

Every direction - **UP**, **DOWN**, and **WAIT** - uses the same visual language: icon, label, and tone (green, red, amber). WAIT is an intentional no-trade decision, not a missing result.

### Live signals with real market data

**Live signals** covers three market groups:

- **Crypto (26 markets)** - BTC, ETH, SOL, BNB, XRP, DOGE, ADA, AVAX, LINK, DOT, LTC, BCH, TRX, TON, SUI, NEAR, APT, ARB, OP, ATOM, FIL, INJ, SEI, PEPE, SHIB, and PAXG versus USDT. Data comes from Binance's public spot API through the local proxy first, with direct Binance and Binance.US as fallbacks (no key, no account).
- **Forex (14 markets)** - EUR/USD, GBP/USD, USD/JPY, USD/CHF, AUD/USD, USD/CAD, NZD/USD, USD/MXN, USD/ZAR, USD/BRL, USD/CNH, EUR/GBP, EUR/JPY, and EUR/CHF. Data comes from CME FX **futures** through Yahoo Finance and the local proxy. USD-quoted contracts such as the yen are inverted so the chart quotes USD/JPY, not JPY/USD.
- **Metals (6 markets)** - gold, silver, copper, platinum, palladium, and aluminum. Data comes from COMEX/NYMEX/CME **futures** through the same proxy.

Forex and metals are labeled as continuous futures, not spot. Futures can trade at a basis to spot, and contract rolls can create gaps in the candle series and averages. Use the note on the Live signals page and your broker's spot chart as a cross-check.

The engine then runs the source rule set with the real periods instead of the screenshot proxy:

- **SMA 50 and SMA 200** on closed candles, plus RSI 14.
- **Volume** compared with the prior 20 closed candles.
- **Last closed candle only** - the in-progress candle is excluded so RSI and volume are complete, not partial.
- **Source verdict first** - the ZIP's BUY / SELL / HOLD is the primary call. The confluence engine is shown as a second opinion. Agreement adds confidence, conflict warns and hides the engine confidence, and HOLD makes no directional vote.
- **Real plan** - ATR structure stop, fixed risk %, reward multiple, and a UTC-aligned entry window for the next candle open.
- **Entry and close times** - a dedicated panel at the top of the plan shows the exact entry time and planned close time in your local timezone, with the exchange's UTC timestamp underneath. Multi-day holds include the calendar date, so the exit is never just a clock time.
- **Track signal** - saves the live result, plan, source reasons, and timing to the same journal as screenshot analyses.

The **source calculator** takes the ZIP's manual inputs unchanged: symbol, current price, MA 50, MA 200, RSI, volume, and average volume. **Use live values** fills it from the current live signal, and **README example** reproduces the AAPL example (175.50 / 168.25 / 155.75 / 68 / 85M / 75M → BUY, +4.31%, +12.68%, +13.33%, Golden Cross).

Live data depends on exchange availability, Yahoo/proxy access, and your internet connection. The app tries the local proxy first, then direct providers, and automatically retries when the browser comes back online. If a request fails, it shows the provider error and keeps the manual calculator usable. Crypto works with either server; forex and metals require `python serve.py`.

**If live data will not connect:**

- Open the workspace at `http://127.0.0.1:4321/app.html` while `python serve.py` is running. `file://` and plain `python -m http.server` cannot serve the forex/metals proxy.
- Crypto is attempted through the local proxy, then `api.binance.com`, then `api.binance.us`. A VPN, corporate firewall, or regional block can close all three.
- Forex and metals go to Yahoo Finance through the proxy. Rate limits and Yahoo outages are reported separately, and the proxy retries Yahoo's second host automatically.
- Click **Retry** after reconnecting. The manual source calculator works without a connection.

### Live market alerts

In **Settings → Live market alerts**, you can opt in to notifications for watched markets:

- **Watch up to 6 markets** with the **Watch** button on a Live signals plan, or from the watch strip. The selected timeframe is stored with the market.
- **Alert mode** - **On verdict changes** (default) notifies only when the source BUY / SELL / HOLD verdict changes after a closed candle; **On every closed candle** notifies for each new closed candle.
- **Polling interval** - 5, 15, 30, or 60 minutes while the tab is open.
- **Delivery** - in-app notifications always appear in the bell menu and as a toast. **Desktop notifications** require browser permission and are requested only when you click the permission button or turn the desktop switch on.
- **Test notification** sends a test to the bell and, when permission is granted, to the desktop.
- Alerts use the last **closed** candle, so they may arrive a few seconds after the candle closes. The tab must stay open; there is no background service, push server, or broker connection.
- Alert history is stored locally, capped at 50 entries, and is included in the bell badge. **Mark read** clears the unread count.

The first check for a newly watched market establishes a baseline without notifying. Re-enabling alerts also refreshes baselines so old verdicts do not trigger a burst of notifications.

### Optional AI second opinion

In **Settings → AI review**, you can configure any OpenAI-compatible vision endpoint (base URL, model, API key). When enabled, **Analyze** can send the screenshot plus the engine plan to that provider for an independent read.

- Off by default.
- Requires your own key and provider account.
- The key is stored only in this browser's local storage and is redacted from JSON exports.
- Without a configured provider, the app remains fully functional offline.

---

## Project structure

```
index.html                 Landing page
app.html                   Workspace shell (sidebar, topbar, drawer, print report)
serve.py                   Static server + read-only Binance/Yahoo proxy
start.bat                  Windows launcher: starts the server and opens the app
assets/css/styles.css      Shared design system, theme tokens, landing page
assets/css/app.css         Workspace layout, result view, journal, performance, print
assets/js/core.js          Helpers: DOM, formatting, icons, storage, toasts, modal
assets/js/engine.js        Math and indicator primitives
assets/js/signals.js       Confluence scoring, exact source rules, patterns, plan generation
assets/js/live.js          Binance/Yahoo OHLCV fetch, market catalog, exact-rule evaluation, timing
assets/js/live-alerts.js   Watchlist, polling, alert history, browser notifications
assets/js/vision.js        Screenshot pixel analysis and candle reconstruction
assets/js/chart.js         Canvas chart renderers (landing demo, result, drawer)
assets/js/store.js         Local storage, sample seeds, settings, CSV/JSON import-export
assets/js/ai.js            Optional OpenAI-compatible vision client
assets/js/app-core.js      Shared workspace render helpers and route state
assets/js/app.js           Router, chrome, notification center, theme
assets/js/dashboard.js     Overview view
assets/js/live-view.js     Live signals view, watch strip, manual source calculator
assets/js/journal.js       Signals view
assets/js/performance.js   Performance view
assets/js/settings.js      Settings view, live alert preferences, data controls
assets/js/analyze-view.js  Upload and result markup
assets/js/analyze.js       Upload, drop, paste, analysis flow, outcomes, AI review
assets/js/drawer.js        Signal drawer, confirm dialog, printable report
assets/js/landing.js       Landing interactions and live demo
```

No frameworks, bundlers, or runtime dependencies. All scripts are plain ES5-compatible JavaScript loaded with `defer`.

---

## Data and privacy

- Screenshots are processed in the browser and are **not uploaded** by default.
- **Live signals** sends only the selected market and timeframe to Binance (through the local proxy or directly) or to Yahoo Finance through your local proxy (forex/metals). It does not send screenshots, journal records, notes, settings, or API keys.
- The proxies are read-only, run on `127.0.0.1`, and only accept the market symbols, intervals, and ranges the app offers.
- Analysis records, notes, settings, watchlists, alert history, and outcomes are stored in `localStorage` under SignalLens keys.
- Settings → **Export backup** produces JSON with the AI key redacted. **Import** merges by signal ID, preserves your existing key, and skips duplicates.
- **Export CSV** includes the calibrated display price, direction, timing, plan levels, outcome, and R-multiple.
- **Clear all** removes signals and resets settings to defaults. It does not reseed samples automatically.

Because storage is per browser and per origin, the workspace you see at `http://127.0.0.1:4321` is separate from the one at `file://`.

---

## Reading the output honestly

- **The price axis is inferred.** Screenshot pixels do not carry exact prices. Enter the last price to calibrate; otherwise levels are shown in normalized units.
- **An image cannot see everything.** News, spreads, liquidity, order flow, and higher-timeframe context are outside the screenshot. The engine treats missing information as a reason to be cautious.
- **WAIT is a valid result.** It means the evidence does not justify a directional trade at the current candle. The app still shows the range, break triggers, and the next review time.
- **Confidence and probability are estimates** derived from indicator agreement and historical pattern agreement inside the reconstructed series. They are not measured win rates.
- **Live signals are rule output, not a prediction.** The source rules are mechanical: a BUY or SELL says the current closed candle satisfies the rule set, not that price will follow through. The plan's entry is the last closed price used as a reference for the next candle open, and a real fill can differ.
- **Live data is third-party.** Exchange outages, symbol changes, and API limits can block a fetch. The last closed candle timestamp is shown so you can verify freshness; the live price is shown separately and is not the signal price.
- **Forex and metals are futures, not spot.** The app labels them as continuous contracts. Basis to spot, contract rolls, different trading hours, and lower volume can all change the readings. Verify the setup on your broker's instrument before acting.
- **Alerts are reminders, not live orders.** They run only while the tab is open and can be delayed by browser throttling, network latency, or the polling interval. A signal can change before you see the notification.
- **Outcomes are manual.** Mark win, loss, or break-even in the result view, journal, or drawer to build performance stats.
- **Sample signals are illustrative** and excluded from tracked performance by default. The Performance view has an explicit toggle to include them.

---

## Browser support

Modern evergreen browsers. The app uses canvas, CSS custom properties, `localStorage`, and ES5-style scripts. Reduced-motion preferences are respected.

---

## Disclosure

SignalLens is provided for education and workflow support. It does not provide financial advice, execute orders, or guarantee outcomes. Trading involves substantial risk of loss. Verify every level, candle, and time window on your own platform, and never risk capital you cannot afford to lose.
