"""
backtest.py - Soros-style trend-following backtest.

Strategy (long-only):
  - BUY  when the fast moving average is above the slow moving average (uptrend)
  - SELL when the fast moving average drops below the slow one (trend broken), or
  - SELL when the price falls stop_loss % from its highest close since buying
  - After a stop-loss exit, buy back only when the price makes a new 20-day high
    (the trend has proven itself again), as long as the uptrend still holds
Trades happen at the closing price on the day of the signal.
The result is compared with simple buy-and-hold over the same period.
"""
from datetime import timedelta

import numpy as np
import pandas as pd
import yfinance as yf

TRADING_DAYS = 252
REENTRY_WINDOW = 20  # days: after a stop-loss, re-enter on a new 20-day high


# ---------- Data ----------
def get_prices(ticker, start, end=None):
    """Download daily (split/dividend adjusted) closing prices from Yahoo Finance."""
    df = yf.download(ticker, start=start, end=end, progress=False, auto_adjust=True)
    if df.empty:
        raise ValueError(f"No price data found for '{ticker}'. Check the ticker symbol.")
    # Newer yfinance versions return two-level column names; flatten them
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    return df[["Close"]].dropna()


# ---------- Metrics ----------
def compute_metrics(daily_returns, equity, initial_capital):
    """Performance statistics for one equity curve."""
    total_return = equity.iloc[-1] / initial_capital - 1
    years = len(daily_returns) / TRADING_DAYS
    cagr = (1 + total_return) ** (1 / years) - 1 if years > 0 else np.nan
    volatility = daily_returns.std() * np.sqrt(TRADING_DAYS)
    sharpe = (
        daily_returns.mean() / daily_returns.std() * np.sqrt(TRADING_DAYS)
        if daily_returns.std() > 0 else np.nan
    )
    max_drawdown = (equity / equity.cummax() - 1).min()
    return {
        "Final value ($)": equity.iloc[-1],
        "Total return": total_return,
        "CAGR": cagr,
        "Volatility": volatility,
        "Sharpe ratio": sharpe,
        "Max drawdown": max_drawdown,
    }


