"""
pairs_page.py - The Pairs Trading page (Part II, team-specific requirements).

  Tab 1 "Backtest a pair":  pick a suggested pair, or any two assets from any sectors
                            (or typed tickers), optionally check cointegration, and see
                            the spread with thresholds and the profit and loss.
  Tab 2 "Find cointegrated pairs": test a sector from the suggested list, or your own
                            group of assets (like the notebook's gold / oil / bitcoin test).
Uses pairs.py (the course notebook's model) and pairs_universe.py (suggested pairs).
"""
from datetime import date

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import pairs
import theme
from pairs_universe import EXCLUDED, NOTEBOOK_LABEL, PAIRS, SECTORS, SOURCE_URL, pair_label, pairs_in
from theme import GOLD, GREEN, MUTED, RED, SECONDARY, TEXT, stat, stats_row

# Set by app.py so the "Ask the Soros Bot" buttons can open the chat page
CHAT_PAGE = None

PAIRS_RESULT_QUESTIONS = [
    "Explain my pairs trading results",
    "Why did this pair make or lose money?",
    "Is this pair cointegrated, and why does it matter?",
    "How does pairs trading relate to Soros's ideas?",
]


def pairs_summary(res):
    """Plain-text summary of a pairs backtest, sent to the chatbot so it can explain it.
    The bot is told to use these numbers exactly."""
    if res is None:
        return None
    p, m, c, d = res["params"], res["metrics"], res["cointegration"], res["data"]
    x, y = res["asset_x"], res["asset_y"]
    win = "n/a" if pd.isna(m["Win rate"]) else f"{m['Win rate']:.0%}"
    sharpe = "n/a" if pd.isna(m["Sharpe ratio"]) else f"{m['Sharpe ratio']:.2f}"
    lines = [
        f"Pair: Y = {y}, X = {x}; period {p['start']} to {p['end']}; starting capital ${p['initial_capital']:,.0f}.",
        f"Model (course notebook): OLS of Y on X with a constant; enter when the spread is beyond mean +/- "
        f"{p['c']} standard deviations, exit within {p['exit_band']} standard deviations of the mean.",
        f"Hedge ratio beta {res['beta']:.4f}, alpha {res['alpha']:.2f}, R-squared {res['r_squared']:.3f}.",
        f"Spread mean {res['mean_spread']:.2f}, standard deviation {res['std_spread']:.2f}, upper threshold "
        f"{res['upper_threshold']:.2f}, lower threshold {res['lower_threshold']:.2f}.",
        f"Cointegration (Engle-Granger): test statistic {c['test_statistic']:.3f}, p-value {c['p_value']:.4f}, "
        f"5% critical value {c['critical_5%']:.3f}, so the pair is "
        f"{'cointegrated' if c['cointegrated'] else 'NOT cointegrated'} at the 5% level.",
        f"Price change over the period: {x} {d[x].iloc[-1] / d[x].iloc[0] - 1:.1%}, "
        f"{y} {d[y].iloc[-1] / d[y].iloc[0] - 1:.1%}.",
        f"Results: final value ${m['Final value ($)']:,.0f}, profit/loss ${m['Profit / loss ($)']:,.0f}, "
        f"total return {m['Total return']:.1%}, max drawdown {m['Max drawdown']:.1%}, Sharpe ratio {sharpe}, "
        f"volatility {m['Volatility']:.1%}, {m['Number of trades']} trades, win rate {win}, time in a position "
        f"{m['Time in market']:.0%} ({m['Days long spread']} days long the spread, "
        f"{m['Days short spread']} days short the spread).",
    ]
    t = res["trades"]
    for i, row in enumerate(t.head(20).itertuples(), 1):
        exit_text = "still open" if pd.isna(row._2) else str(pd.Timestamp(row._2).date())
        closed = "" if row._8 == "Still open" else f", closed because: {row._8}"
        lines.append(f"Trade {i}: {row.Direction}, {pd.Timestamp(row._1).date()} to {exit_text}, "
                     f"{row._6} days, return {row.Return:.1%}{closed}.")
    if len(t) > 20:
        lines.append(f"(Only the first 20 of {len(t)} trades are listed.)")
    monthly = (1 + d["strategy_return"]).groupby(d.index.to_period("M")).prod() - 1
    lines.append("Strategy return by month: " + "; ".join(f"{k}: {v:.1%}" for k, v in monthly.items()))
    lines.append("Caveats: beta, the mean and the thresholds are estimated on the same period that is traded "
                 "(in-sample); the PnL formula applies a price-based beta to percentage returns (approximate); "
                 "no trading costs, borrowing costs or stop-loss.")
    return "\n".join(lines)


