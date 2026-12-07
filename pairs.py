"""
pairs.py - Pairs trading: cointegration test + the professor's pairs trading model.

1. Cointegration (Engle-Granger, statsmodels coint): do two prices move together so
   that their spread keeps returning to its mean? p-value < 0.05 = cointegrated.
2. Pairs trading model (exactly as in the course notebook):
   - Hedge ratio: OLS regression of asset Y on asset X (with a constant); beta = slope
   - Spread = Y - predicted Y; thresholds = mean +/- c * std  (c = 1.2 by default)
   - Spread above upper threshold -> short the spread (short Y, long X), position -1
     Spread below lower threshold -> long the spread  (long Y, short X), position +1
     Spread within 0.1 std of the mean -> close the position (0); otherwise keep it
   - Daily return = yesterday's position * (return of Y - beta * return of X)
   - Cumulative PnL = compounded daily returns
"""
from itertools import combinations

import numpy as np
import pandas as pd
import statsmodels.api as sm
import yfinance as yf
from statsmodels.tsa.stattools import coint

TRADING_DAYS = 252


# ---------- Data ----------
def get_prices(tickers, start, end=None):
    """Daily closing prices for several tickers, keeping only days when all of them traded."""
    tickers = list(dict.fromkeys(tickers))
    data = yf.download(tickers, start=start, end=end, progress=False, auto_adjust=True)
    if data.empty:
        raise ValueError(f"No price data found for {', '.join(tickers)}.")
    close = data["Close"]
    if isinstance(close, pd.Series):  # a single ticker comes back as a Series
        close = close.to_frame(tickers[0])

    missing = [t for t in tickers if t not in close.columns or close[t].isna().all()]
    if missing:
        raise ValueError(f"No price data found for {', '.join(missing)}. Check the ticker symbol.")

    close = close[tickers].dropna()  # align: drop days when any asset is missing
    if len(close) < 30:
        raise ValueError("Fewer than 30 shared trading days in this range. Pick a longer date range.")
    return close


# ---------- 1. Cointegration ----------
def cointegration_test(series1, series2):
    """Engle-Granger two-step test. H0: no cointegration."""
    score, p_value, crit = coint(series1, series2)
    return {
        "test_statistic": float(score),
        "p_value": float(p_value),
        "critical_1%": float(crit[0]),
        "critical_5%": float(crit[1]),
        "critical_10%": float(crit[2]),
        "cointegrated": bool(p_value < 0.05),
    }


def pairwise_cointegration(prices):
    """Test every pair of columns in a price table, like the notebook's Gold/Oil/Bitcoin example."""
    rows = []
    for a, b in combinations(prices.columns, 2):
        result = cointegration_test(prices[a], prices[b])
        rows.append({"Asset 1": a, "Asset 2": b, **result})
    return pd.DataFrame(rows)


# ---------- 2. Pairs trading backtest ----------
def run_pairs_backtest(asset_x, asset_y, start, end=None, c=1.2, exit_band=0.1,
                       initial_capital=10_000, prices=None):
    """The course notebook's pairs trading model, plus trade list and summary metrics.

    asset_x:   independent asset (X), e.g. "GC=F"
    asset_y:   dependent asset (Y), e.g. "BTC-USD"
    c:         entry threshold in standard deviations (notebook: 1.2)
    exit_band: close when the spread is within this many std of the mean (notebook: 0.1)
    prices:    optional DataFrame with columns asset_x and asset_y (for testing without internet)
    """
    if asset_x == asset_y:
        raise ValueError("Pick two different assets.")
    if prices is None:
        prices = get_prices([asset_x, asset_y], start, end)
    data = prices[[asset_x, asset_y]].copy()

    # --- Hedge ratio: OLS of Y on X (with a constant) ---
    X = sm.add_constant(data[asset_x])
    y = data[asset_y]
    model = sm.OLS(y, X).fit()
    alpha = float(model.params.iloc[0])
    beta = float(model.params.iloc[1])

    # --- Spread and thresholds ---
    data["spread"] = y - model.predict(X)
    mean_spread = data["spread"].mean()
    std_spread = data["spread"].std()
    upper = mean_spread + c * std_spread
    lower = mean_spread - c * std_spread
    data["z_score"] = (data["spread"] - mean_spread) / std_spread

    # --- Positions (same rules and order as the notebook) ---
    position = 0
    positions = []
    for spread in data["spread"]:
        if spread > upper:
            position = -1   # short the spread: short Y, long X
        elif spread < lower:
            position = 1    # long the spread: long Y, short X
        elif abs(spread - mean_spread) < exit_band * std_spread:
            position = 0    # spread back near the mean: close
        positions.append(position)
    data["position"] = positions

    # --- Returns and PnL ---
    data[f"return_{asset_x}"] = data[asset_x].pct_change()
    data[f"return_{asset_y}"] = data[asset_y].pct_change()
    data["strategy_return"] = data["position"].shift(1) * (
        data[f"return_{asset_y}"] - beta * data[f"return_{asset_x}"]
    )
    data["strategy_return"] = data["strategy_return"].fillna(0)
    data["cumulative_pnl"] = (1 + data["strategy_return"]).cumprod()
    data["portfolio_value"] = initial_capital * data["cumulative_pnl"]

    trades = _trade_list(data)
    metrics = _metrics(data, trades, initial_capital)
    coint_result = cointegration_test(data[asset_x], data[asset_y])

    return {
        "asset_x": asset_x,
        "asset_y": asset_y,
        "alpha": alpha,
        "beta": beta,
        "r_squared": float(model.rsquared),
        "mean_spread": float(mean_spread),
        "std_spread": float(std_spread),
        "upper_threshold": float(upper),
        "lower_threshold": float(lower),
        "cointegration": coint_result,
        "data": data,
        "trades": trades,
        "metrics": metrics,
        "params": {"c": c, "exit_band": exit_band, "initial_capital": initial_capital,
                   "start": data.index[0].date(), "end": data.index[-1].date()},
    }