# ---------- Backtest ----------
def run_backtest(
    ticker="NVDA",
    start="2015-01-01",
    end=None,
    fast=50,
    slow=200,
    stop_loss=0.10,
    cost=0.001,
    initial_capital=10_000,
    prices=None,
):
    """Run the strategy and buy-and-hold on one stock.

    stop_loss: e.g. 0.10 = sell after a 10% fall from the peak (0 or None = no stop-loss)
    cost:      trading cost per buy or sell, e.g. 0.001 = 0.1%
    prices:    optional DataFrame with a 'Close' column (used for testing without internet)

    Returns a dict with:
      data    - daily DataFrame: prices, moving averages, position, equity curves, signals
      trades  - DataFrame with one row per trade
      metrics - DataFrame comparing Strategy vs Buy & Hold
    """
    if fast >= slow:
        raise ValueError("The fast moving average must be shorter than the slow one.")

    start = pd.Timestamp(start)
    if prices is None:
        # Download extra history before 'start' so the moving averages are ready on day one
        warmup_start = start - timedelta(days=int(slow * 1.6) + 10)
        prices = get_prices(ticker, warmup_start, end)

    df = prices[["Close"]].copy()
    df["fast_ma"] = df["Close"].rolling(fast).mean()
    df["slow_ma"] = df["Close"].rolling(slow).mean()
    # Highest close of the previous 20 days (used to confirm a trend has resumed)
    df["recent_high"] = df["Close"].rolling(REENTRY_WINDOW).max().shift(1)
    df = df[df.index >= start].dropna()
    if len(df) < 2:
        raise ValueError("Not enough data in this date range. Try an earlier start date.")

    # --- Walk through each day and decide whether to hold the stock ---
    in_position = False
    wait_for_breakout = False  # True after a stop-loss, until the price makes a new high
    peak = entry_price = entry_date = None
    positions, signals, trades = [], [], []

    for date, row in df.iterrows():
        price = row["Close"]
        uptrend = row["fast_ma"] > row["slow_ma"]
        signal = None

        if not uptrend:
            wait_for_breakout = False  # trend has reset, so a new uptrend counts again
        elif wait_for_breakout and price > row["recent_high"]:
            wait_for_breakout = False  # new high: the uptrend has resumed

        if in_position:
            peak = max(peak, price)
            exit_reason = None
            if stop_loss and price <= peak * (1 - stop_loss):
                exit_reason = "Stop-loss"
                wait_for_breakout = True
            elif not uptrend:
                exit_reason = "Trend reversal"

            if exit_reason:
                in_position = False
                signal = "Sell"
                trades.append({
                    "Entry date": entry_date, "Entry price": entry_price,
                    "Exit date": date, "Exit price": price,
                    "Return": (price / entry_price) * (1 - cost) ** 2 - 1,
                    "Exit reason": exit_reason,
                })
        elif uptrend and not wait_for_breakout:
            in_position = True
            signal = "Buy"
            entry_price = peak = price
            entry_date = date

        positions.append(1 if in_position else 0)
        signals.append(signal)

    # A trade still open on the last day is marked as open
    if in_position:
        last_price = df["Close"].iloc[-1]
        trades.append({
            "Entry date": entry_date, "Entry price": entry_price,
            "Exit date": None, "Exit price": last_price,
            "Return": (last_price / entry_price) * (1 - cost) - 1,
            "Exit reason": "Still open",
        })

    df["position"] = positions
    df["signal"] = signals

    # --- Daily returns and equity curves ---
    df["stock_return"] = df["Close"].pct_change().fillna(0)
    trade_cost = df["position"].diff().abs().fillna(df["position"]) * cost
    # Yesterday's position earns today's return (we bought or sold at yesterday's close)
    df["strategy_return"] = df["position"].shift(1).fillna(0) * df["stock_return"] - trade_cost
    df["buy_hold_return"] = df["stock_return"]
    df.iloc[0, df.columns.get_loc("buy_hold_return")] = -cost  # one purchase on day one

    df["strategy_equity"] = initial_capital * (1 + df["strategy_return"]).cumprod()
    df["buy_hold_equity"] = initial_capital * (1 + df["buy_hold_return"]).cumprod()

    # --- Summary statistics ---
    trades_df = pd.DataFrame(trades)
    closed = trades_df[trades_df["Exit reason"] != "Still open"] if len(trades_df) else trades_df

    strategy = compute_metrics(df["strategy_return"], df["strategy_equity"], initial_capital)
    strategy["Number of trades"] = len(trades_df)
    strategy["Win rate"] = (closed["Return"] > 0).mean() if len(closed) else np.nan
    strategy["Time in market"] = df["position"].mean()

    buy_hold = compute_metrics(df["buy_hold_return"], df["buy_hold_equity"], initial_capital)
    buy_hold["Number of trades"] = 1
    buy_hold["Win rate"] = np.nan
    buy_hold["Time in market"] = 1.0

    metrics = pd.DataFrame({"Strategy": strategy, "Buy & Hold": buy_hold})

    return {
        "ticker": ticker.upper(),
        "data": df,
        "trades": trades_df,
        "metrics": metrics,
        "params": {"fast": fast, "slow": slow, "stop_loss": stop_loss, "cost": cost,
                   "start": start.date(), "end": df.index[-1].date()},
    }


def format_metrics(metrics):
    """Metrics table with readable formatting (percentages, dollars)."""
    pct_rows = ["Total return", "CAGR", "Volatility", "Max drawdown", "Win rate", "Time in market"]
    out = metrics.astype(object).copy()
    for row in out.index:
        for col in out.columns:
            v = metrics.loc[row, col]
            if pd.isna(v):
                out.loc[row, col] = "–"
            elif row in pct_rows:
                out.loc[row, col] = f"{v:.1%}"
            elif row == "Final value ($)":
                out.loc[row, col] = f"${v:,.0f}"
            elif row == "Number of trades":
                out.loc[row, col] = f"{int(v)}"
            else:
                out.loc[row, col] = f"{v:.2f}"
    return out


# ---------- Quick test: python backtest.py ----------
if __name__ == "__main__":
    result = run_backtest("NVDA", start="2015-01-01")
    p = result["params"]
    print(f"\n{result['ticker']} backtest {p['start']} to {p['end']}")
    print(f"Rules: buy when {p['fast']}-day MA > {p['slow']}-day MA, "
          f"sell on trend reversal or {p['stop_loss']:.0%} trailing stop-loss,\n"
          f"re-enter after a stop-loss on a new {REENTRY_WINDOW}-day high\n")
    print(format_metrics(result["metrics"]).to_string())

    trades = result["trades"].copy()
    print(f"\nTrades: {len(trades)} total, showing the last {min(10, len(trades))}")
    if len(trades):
        trades["Return"] = trades["Return"].map("{:.1%}".format)
        trades["Entry price"] = trades["Entry price"].map("{:.2f}".format)
        trades["Exit price"] = trades["Exit price"].map("{:.2f}".format)
        for c in ["Entry date", "Exit date"]:
            trades[c] = pd.to_datetime(trades[c]).dt.date
        print(trades.tail(10).to_string(index=False))