# =====================================================================
# Cached calculations (same inputs = instant results for 1 hour)
# =====================================================================
@st.cache_data(ttl=3600, show_spinner=False)
def cached_pairs(x, y, start, end, c, exit_band, capital):
    return pairs.run_pairs_backtest(x, y, start, end, c=c, exit_band=exit_band, initial_capital=capital)


@st.cache_data(ttl=3600, show_spinner=False)
def cached_group(tickers, start, end):
    """Every pair within a group of assets (downloaded together, like the notebook)."""
    prices = pairs.get_prices(list(tickers), start, end)
    table = pairs.pairwise_cointegration(prices)
    table.insert(0, "Pair", table["Asset 1"] + " vs " + table["Asset 2"])
    table["Note"] = ""
    return table


@st.cache_data(ttl=3600, show_spinner=False)
def cached_listed_pairs(pair_list, start, end):
    """Each suggested pair in a sector, tested on its own (a delisted ticker only affects its pair)."""
    rows = []
    for x, y, label in pair_list:
        try:
            prices = pairs.get_prices([x, y], start, end)
            rows.append({"Pair": label, "Asset 1": x, "Asset 2": y,
                         **pairs.cointegration_test(prices[x], prices[y]), "Note": ""})
        except Exception as e:
            rows.append({"Pair": label, "Asset 1": x, "Asset 2": y, "test_statistic": np.nan,
                         "p_value": np.nan, "cointegrated": None, "Note": f"Not tested: {e}"})
    return pd.DataFrame(rows)


# =====================================================================
# Small display helpers
# =====================================================================
def fmt_pct(v, digits=1):
    return "–" if v is None or pd.isna(v) else f"{v:.{digits}%}"


def layout(fig, title, height=430):
    return theme.chart_layout(fig, title, height=height)


# =====================================================================
# Charts
# =====================================================================
def spread_chart(res):
    """The notebook's first figure: spread, mean and thresholds, plus where trades opened and closed."""
    d, t = res["data"], res["trades"]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=d.index, y=d["spread"], name="Spread", line=dict(color=TEXT, width=1.4)))
    for value, name, color in [(res["upper_threshold"], "Upper threshold", RED),
                               (res["mean_spread"], "Mean", MUTED),
                               (res["lower_threshold"], "Lower threshold", GREEN)]:
        fig.add_trace(go.Scatter(x=[d.index[0], d.index[-1]], y=[value, value], name=name,
                                 mode="lines", line=dict(color=color, dash="dash", width=1.3)))
    if len(t):
        longs = t[t["Direction"].str.startswith("Long")]
        shorts = t[t["Direction"].str.startswith("Short")]
        exits = t.dropna(subset=["Exit date"])
        fig.add_trace(go.Scatter(x=longs["Entry date"], y=longs["Entry spread"], mode="markers",
                                 name="Open long spread", marker=dict(symbol="triangle-up", size=12, color=GREEN)))
        fig.add_trace(go.Scatter(x=shorts["Entry date"], y=shorts["Entry spread"], mode="markers",
                                 name="Open short spread", marker=dict(symbol="triangle-down", size=12, color=RED)))
        fig.add_trace(go.Scatter(x=exits["Exit date"], y=exits["Exit spread"], mode="markers",
                                 name="Close", marker=dict(symbol="x", size=10, color=GOLD)))
    return layout(fig, f"Pairs trading spread: {res['asset_x']} vs {res['asset_y']}")


def pnl_chart(res):
    """The notebook's second figure: cumulative profit and loss, in dollars."""
    d = res["data"]
    capital = res["params"]["initial_capital"]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=d.index, y=d["portfolio_value"], name="Portfolio value",
                             line=dict(color=GOLD, width=2)))
    fig.add_trace(go.Scatter(x=[d.index[0], d.index[-1]], y=[capital, capital], name="Starting capital",
                             mode="lines", line=dict(color=MUTED, dash="dot", width=1.2)))
    fig.update_yaxes(tickprefix="$")
    return layout(fig, "Pairs trading strategy: profit and loss")