def _trade_list(data):
    """One row per trade: when it opened and closed, direction, and its return."""
    pos = data["position"]
    # A new trade starts when the position becomes non-zero or flips sign
    new_trade = (pos != 0) & (pos != pos.shift(1).fillna(0))
    trade_id = new_trade.cumsum().where(pos != 0)
    # The return on day t is earned by the position held at the close of day t-1
    held_id = trade_id.shift(1)

    rows = []
    for k in trade_id.dropna().unique():
        days = trade_id.index[trade_id == k]
        entry_date = days[0]
        after = trade_id.index[trade_id.index > days[-1]]
        exit_date = after[0] if len(after) else None
        trade_ret = (1 + data.loc[held_id == k, "strategy_return"]).prod() - 1
        direction = int(pos.loc[entry_date])
        if exit_date is None:
            reason = "Still open"
        elif pos.loc[exit_date] == 0:
            reason = "Spread back near mean"
        else:
            reason = "Spread crossed the other threshold"
        rows.append({
            "Entry date": entry_date,
            "Exit date": exit_date,
            "Direction": "Long spread (long Y, short X)" if direction == 1 else "Short spread (short Y, long X)",
            "Entry spread": data.loc[entry_date, "spread"],
            "Exit spread": data.loc[exit_date, "spread"] if exit_date is not None else np.nan,
            "Days held": len(days),
            "Return": trade_ret,
            "Exit reason": reason,
        })
    return pd.DataFrame(rows)


def _metrics(data, trades, initial_capital):
    r = data["strategy_return"]
    equity = data["portfolio_value"]
    total_return = data["cumulative_pnl"].iloc[-1] - 1
    years = len(r) / TRADING_DAYS
    closed = trades[trades["Exit reason"] != "Still open"] if len(trades) else trades
    return {
        "Final value ($)": float(equity.iloc[-1]),
        "Profit / loss ($)": float(equity.iloc[-1] - initial_capital),
        "Total return": float(total_return),
        "CAGR": float((1 + total_return) ** (1 / years) - 1) if years > 0 and total_return > -1 else np.nan,
        "Volatility": float(r.std() * np.sqrt(TRADING_DAYS)),
        "Sharpe ratio": float(r.mean() / r.std() * np.sqrt(TRADING_DAYS)) if r.std() > 0 else np.nan,
        "Max drawdown": float((equity / equity.cummax() - 1).min()),
        "Number of trades": int(len(trades)),
        "Win rate": float((closed["Return"] > 0).mean()) if len(closed) else np.nan,
        "Time in market": float((data["position"] != 0).mean()),
        "Days long spread": int((data["position"] == 1).sum()),
        "Days short spread": int((data["position"] == -1).sum()),
    }


# ---------- Quick test: python pairs.py ----------
if __name__ == "__main__":
    pd.set_option("display.width", 140)

    print("=" * 70)
    print("TEST 1: Cointegration, Gold / Crude Oil / Bitcoin, 2025-09-01 to 2025-12-31")
    print("Notebook results: Gold-Oil p=0.0007 (yes), Gold-BTC p=0.2281 (no), Oil-BTC p=0.0444 (yes)")
    print("=" * 70)
    prices = get_prices(["GC=F", "CL=F", "BTC-USD"], "2025-09-01", "2025-12-31")
    table = pairwise_cointegration(prices)
    print(table[["Asset 1", "Asset 2", "test_statistic", "p_value", "cointegrated"]].to_string(index=False))

    print("\n" + "=" * 70)
    print("TEST 2: Pairs trading, X = GC=F (Gold), Y = BTC-USD, 2025-01-01 to 2025-12-31")
    print("Notebook results: beta = 3.5259, final strategy return = -0.0684")
    print("=" * 70)
    res = run_pairs_backtest("GC=F", "BTC-USD", "2025-01-01", "2025-12-31")
    m = res["metrics"]
    print(f"Hedge ratio (beta):    {res['beta']:.4f}")
    print(f"Final strategy return: {m['Total return']:.4f}")
    print(f"Cointegration p-value: {res['cointegration']['p_value']:.4f} "
          f"({'cointegrated' if res['cointegration']['cointegrated'] else 'NOT cointegrated'})")
    print(f"Thresholds: mean {res['mean_spread']:.1f}, upper {res['upper_threshold']:.1f}, "
          f"lower {res['lower_threshold']:.1f}")
    print(f"Profit/loss on $10,000: ${m['Profit / loss ($)']:,.0f} · trades {m['Number of trades']} · "
          f"max drawdown {m['Max drawdown']:.1%} · time in market {m['Time in market']:.0%}")

    print("\nTrades:")
    t = res["trades"].copy()
    if len(t):
        t["Return"] = t["Return"].map("{:.1%}".format)
        for col in ["Entry date", "Exit date"]:
            t[col] = pd.to_datetime(t[col]).dt.date
        print(t[["Entry date", "Exit date", "Direction", "Days held", "Return", "Exit reason"]].to_string(index=False))

    print("\nLast 10 days (compare with the notebook's printout):")
    print(res["data"][["spread", "position", "strategy_return", "cumulative_pnl"]].tail(10).to_string())