def prices_chart(res):
    """Both assets rebased to 100, so their paths can be compared."""
    d = res["data"]
    fig = go.Figure()
    for col, color in [(res["asset_x"], SECONDARY), (res["asset_y"], GOLD)]:
        fig.add_trace(go.Scatter(x=d.index, y=d[col] / d[col].iloc[0] * 100, name=col,
                                 line=dict(color=color, width=1.6)))
    return layout(fig, "Prices rebased to 100 at the start")


def zscore_chart(res):
    """The spread in standard deviations from its mean, with the entry and exit bands."""
    d, p = res["data"], res["params"]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=d.index, y=d["z_score"], name="Z-score", line=dict(color=TEXT, width=1.4)))
    for value, name, color, dash in [(p["c"], f"+{p['c']} (short spread)", RED, "dash"),
                                     (-p["c"], f"−{p['c']} (long spread)", GREEN, "dash"),
                                     (p["exit_band"], "Exit band", MUTED, "dot"),
                                     (-p["exit_band"], "Exit band ", MUTED, "dot")]:
        fig.add_trace(go.Scatter(x=[d.index[0], d.index[-1]], y=[value, value], name=name,
                                 mode="lines", line=dict(color=color, dash=dash, width=1.2)))
    return layout(fig, "Spread in standard deviations (z-score)")


def pvalue_chart(table):
    """Horizontal bars of p-values; bars left of the red line (0.05) are cointegrated."""
    t = table.dropna(subset=["p_value"]).sort_values("p_value", ascending=False)
    colors = [GREEN if p < 0.05 else MUTED for p in t["p_value"]]
    fig = go.Figure(go.Bar(x=t["p_value"], y=t["Pair"], orientation="h", marker_color=colors,
                           text=[f"{p:.3f}" for p in t["p_value"]], textposition="outside"))
    fig.add_vline(x=0.05, line_dash="dash", line_color=RED,
                  annotation_text="0.05", annotation_position="top")
    fig.update_xaxes(range=[0, 1.1], title="p-value (lower = stronger evidence of cointegration)")
    return theme.chart_layout(fig, "Cointegration p-values: green bars are cointegrated",
                              height=max(260, 70 * len(t) + 120), unified=False)


# =====================================================================
# Tab 1: backtest a pair
# =====================================================================
def choose_pair():
    """Pair picker. Returns (x, y); nothing is picked until the user chooses (None)."""
    st.session_state.setdefault("pair_source", "Suggested pairs")
    st.session_state.setdefault("custom_x", None)
    st.session_state.setdefault("custom_y", None)

    source = st.segmented_control("Choose a pair", ["Suggested pairs", "Any two tickers"], key="pair_source")
    if source == "Any two tickers":
        universe = asset_universe()
        options = list(universe)
        # A ticker loaded from another tab (or typed earlier) may not be in the list: keep it selectable
        for k in ("custom_x", "custom_y"):
            if st.session_state[k] and st.session_state[k] not in options:
                options.append(st.session_state[k])
        c1, c2 = st.columns(2)
        x = c1.selectbox("Asset X (independent)", options, key="custom_x", placeholder="Choose an asset",
                         format_func=lambda t: universe.get(t, t), accept_new_options=True,
                         help="Any stock from the 50 suggested pairs, from any sector, "
                              "or type any Yahoo Finance ticker, e.g. SPY or ETH-USD.")
        y = c2.selectbox("Asset Y (dependent)", options, key="custom_y", placeholder="Choose an asset",
                         format_func=lambda t: universe.get(t, t), accept_new_options=True)
        x, y = (x or "").strip().upper(), (y or "").strip().upper()
        note = ""
    else:
        c1, c2 = st.columns([1, 2])
        sector = c1.selectbox("Sector", SECTORS, index=None, placeholder="Choose a sector", key="pair_sector")
        options = pairs_in(sector) if sector else []
        i = c2.selectbox("Pair", range(len(options)), index=None, format_func=lambda k: pair_label(options[k]),
                         placeholder="Choose a pair" if sector else "Choose a sector first",
                         disabled=not sector, key=f"pair_pick_{sector}")
        x, y, note = (options[i]["x"], options[i]["y"], options[i]["note"]) if i is not None else (None, None, "")
        if sector and sector != NOTEBOOK_LABEL:
            st.caption(f"Suggested pairs from [50 well-known pairs that hedge funds trade]({SOURCE_URL}). "
                       "The article treats them as candidates that still need a cointegration test.")

    if note:
        st.caption(note)
    if st.toggle("Swap X and Y", key="pair_swap",
                 help="The model regresses Y on X, so swapping changes the hedge ratio and the spread."):
        x, y = y, x
    return x, y


def render_cointegration(coint):
    p = coint["p_value"]
    if coint["cointegrated"]:
        st.markdown(
            f'<div class="insight"><b>Cointegrated</b> · p-value {p:.4f} &lt; 0.05<br>'
            f'Test statistic {coint["test_statistic"]:.3f} vs 5% critical value {coint["critical_5%"]:.3f}. '
            "The spread has a statistical tendency to return to its mean, which is what pairs trading relies on.</div>",
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            f'<div class="insight" style="border-left-color:{RED}"><b style="color:{RED}">Not cointegrated</b> · '
            f'p-value {p:.4f} ≥ 0.05<br>Test statistic {coint["test_statistic"]:.3f} vs 5% critical value '
            f'{coint["critical_5%"]:.3f}. There is no statistical evidence the spread returns to its mean, '
            "so it can keep drifting away and the strategy may lose money.</div>",
            unsafe_allow_html=True,
        )


def render_results(res, show_coint):
    p, m = res["params"], res["metrics"]
    st.subheader(f"Results: {res['asset_y']} vs {res['asset_x']}, {p['start']} to {p['end']}")

    if show_coint:
        render_cointegration(res["cointegration"])

    theme.label("The model")
    stats_row([
        stat(f"{res['beta']:.4f}", f"Hedge ratio β (Y = α + β·X)"),
        stat(f"{res['r_squared']:.2f}", "R² of the regression"),
        stat(f"{res['upper_threshold']:,.2f}", f"Upper threshold (mean + {p['c']}σ)"),
        stat(f"{res['lower_threshold']:,.2f}", f"Lower threshold (mean − {p['c']}σ)"),
    ])

    weak = []
    if res["beta"] <= 0:
        weak.append(f"the hedge ratio is negative ({res['beta']:.3f}), so when one price rose the other tended to fall")
    if res["r_squared"] < 0.3:
        weak.append(f"R² is only {res['r_squared']:.2f}, so {res['asset_x']} explains little of "
                    f"{res['asset_y']}'s movement")
    if weak:
        st.warning("These two prices did not move together in this period: " + "; ".join(weak) +
                   ". The spread mostly reflects one asset's own price moves, so this is not a true pair "
                   "for these dates.", icon=":material/warning:")

    pl = m["Profit / loss ($)"]
    theme.label("Profit and loss")
    stats_row([
        stat(f"${m['Final value ($)']:,.0f}", f"Final value of ${p['initial_capital']:,.0f}"),
        stat(f"{'+' if pl >= 0 else '−'}${abs(pl):,.0f}", "Profit / loss", GREEN if pl >= 0 else RED),
        stat(fmt_pct(m["Total return"]), "Total return", GREEN if m["Total return"] >= 0 else RED),
        stat(fmt_pct(m["Max drawdown"]), "Max drawdown (worst fall from a peak)"),
    ])
    stats_row([
        stat("–" if pd.isna(m["Sharpe ratio"]) else f"{m['Sharpe ratio']:.2f}", "Sharpe ratio"),
        stat(f"{m['Number of trades']}", "Trades"),
        stat(fmt_pct(m["Win rate"], 0), "Win rate (closed trades)"),
        stat(fmt_pct(m["Time in market"], 0), "Time in a position"),
    ])

    ask_bot_panel(res)

    tabs = st.tabs(["Spread & signals", "Profit & loss", "Prices", "Z-score"])
    with tabs[0]:
        st.plotly_chart(spread_chart(res), key="pairs_spread")
        st.caption("Above the red line: short the spread (short Y, long β×X). Below the green line: "
                   "long the spread (long Y, short β×X). Close when the spread is back within "
                   f"{p['exit_band']}σ of the mean.")
    with tabs[1]:
        st.plotly_chart(pnl_chart(res), key="pairs_pnl")
    with tabs[2]:
        st.plotly_chart(prices_chart(res), key="pairs_prices")
    with tabs[3]:
        st.plotly_chart(zscore_chart(res), key="pairs_z")

    left, right = st.columns([3, 2])
    with left:
        t = res["trades"]
        theme.label(f"Trades ({len(t)})")
        if t.empty:
            st.info("No trades: the spread never crossed a threshold with these settings.")
        else:
            table = t.copy()
            for col in ["Entry date", "Exit date"]:
                table[col] = table[col].apply(lambda d: str(d.date()) if d is not None and str(d) != "NaT" else "Open")
            table["Entry spread"] = table["Entry spread"].map("{:,.2f}".format)
            table["Exit spread"] = table["Exit spread"].map(lambda v: "–" if pd.isna(v) else f"{v:,.2f}")
            table["Return"] = table["Return"].map("{:.1%}".format)
            st.dataframe(table, hide_index=True)
            st.download_button("Download trades as CSV", t.to_csv(index=False).encode("utf-8"),
                               file_name=f"pairs_{res['asset_x']}_{res['asset_y']}_trades.csv",
                               mime="text/csv", icon=":material/download:")
    with right:
        theme.label("Last 30 days · as in the notebook")
        last = res["data"][["spread", "position", "strategy_return", "cumulative_pnl"]].tail(30).copy()
        last.index = last.index.date
        st.dataframe(last.style.format({"spread": "{:,.2f}", "strategy_return": "{:.4f}",
                                        "cumulative_pnl": "{:.4f}"}), height=300)


def ask_bot_panel(res):
    """Buttons that open the chatbot with a question about these pairs results."""
    st.markdown(
        f'<div class="bt-note"><b>Ask the Soros Bot about these results</b> · '
        f'{res["asset_y"]} vs {res["asset_x"]}, {res["params"]["start"]} to {res["params"]["end"]}</div>',
        unsafe_allow_html=True,
    )
    clicked = theme.chips(PAIRS_RESULT_QUESTIONS, "pairs_ask")
    if clicked:
        st.session_state.pending_question = clicked
        if CHAT_PAGE is not None:
            st.switch_page(CHAT_PAGE)
        else:
            st.info("Open **Ask Soros Bot** in the top bar to see the answer.")


def backtest_tab():
    x, y = choose_pair()

    with st.form("pairs_form"):
        c1, c2, c3 = st.columns(3)
        start = c1.date_input("Start date", value=date(2025, 1, 1),
                              min_value=date(2000, 1, 1), max_value=date.today())
        end = c2.date_input("End date", value=date(2025, 12, 31),
                            min_value=date(2000, 1, 1), max_value=date.today(),
                            help="Like the course notebook (Yahoo Finance), data runs up to the day before this date.")
        capital = c3.number_input("Starting capital ($)", min_value=1_000, max_value=10_000_000,
                                  value=10_000, step=1_000)
        c4, c5, c6 = st.columns(3)
        c_mult = c4.slider("Entry threshold c (standard deviations)", 0.5, 3.0, 1.2, 0.1,
                           help="Open a trade when the spread is more than c standard deviations from its "
                                "mean. The notebook uses 1.2.")
        exit_band = c5.slider("Exit band (standard deviations)", 0.0, 0.5, 0.1, 0.05,
                              help="Close the trade when the spread comes back within this distance of the "
                                   "mean. The notebook uses 0.1.")
        with c6:
            st.write("")
            check = st.toggle("Check cointegration first", value=True,
                              help="Runs the Engle-Granger test on the pair for the same dates. Optional: "
                                   "the backtest runs either way.")
        submitted = st.form_submit_button("Run pairs backtest", type="primary", icon=":material/play_arrow:")

    # Runs only when the button is pressed (nothing is picked or run before that)
    if submitted:
        if not x or not y:
            st.warning("Choose a pair first: a suggested pair, or any two assets.")
            return
        if start >= end:
            st.warning("The start date must be before the end date.")
            return
        with st.spinner(f"Downloading {x} and {y} and running the pairs model..."):
            try:
                st.session_state.pairs_result = cached_pairs(x, y, str(start), str(end), c_mult, exit_band, capital)
                st.session_state.pairs_show_coint = check
            except Exception as e:
                st.error(f"Could not run the backtest: {e}")
                return

    res = st.session_state.get("pairs_result")
    if res is None:
        st.markdown('<div class="bt-note">Choose a pair and dates, then click <b>Run pairs backtest</b> '
                    'to see the spread, the trades and the profit and loss.</div>', unsafe_allow_html=True)
        return
    # Don't show the last run's results for a pair that is no longer selected
    if (x, y) != (res["asset_x"], res["asset_y"]):
        chosen = f"<b>{y} vs {x}</b>" if x and y else "a new pair"
        st.markdown(f'<div class="bt-note">You picked {chosen}. Click <b>Run pairs backtest</b> to see its '
                    f'results (the results shown before were for {res["asset_y"]} vs {res["asset_x"]}).</div>',
                    unsafe_allow_html=True)
        return
    render_results(res, st.session_state.get("pairs_show_coint", True))


# =====================================================================
# Tab 2: find cointegrated pairs
# =====================================================================
def send_to_backtest(x, y):
    """Button callback: load a pair into the backtest tab as custom tickers."""
    st.session_state.pair_source = "Any two tickers"
    st.session_state.custom_x = x
    st.session_state.custom_y = y
    st.session_state.pair_swap = False


def group_tab():
    st.markdown("Test pairs **before** trading them. A p-value below **0.05** means the two prices are "
                "cointegrated: their spread tends to return to its mean (Engle-Granger test).")
    st.session_state.setdefault("group_mode", "A sector from the suggested list")
    mode = st.segmented_control("What to test", ["A sector from the suggested list", "Your own group of assets"],
                                key="group_mode", on_change=lambda: st.session_state.pop("group_result", None))

    c1, c2 = st.columns(2)
    gstart = c1.date_input("Start date", value=date(2025, 9, 1), key="group_start",
                           min_value=date(2000, 1, 1), max_value=date.today())
    gend = c2.date_input("End date", value=date(2025, 12, 31), key="group_end",
                         min_value=date(2000, 1, 1), max_value=date.today())

    if mode == "Your own group of assets":
        tickers = st.multiselect(
            "Assets (2 to 6): every pair among them is tested",
            ["GC=F", "CL=F", "BTC-USD", "SI=F", "ETH-USD", "SPY", "QQQ", "KO", "PEP", "XOM", "CVX"],
            default=[], max_selections=6, accept_new_options=True, placeholder="Choose 2 to 6 assets",
            key="group_tickers", help="The course notebook's example is gold (GC=F), crude oil (CL=F) and "
                                      "bitcoin (BTC-USD).",
        )
        tickers = list(dict.fromkeys(t.strip().upper() for t in tickers if t.strip()))
        current = ("group", tuple(tickers), str(gstart), str(gend))
        run = st.button("Test all pairs", type="primary", icon=":material/science:")
        if run:
            if len(tickers) < 2:
                st.warning("Pick at least two assets.")
                return
            with st.spinner("Downloading prices and testing every pair..."):
                try:
                    st.session_state.group_result = cached_group(tuple(tickers), str(gstart), str(gend))
                    st.session_state.group_inputs = current
                except Exception as e:
                    st.error(f"Could not run the test: {e}")
                    return
    else:
        sector = st.selectbox("Sector", SECTORS, index=None, placeholder="Choose a sector", key="group_sector")
        current = ("sector", sector, str(gstart), str(gend))
        run = st.button(f"Test all pairs in {sector}" if sector else "Test all pairs in this sector",
                        type="primary", icon=":material/science:")
        if run and not sector:
            st.warning("Choose a sector first.")
        elif run:
            listed = tuple((p["x"], p["y"], f"{p['x']} vs {p['y']}") for p in pairs_in(sector))
            with st.spinner(f"Testing {len(listed)} pairs..."):
                st.session_state.group_result = cached_listed_pairs(listed, str(gstart), str(gend))
                st.session_state.group_inputs = current
        if EXCLUDED:
            with st.expander("Pairs from the article we couldn't include"):
                for name, reason in EXCLUDED:
                    st.markdown(f"- **{name}:** {reason}")

    table = st.session_state.get("group_result")
    if table is None:
        return
    # Don't show results for a sector, assets or dates that are no longer selected
    if st.session_state.get("group_inputs") != current:
        st.markdown('<div class="bt-note">Your choices changed. Click the test button above to see the '
                    'results for them.</div>', unsafe_allow_html=True)
        return

    tested = table.dropna(subset=["p_value"])
    n_yes = int(tested["cointegrated"].sum()) if len(tested) else 0
    st.markdown(f'<div class="insight"><b>{n_yes} of {len(tested)}</b> tested pairs are cointegrated '
                f'(p &lt; 0.05).</div>', unsafe_allow_html=True)

    left, right = st.columns([3, 2])
    with left:
        if len(tested):
            st.plotly_chart(pvalue_chart(table), key="group_pvalues")
    with right:
        show = table.sort_values("p_value", na_position="last").copy()
        show["Verdict"] = show["cointegrated"].map({True: "✅ Cointegrated", False: "❌ Not cointegrated"}).fillna("–")
        st.dataframe(show[["Pair", "test_statistic", "p_value", "Verdict", "Note"]].rename(
                     columns={"test_statistic": "Test statistic", "p_value": "p-value"}),
                     hide_index=True,
                     column_config={"Test statistic": st.column_config.NumberColumn(format="%.3f"),
                                    "p-value": st.column_config.NumberColumn(format="%.4f")})

        if len(tested):
            options = list(tested.sort_values("p_value")["Pair"])
            pick = st.selectbox("Backtest one of these pairs", options, key="group_pick")
            row = tested[tested["Pair"] == pick].iloc[0]
            st.button("Load into the backtest tab", icon=":material/arrow_back:",
                      on_click=send_to_backtest, args=(row["Asset 1"], row["Asset 2"]),
                      help="Fills in the pair on the 'Backtest a pair' tab. Then click Run pairs backtest.")


# =====================================================================
# Asset list for the "Any two tickers" dropdowns
# =====================================================================
def asset_universe():
    """Every ticker in the suggested list, from all sectors: {ticker: "Name (TICKER) · Sector"}."""
    names = {}
    for p in PAIRS:
        sector = "Commodities & crypto" if p["sector"] == NOTEBOOK_LABEL else p["sector"]
        for t, n in [(p["x"], p["x_name"]), (p["y"], p["y_name"])]:
            names.setdefault(t, f"{n} ({t}) · {sector}")
    return dict(sorted(names.items(), key=lambda kv: kv[1]))


# =====================================================================
# The page
# =====================================================================
def pairs_page():
    theme.page_header("02", "Pairs trading", "Pairs trading",
                      "Test whether two assets move together, then backtest a market-neutral strategy "
                      "that trades their spread.")
    with st.expander("How pairs trading works, and where Soros fits in", icon=":material/lightbulb:"):
        st.markdown(
            "- **Hedge ratio:** regress asset Y on asset X. The slope β says how many units of X "
            "hedge one unit of Y.\n"
            "- **Spread:** Y minus the regression's prediction. If the pair is cointegrated, the spread "
            "keeps returning to its mean.\n"
            "- **Trading rule (course notebook):** when the spread is more than c = 1.2 standard deviations "
            "above its mean, short the spread (short Y, long X); below, long the spread (long Y, short X). "
            "Close when it is back within 0.1 standard deviations of the mean.\n"
            "- **Profit and loss:** each day, yesterday's position × (return of Y − β × return of X).\n\n"
            "**The Soros angle:** pairs trading bets that prices return to equilibrium. Soros's theory of "
            "reflexivity warns that markets can move far from equilibrium and stay there, because beliefs "
            "change the fundamentals. That is why testing for cointegration first matters: it checks whether "
            "the spread really has a habit of coming back.\n\n"
            "*Notes:* the model estimates β, the mean and the thresholds from the whole period it trades, so "
            "results are in-sample. The return formula applies a price-based β to percentage returns, which "
            "the notebook calls an approximate PnL. Educational simulation, not financial advice."
        )

    tab1, tab2 = st.tabs(["Backtest a pair", "Find cointegrated pairs"])
    with tab1:
        backtest_tab()
    with tab2:
        group_tab()
    theme.footer()
