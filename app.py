"""
app.py - Streamlit user interface for the Soros Trader Bot.
Run with:  streamlit run app.py

Pages:
  Home              - landing page: what the app does and how it works
  Ask Soros Bot     - RAG chatbot over our Soros + strategy QA data (Part I),
                      which can also explain the user's latest backtest results
  Strategy Backtest - stock selection + Soros-style strategy backtest (Part II)
"""
from datetime import date, timedelta

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import backtest
import rag

st.set_page_config(page_title="Soros Trader Bot", page_icon="📈", layout="wide")

# ---------- Colors (match .streamlit/config.toml) ----------
GOLD = "#D4A84B"
BLUE = "#5B8DEF"
GREEN = "#22C55E"
RED = "#EF4444"
MUTED = "#94A3B8"
STOCK_COLORS = [GOLD, BLUE, "#A78BFA", "#2DD4BF"]  # one color per compared stock

USER_AVATAR = ":material/person:"
BOT_AVATAR = ":material/psychology:"

EXAMPLE_QUESTIONS = [
    "What is reflexivity?",
    "How did Soros break the Bank of England?",
    "What is cointegration?",
    "How does pairs trading relate to Soros's reflexivity?",
]
RESULT_QUESTIONS = [
    "Explain my backtest results",
    "Why did the strategy earn less than buy and hold?",
    "What was the worst period for the strategy, and why?",
    "How do my results connect to Soros's ideas?",
]
POPULAR_TICKERS = ["NVDA", "AMD", "AAPL", "MSFT", "TSLA", "SPY"]
MAX_STOCKS = 4

# Plain-English explanations, shown as tooltips on metrics and table columns
METRIC_HELP = {
    "Total return": "How much the starting capital grew over the whole period. 100% means it doubled.",
    "CAGR": "Compound annual growth rate: the steady yearly growth that gives the same final value. "
            "Makes different time periods comparable.",
    "Sharpe ratio": "Return per unit of risk (average daily return divided by its volatility, per year, "
                    "assuming a 0% risk-free rate). Higher means a smoother ride for the same gain.",
    "Max drawdown": "The worst fall from a peak to a low before recovering: the biggest loss an investor "
                    "would have lived through. Closer to 0% is better.",
    "Time in market": "Share of trading days the strategy held the stock instead of cash.",
}

# One-click strategy settings: fast MA, slow MA (days) and trailing stop-loss (%)
PRESETS = {
    "Tight risk control": {"fast": 50, "slow": 200, "stop": 5},
    "Balanced (default)": {"fast": 50, "slow": 200, "stop": 10},
    "Let winners run": {"fast": 50, "slow": 200, "stop": 20},
    "Faster signals": {"fast": 20, "slow": 100, "stop": 10},
}
SLIDER_DEFAULTS = {"fast_ma": 50, "slow_ma": 200, "stop_pct": 10}

# ---------- Custom styling ----------
# Note: HTML strings below have no leading spaces on purpose. In st.markdown,
# indented lines are treated as code blocks and would show up as raw HTML.
CUSTOM_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
.hero, .card, .stat, .pipe-step, .page-header, .insight, .bt-note, h1, h2, h3 { font-family: 'Inter', sans-serif; }
[data-testid="stHeaderActionElements"] { display: none; }
.hero { padding: 2.6rem 2.6rem 2.2rem; border-radius: 20px; margin-bottom: 1.4rem;
  background: linear-gradient(135deg, #0F1B33 0%, #14294F 60%, #1E3A6B 100%);
  border: 1px solid rgba(212,168,75,0.25); }
.hero .eyebrow { color: #D4A84B; font-weight: 600; letter-spacing: .12em; text-transform: uppercase; font-size: .8rem; }
.hero h1 { font-size: 2.8rem; line-height: 1.15; margin: .6rem 0 1rem; color: #F8FAFC !important; font-weight: 800; padding: 0; }
.hero h1 span { color: #D4A84B !important; }
.hero p { font-size: 1.1rem; color: #CBD5E1; max-width: 760px; margin: 0; }
.card { background: #141C2E; border: 1px solid #23304A; border-radius: 16px; padding: 1.4rem; min-height: 175px; }
.card .icon { font-size: 1.8rem; }
.card h3 { margin: .4rem 0 .3rem; font-size: 1.15rem; color: #F1F5F9; padding: 0; }
.card p { color: #94A3B8; font-size: .95rem; margin: 0; }
.stats { display: flex; gap: 1rem; flex-wrap: wrap; margin: .4rem 0 1.6rem; }
.stat { flex: 1; min-width: 150px; background: #141C2E; border: 1px solid #23304A; border-radius: 14px; padding: 1rem 1.2rem; }
.stat .num { font-size: 1.6rem; font-weight: 700; color: #D4A84B; }
.stat .lbl { color: #94A3B8; font-size: .85rem; }
.pipeline { display: flex; flex-wrap: wrap; align-items: center; gap: .45rem; margin: .3rem 0 1.4rem; }
.pipe-step { background: #141C2E; border: 1px solid #23304A; border-radius: 12px; padding: .6rem .9rem; font-size: .9rem; color: #E2E8F0; }
.pipe-step b { color: #D4A84B; display: block; font-size: .7rem; letter-spacing: .08em; text-transform: uppercase; }
.pipe-arrow { color: #D4A84B; font-weight: 700; }
.page-header { display: flex; gap: 1rem; align-items: center; margin-bottom: 1.2rem; }
.page-header .ph-icon { font-size: 1.9rem; background: #141C2E; border: 1px solid #23304A; border-radius: 14px;
  width: 3.4rem; height: 3.4rem; display: flex; align-items: center; justify-content: center; }
.page-header h2 { margin: 0; padding: 0; color: #F8FAFC; font-weight: 700; }
.page-header p { margin: 0; color: #94A3B8; }
.insight { background: #141C2E; border: 1px solid #23304A; border-left: 4px solid #D4A84B; border-radius: 12px;
  padding: .9rem 1.1rem; margin-bottom: .8rem; color: #E2E8F0; }
.insight b { color: #D4A84B; }
.bt-note { background: rgba(212,168,75,0.08); border: 1px solid rgba(212,168,75,0.35); border-radius: 12px;
  padding: .7rem 1rem; color: #E2E8F0; font-size: .92rem; margin-bottom: .6rem; }
.bt-note b { color: #D4A84B; }
.footer { color: #64748B; font-size: .8rem; text-align: center; margin-top: 2.5rem; }
.mcard { background: #141C2E; border: 1px solid #23304A; border-radius: 14px; padding: 1rem 1.2rem; margin-bottom: .6rem; }
.mcard .mlabel { color: #94A3B8; font-size: .88rem; display: flex; align-items: center; gap: .35rem; }
.mcard .tip { cursor: help; color: #64748B; border: 1px solid #334155; border-radius: 50%; width: 1.05rem; height: 1.05rem;
  display: inline-flex; align-items: center; justify-content: center; font-size: .68rem; }
.mcard .mvalue { font-size: 2rem; font-weight: 700; color: #F8FAFC; margin: .15rem 0; font-family: 'Inter', sans-serif; }
.mcard .mcompare { color: #94A3B8; font-size: .88rem; margin-bottom: .45rem; }
.badge { display: inline-block; font-size: .78rem; font-weight: 600; padding: .2rem .55rem; border-radius: 999px; }
.badge.better { background: rgba(34,197,94,0.15); color: #4ADE80; }
.badge.worse { background: rgba(239,68,68,0.15); color: #F87171; }
.badge.same { background: rgba(148,163,184,0.15); color: #CBD5E1; }
[data-testid^="stBaseButton-primary"], [data-testid^="stBaseButton-primary"] p { color: #0B1220 !important; font-weight: 600; }
</style>
"""
st.markdown(CUSTOM_CSS, unsafe_allow_html=True)


def page_header(icon, title, subtitle):
    st.markdown(
        f'<div class="page-header"><div class="ph-icon">{icon}</div>'
        f'<div><h2>{title}</h2><p>{subtitle}</p></div></div>',
        unsafe_allow_html=True,
    )


def footer():
    st.markdown(
        '<div class="footer">Educational GenAI project · Answers are grounded in our team\'s '
        'QA data · Backtests use historical prices · Not financial advice</div>',
        unsafe_allow_html=True,
    )


# =====================================================================
# Shared setup
# =====================================================================
@st.cache_resource(show_spinner="Loading the Soros knowledge base...")
def init_rag():
    _, docs = rag.load_index()
    rag.get_embedder()
    return rag.get_labels(), len(docs)


labels, n_docs = init_rag()


def latest_results():
    """The most recent backtest results (dict of ticker -> result), or an empty dict."""
    return st.session_state.get("bt_results", {})


def results_label(results):
    """Short description like 'NVDA, AMD · 2015-01-01 to 2026-12-04'."""
    p = next(iter(results.values()))["params"]
    return f"{', '.join(results)} · {p['start']} to {p['end']}"


def backtest_summary(results):
    """Plain-text summary of the latest backtest results, sent to the chatbot
    so it can explain them. The bot is told to use these numbers exactly."""
    if not results:
        return None
    p = next(iter(results.values()))["params"]
    stop = f"a {p['stop_loss']:.0%} trailing stop-loss" if p["stop_loss"] else "no stop-loss"
    lines = [
        f"Settings: period {p['start']} to {p['end']}; buy when the {p['fast']}-day moving average "
        f"is above the {p['slow']}-day; sell on a trend reversal or {stop}; after a stop-loss, "
        f"re-enter on a new {backtest.REENTRY_WINDOW}-day high; trading cost {p['cost']:.2%} per trade."
    ]
    for ticker, r in results.items():
        m, d, t = r["metrics"], r["data"], r["trades"]
        s, b = m["Strategy"], m["Buy & Hold"]

        def worst_day(col):
            eq = d[col]
            return (eq / eq.cummax() - 1).idxmin().date()

        win_rate = "n/a" if pd.isna(s["Win rate"]) else f"{s['Win rate']:.0%}"
        lines += [
            f"\n{ticker}:",
            f"- Total return: strategy {s['Total return']:,.0%}, buy & hold {b['Total return']:,.0%}",
            f"- CAGR: strategy {s['CAGR']:.1%}, buy & hold {b['CAGR']:.1%}",
            f"- Sharpe ratio: strategy {s['Sharpe ratio']:.2f}, buy & hold {b['Sharpe ratio']:.2f}",
            f"- Volatility: strategy {s['Volatility']:.1%}, buy & hold {b['Volatility']:.1%}",
            f"- Max drawdown: strategy {s['Max drawdown']:.1%} (lowest point {worst_day('strategy_equity')}), "
            f"buy & hold {b['Max drawdown']:.1%} (lowest point {worst_day('buy_hold_equity')})",
            f"- Final value of the starting capital: strategy ${s['Final value ($)']:,.0f}, "
            f"buy & hold ${b['Final value ($)']:,.0f}",
            f"- Trades: {int(s['Number of trades'])}, win rate {win_rate}, "
            f"time in market {s['Time in market']:.0%}",
        ]
        if len(t):
            reasons = ", ".join(f"{k}: {v}" for k, v in t["Exit reason"].value_counts().items())
            lines.append(f"- Exit reasons: {reasons}")
            closed = t[t["Exit reason"] != "Still open"]
            if len(closed):
                best = closed.loc[closed["Return"].idxmax()]
                worst = closed.loc[closed["Return"].idxmin()]
                lines.append(
                    f"- Best trade: {best['Return']:.1%} ({best['Entry date'].date()} to {best['Exit date'].date()}); "
                    f"worst trade: {worst['Return']:.1%} ({worst['Entry date'].date()} to {worst['Exit date'].date()})"
                )
        yearly = (1 + d[["strategy_return", "buy_hold_return"]]).groupby(d.index.year).prod() - 1
        lines.append("- Return by calendar year (strategy vs buy & hold): " + "; ".join(
            f"{year}: {row['strategy_return']:.0%} vs {row['buy_hold_return']:.0%}"
            for year, row in yearly.iterrows()
        ))
    return "\n".join(lines)


# =====================================================================
# Page: Home
# =====================================================================
def home_page():
    st.markdown(
        '<div class="hero">'
        '<div class="eyebrow">GenAI · Pairs Trading · Final Project</div>'
        '<h1>Think like George Soros.<br><span>Test his ideas on real markets.</span></h1>'
        '<p>Ask an AI assistant grounded in our George Soros knowledge base, test whether two assets '
        'are cointegrated, backtest the course\'s pairs trading model, and let the bot explain '
        'your results.</p>'
        '</div>',
        unsafe_allow_html=True,
    )

    st.markdown(
        '<div class="stats">'
        f'<div class="stat"><div class="num">{n_docs}</div><div class="lbl">QA pairs in the knowledge base</div></div>'
        f'<div class="stat"><div class="num">{len(labels)}</div><div class="lbl">Topics, from psychology to pairs trading</div></div>'
        '<div class="stat"><div class="num">50</div><div class="lbl">Suggested pairs to test, by sector</div></div>'
        '<div class="stat"><div class="num">p &lt; 0.05</div><div class="lbl">Engle-Granger cointegration check</div></div>'
        '</div>',
        unsafe_allow_html=True,
    )

    cards = [
        ("💬", "Ask the Soros Bot",
         "Chat about Soros's life, reflexivity, risk management, and how pairs trading and "
         "cointegration work. Every answer shows its sources.", chat_page, "Start chatting"),
        ("⚖️", "Pairs Trading",
         "Pick two assets, optionally test for cointegration, and backtest the course's pairs model "
         "with spread and profit-and-loss charts.", pairs_pg, "Open Pairs Trading"),
        ("🎓", "Understand your results",
         "After a backtest, ask the bot why a pair made or lost money, which month was worst, "
         "and how it connects to Soros's ideas.", chat_page, "Ask about your results"),
    ]
    cols = st.columns(3)
    for col, (icon, title, text, page, link_label) in zip(cols, cards):
        with col:
            st.markdown(
                f'<div class="card"><div class="icon">{icon}</div><h3>{title}</h3><p>{text}</p></div>',
                unsafe_allow_html=True,
            )
            st.page_link(page, label=link_label, icon=":material/arrow_forward:")

    st.markdown("### How it works")
    st.markdown("**The chatbot (Retrieval-Augmented Generation)**")
    st.markdown(
        '<div class="pipeline">'
        '<div class="pipe-step"><b>1 · Ask</b>Your question</div><div class="pipe-arrow">→</div>'
        '<div class="pipe-step"><b>2 · Embed</b>MiniLM sentence embeddings</div><div class="pipe-arrow">→</div>'
        f'<div class="pipe-step"><b>3 · Retrieve</b>FAISS search over {n_docs} QA pairs</div><div class="pipe-arrow">→</div>'
        '<div class="pipe-step"><b>4 · Add results</b>Your latest backtest numbers</div><div class="pipe-arrow">→</div>'
        '<div class="pipe-step"><b>5 · Generate</b>Groq LLM writes a grounded answer</div>'
        '</div>',
        unsafe_allow_html=True,
    )
    st.markdown("**Pairs trading (course notebook model)**")
    st.markdown(
        '<div class="pipeline">'
        '<div class="pipe-step"><b>1 · Choose</b>Two assets and a date range</div><div class="pipe-arrow">→</div>'
        '<div class="pipe-step"><b>2 · Test</b>Cointegration (optional)</div><div class="pipe-arrow">→</div>'
        '<div class="pipe-step"><b>3 · Hedge</b>OLS hedge ratio β and the spread</div><div class="pipe-arrow">→</div>'
        '<div class="pipe-step"><b>4 · Trade</b>Enter beyond ±1.2σ, exit near the mean</div><div class="pipe-arrow">→</div>'
        '<div class="pipe-step"><b>5 · Report</b>Spread chart and profit &amp; loss</div>'
        '</div>',
        unsafe_allow_html=True,
    )
    st.caption("Also included: a Soros-style **Trend Backtest** (moving averages and a trailing stop-loss) "
               "and an **Evaluation** page measuring the chatbot's accuracy.")
    st.page_link(backtest_pg, label="Open the Trend Backtest", icon=":material/arrow_forward:")
    footer()

# =====================================================================
# Page: Chatbot
# =====================================================================
def render_sources(sources, used_backtest=None):
    """Show the QA pairs (and backtest results, if used) behind an answer."""
    label = f"Sources used ({len(sources)}" + (" + your backtest)" if used_backtest else ")")
    with st.expander(label, icon=":material/library_books:"):
        if used_backtest:
            st.markdown(f"**Your latest backtest results** · {used_backtest}")
            st.divider()
        for s in sources:
            st.markdown(
                f"**{s['label']}** · similarity {s['score']:.2f}  \n"
                f"*Q: {s['question']}*  \n"
                f"{s['answer']}"
            )
            st.divider()


def question_buttons(questions, key_prefix):
    """Questions as buttons in a 2-column grid. Returns the clicked question, if any."""
    clicked = None
    for row in range(0, len(questions), 2):
        cols = st.columns(2)
        for col, q in zip(cols, questions[row:row + 2]):
            if col.button(q, icon=":material/chat_bubble:", key=f"{key_prefix}_{q}"):
                clicked = q
    return clicked


def chatbot_page():
    from pairs_page import PAIRS_RESULT_QUESTIONS, pairs_summary  # pairs page lives in its own file

    trend_results = latest_results()                      # from the Trend Backtest page
    pairs_result = st.session_state.get("pairs_result")   # from the Pairs Trading page
    pairs_label = (f"Pairs: {pairs_result['asset_y']} vs {pairs_result['asset_x']} · "
                   f"{pairs_result['params']['start']} to {pairs_result['params']['end']}"
                   if pairs_result is not None else None)
    trend_label = f"Trend: {results_label(trend_results)}" if trend_results else None

    with st.sidebar:
        st.markdown("### Chat settings")
        topic = st.selectbox("Topic filter", ["All topics"] + labels)
        show_sources = st.toggle("Show sources", value=True)
        st.markdown("### Your results")
        if pairs_label or trend_label:
            use_results = st.toggle(
                "Let the bot use my latest results", value=True,
                help="Sends a summary of your latest backtests to the bot so it can explain your numbers.",
            )
            for text in (pairs_label, trend_label):
                if text:
                    st.caption(text)
        else:
            use_results = False
            st.caption("Run a backtest on the Pairs Trading or Trend Backtest page, "
                       "and the bot can explain your results.")
        if st.button("Clear chat", icon=":material/delete:"):
            st.session_state.messages = []
            st.rerun()

    page_header("💬", "Ask the Soros Bot",
                "Answers are generated from our Soros, pairs trading and strategy QA data using "
                "Retrieval-Augmented Generation (MiniLM + FAISS + Groq LLM).")

    if "messages" not in st.session_state:
        st.session_state.messages = []

    # A question sent from another page ("Ask the bot about these results")
    pending = st.session_state.pop("pending_question", None)

    # Welcome message and example questions, shown before the first question
    clicked = None
    if not st.session_state.messages and not pending:
        with st.chat_message("assistant", avatar=BOT_AVATAR):
            st.markdown(
                "Hi! I'm the **Soros Trader Bot**. Ask me about George Soros's life, his theory "
                "of reflexivity, how he timed trades and managed risk, how pairs trading and "
                "cointegration work, or what your own backtest results mean. A few ideas to start:"
            )
        clicked = question_buttons(EXAMPLE_QUESTIONS, "example")
        if use_results and pairs_label:
            st.markdown(f'<div class="bt-note">About your pairs trade: <b>{pairs_label[7:]}</b></div>',
                        unsafe_allow_html=True)
            clicked = question_buttons(PAIRS_RESULT_QUESTIONS, "pairs_results") or clicked
        if use_results and trend_label:
            st.markdown(f'<div class="bt-note">About your trend backtest: <b>{trend_label[7:]}</b></div>',
                        unsafe_allow_html=True)
            clicked = question_buttons(RESULT_QUESTIONS, "results") or clicked

    # Replay the conversation so far
    for msg in st.session_state.messages:
        avatar = USER_AVATAR if msg["role"] == "user" else BOT_AVATAR
        with st.chat_message(msg["role"], avatar=avatar):
            st.markdown(msg["content"])
            if show_sources and msg.get("sources"):
                render_sources(msg["sources"], msg.get("used_backtest"))

    question = st.chat_input("Ask about Soros, pairs trading, or your backtest results...") or clicked or pending
    if not question:
        return

    # Earlier messages (text only) so follow-up questions make sense
    history = [{"role": m["role"], "content": m["content"]} for m in st.session_state.messages]

    # Results the bot may use, each clearly labelled
    summary_parts, used_labels = [], []
    if use_results and pairs_result is not None:
        summary_parts.append("PAIRS TRADING BACKTEST (Pairs Trading page):\n" + pairs_summary(pairs_result))
        used_labels.append(pairs_label)
    if use_results and trend_results:
        summary_parts.append("TREND-FOLLOWING BACKTEST (Trend Backtest page):\n" + backtest_summary(trend_results))
        used_labels.append(trend_label)
    summary = "\n\n".join(summary_parts) or None
    used_backtest = " and ".join(used_labels) or None

    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user", avatar=USER_AVATAR):
        st.markdown(question)

    with st.chat_message("assistant", avatar=BOT_AVATAR):
        try:
            with st.spinner("Searching the knowledge base..."):
                tokens, sources = rag.answer_stream(
                    question,
                    label=None if topic == "All topics" else topic,
                    history=history,
                    backtest_summary=summary,
                )
            answer_text = st.write_stream(tokens)  # shows the answer word by word
        except Exception as e:
            st.error(f"Something went wrong while answering: {e}")
            st.session_state.messages.pop()  # drop the unanswered question
            return
        if show_sources:
            render_sources(sources, used_backtest)

    st.session_state.messages.append({
        "role": "assistant", "content": answer_text,
        "sources": sources, "used_backtest": used_backtest,
    })
    st.rerun()  # redraw so the example buttons disappear after the first question

# =====================================================================
# Page: Strategy backtest
# =====================================================================
@st.cache_data(ttl=3600, show_spinner=False)
def cached_backtest(ticker, start, end, fast, slow, stop_loss, cost, capital):
    """Same inputs = same result, so repeat runs are instant (cache lasts 1 hour)."""
    return backtest.run_backtest(
        ticker=ticker, start=start, end=end, fast=fast, slow=slow,
        stop_loss=stop_loss, cost=cost, initial_capital=capital,
    )


def chart_layout(fig, title, log_scale=False, percent=False, height=430):
    fig.update_layout(
        title=title, height=height, hovermode="x unified",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
        margin=dict(l=10, r=10, t=70, b=10),
    )
    if log_scale:
        fig.update_yaxes(type="log")
    if percent:
        fig.update_yaxes(tickformat=".0%")
    return fig


# ----- Single-stock charts -----
def price_chart(result, log_scale):
    """Price, moving averages and buy/sell markers."""
    data, p, ticker = result["data"], result["params"], result["ticker"]
    buys = data[data["signal"] == "Buy"]
    sells = data[data["signal"] == "Sell"]

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=data.index, y=data["Close"], name=f"{ticker} price",
                             line=dict(width=1.6, color=BLUE)))
    fig.add_trace(go.Scatter(x=data.index, y=data["fast_ma"], name=f"{p['fast']}-day MA",
                             line=dict(width=1.2, dash="dot", color=GOLD)))
    fig.add_trace(go.Scatter(x=data.index, y=data["slow_ma"], name=f"{p['slow']}-day MA",
                             line=dict(width=1.2, dash="dash", color=MUTED)))
    fig.add_trace(go.Scatter(x=buys.index, y=buys["Close"], mode="markers", name="Buy",
                             marker=dict(symbol="triangle-up", size=11, color=GREEN)))
    fig.add_trace(go.Scatter(x=sells.index, y=sells["Close"], mode="markers", name="Sell",
                             marker=dict(symbol="triangle-down", size=11, color=RED)))
    return chart_layout(fig, f"{ticker} price with buy and sell signals", log_scale)


def equity_chart(result, log_scale):
    """Growth of the starting capital: strategy vs buy-and-hold."""
    data = result["data"]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=data.index, y=data["strategy_equity"], name="Soros-style strategy",
                             line=dict(color=GOLD, width=2)))
    fig.add_trace(go.Scatter(x=data.index, y=data["buy_hold_equity"], name="Buy & hold",
                             line=dict(color=BLUE, width=1.6)))
    fig.update_yaxes(tickprefix="$")
    return chart_layout(fig, "Portfolio value over time", log_scale)


def drawdown_chart(result):
    """How far each portfolio was below its previous peak, day by day."""
    data = result["data"]
    fig = go.Figure()
    for col, name, color in [("buy_hold_equity", "Buy & hold", BLUE),
                             ("strategy_equity", "Soros-style strategy", GOLD)]:
        drawdown = data[col] / data[col].cummax() - 1
        fig.add_trace(go.Scatter(x=data.index, y=drawdown, name=name, fill="tozeroy",
                                 line=dict(color=color, width=1.4)))
    return chart_layout(fig, "Drawdown: loss from the previous peak", percent=True)


# ----- Multi-stock comparison -----
def comparison_frame(results):
    """One row per stock with the key numbers for strategy and buy-and-hold (in %)."""
    rows = []
    for ticker, r in results.items():
        m = r["metrics"]
        rows.append({
            "Stock": ticker,
            "Strategy return": m.loc["Total return", "Strategy"] * 100,
            "Buy & hold return": m.loc["Total return", "Buy & Hold"] * 100,
            "Strategy CAGR": m.loc["CAGR", "Strategy"] * 100,
            "Buy & hold CAGR": m.loc["CAGR", "Buy & Hold"] * 100,
            "Strategy Sharpe": m.loc["Sharpe ratio", "Strategy"],
            "Buy & hold Sharpe": m.loc["Sharpe ratio", "Buy & Hold"],
            "Strategy max drawdown": m.loc["Max drawdown", "Strategy"] * 100,
            "Buy & hold max drawdown": m.loc["Max drawdown", "Buy & Hold"] * 100,
            "Trades": int(m.loc["Number of trades", "Strategy"]),
            "Time in market": m.loc["Time in market", "Strategy"] * 100,
        })
    return pd.DataFrame(rows)


def comparison_table(df):
    def col(fmt, metric):
        return st.column_config.NumberColumn(format=fmt, help=METRIC_HELP[metric])

    st.dataframe(
        df, hide_index=True,
        column_config={
            "Strategy return": col("%,.0f%%", "Total return"),
            "Buy & hold return": col("%,.0f%%", "Total return"),
            "Strategy CAGR": col("%.1f%%", "CAGR"), "Buy & hold CAGR": col("%.1f%%", "CAGR"),
            "Strategy Sharpe": col("%.2f", "Sharpe ratio"), "Buy & hold Sharpe": col("%.2f", "Sharpe ratio"),
            "Strategy max drawdown": col("%.1f%%", "Max drawdown"),
            "Buy & hold max drawdown": col("%.1f%%", "Max drawdown"),
            "Time in market": col("%.1f%%", "Time in market"),
        },
    )


def comparison_insights(df):
    best_sharpe = df.loc[df["Strategy Sharpe"].idxmax()]
    smallest_dd = df.loc[df["Strategy max drawdown"].idxmax()]  # closest to zero
    left, right = st.columns(2)
    left.markdown(
        f'<div class="insight">Best risk-adjusted strategy: <b>{best_sharpe["Stock"]}</b><br>'
        f'Sharpe ratio {best_sharpe["Strategy Sharpe"]:.2f} '
        f'(buy & hold: {best_sharpe["Buy & hold Sharpe"]:.2f})</div>',
        unsafe_allow_html=True,
    )
    right.markdown(
        f'<div class="insight">Smallest worst loss with the strategy: <b>{smallest_dd["Stock"]}</b><br>'
        f'Max drawdown {smallest_dd["Strategy max drawdown"]:.1f}% '
        f'(buy & hold: {smallest_dd["Buy & hold max drawdown"]:.1f}%)</div>',
        unsafe_allow_html=True,
    )


def growth_comparison_chart(results, log_scale):
    """Portfolio value for every stock: strategy = solid line, buy & hold = dotted line."""
    fig = go.Figure()
    for i, (ticker, r) in enumerate(results.items()):
        color = STOCK_COLORS[i % len(STOCK_COLORS)]
        data = r["data"]
        fig.add_trace(go.Scatter(x=data.index, y=data["strategy_equity"], name=f"{ticker} strategy",
                                 line=dict(color=color, width=2)))
        fig.add_trace(go.Scatter(x=data.index, y=data["buy_hold_equity"], name=f"{ticker} buy & hold",
                                 line=dict(color=color, width=1.3, dash="dot"), opacity=0.7))
    fig.update_yaxes(tickprefix="$")
    return chart_layout(fig, "Portfolio value: strategy (solid) vs buy & hold (dotted)", log_scale, height=470)


def risk_return_chart(df):
    """Each stock's strategy and buy & hold as points: up and to the left is better."""
    fig = go.Figure()
    for i, row in df.iterrows():
        color = STOCK_COLORS[i % len(STOCK_COLORS)]
        fig.add_trace(go.Scatter(
            x=[abs(row["Strategy max drawdown"]), abs(row["Buy & hold max drawdown"])],
            y=[row["Strategy CAGR"], row["Buy & hold CAGR"]],
            mode="lines+markers+text",
            name=row["Stock"],
            text=[f"{row['Stock']} strategy", f"{row['Stock']} buy & hold"],
            textposition="top center",
            marker=dict(size=[16, 13], symbol=["circle", "diamond"], color=color),
            line=dict(color=color, width=1, dash="dot"),
            hovertemplate="%{text}<br>Worst loss: %{x:.1f}%<br>Yearly growth: %{y:.1f}%<extra></extra>",
        ))
    # Leave room around the points so the labels are never cut off
    xs = pd.concat([df["Strategy max drawdown"], df["Buy & hold max drawdown"]]).abs()
    ys = pd.concat([df["Strategy CAGR"], df["Buy & hold CAGR"]])
    fig.update_xaxes(title="Worst loss (max drawdown, %)", ticksuffix="%",
                     range=[max(0, xs.min() - 6), xs.max() + 8])
    fig.update_yaxes(title="Yearly growth (CAGR, %)", ticksuffix="%",
                     range=[ys.min() - 6, ys.max() + 8])
    fig.update_layout(
        title="Risk vs return: up and to the left is better (● strategy, ◆ buy & hold)",
        height=470, margin=dict(l=10, r=10, t=70, b=10),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
    )
    return fig


def metric_cards(metrics):
    """Headline numbers: the strategy value, the buy-and-hold value underneath,
    and a badge saying whether the strategy did better or worse."""
    cards = [
        ("Total return", "{:,.0%}", "higher return", "lower return"),
        ("CAGR", "{:.1%}", "faster growth", "slower growth"),
        ("Sharpe ratio", "{:.2f}", "better risk-adjusted", "worse risk-adjusted"),
        ("Max drawdown", "{:.1%}", "smaller worst loss", "bigger worst loss"),
    ]
    cols = st.columns(len(cards))
    for col, (name, fmt, better_text, worse_text) in zip(cols, cards):
        strat, hold = metrics.loc[name, "Strategy"], metrics.loc[name, "Buy & Hold"]
        # For every metric here, a higher number is better (max drawdown is negative,
        # so a higher value means a smaller loss)
        if abs(strat - hold) < 1e-9:
            badge = '<span class="badge same">= Same as buy & hold</span>'
        elif strat > hold:
            badge = f'<span class="badge better">▲ {better_text.capitalize()}</span>'
        else:
            badge = f'<span class="badge worse">▼ {worse_text.capitalize()}</span>'
        col.markdown(
            f'<div class="mcard"><div class="mlabel">{name} · strategy '
            f'<span class="tip" title="{METRIC_HELP[name]}">i</span></div>'
            f'<div class="mvalue">{fmt.format(strat)}</div>'
            f'<div class="mcompare">Buy & hold: {fmt.format(hold)}</div>'
            f'{badge}</div>',
            unsafe_allow_html=True,
        )


def ask_about_metrics(ticker):
    """Small buttons that send 'What is X?' to the chatbot."""
    cols = st.columns([1.3, 1, 1, 1, 1, 2])
    cols[0].caption("Not sure what these mean? Ask the bot:")
    for col, (label, question) in zip(cols[1:], [
        ("Total return", "What does total return mean?"),
        ("CAGR", "What is CAGR?"),
        ("Sharpe ratio", "What is the Sharpe ratio?"),
        ("Max drawdown", "What is max drawdown and why does it matter?"),
    ]):
        if col.button(label, key=f"what_{ticker}_{label}", type="tertiary", icon=":material/help:"):
            st.session_state.pending_question = question
            st.switch_page(chat_page)


def trades_table(trades, ticker):
    if trades.empty:
        st.info("The strategy made no trades with these settings.")
        return
    table = trades.copy()
    for c in ["Entry date", "Exit date"]:
        table[c] = table[c].apply(lambda d: str(d.date()) if d is not None and str(d) != "NaT" else "Open")
    table["Entry price"] = table["Entry price"].map("${:,.2f}".format)
    table["Exit price"] = table["Exit price"].map("${:,.2f}".format)
    table["Return"] = table["Return"].map("{:.1%}".format)
    st.dataframe(table, hide_index=True)
    st.download_button(
        "Download trades as CSV",
        trades.to_csv(index=False).encode("utf-8"),
        file_name=f"{ticker}_backtest_trades.csv",
        mime="text/csv",
        icon=":material/download:",
        key=f"download_{ticker}",
    )


def stock_detail(result, log_scale):
    """Full results for one stock: metric cards, charts, comparison table and trades."""
    p = result["params"]
    st.markdown(f"#### {result['ticker']} · {p['start']} to {p['end']}")
    metric_cards(result["metrics"])
    ask_about_metrics(result["ticker"])
    tab1, tab2, tab3 = st.tabs(["Price & signals", "Portfolio value", "Drawdown"])
    with tab1:
        st.plotly_chart(price_chart(result, log_scale), key=f"price_{result['ticker']}")
    with tab2:
        st.plotly_chart(equity_chart(result, log_scale), key=f"equity_{result['ticker']}")
    with tab3:
        st.plotly_chart(drawdown_chart(result), key=f"dd_{result['ticker']}")

    left, right = st.columns([2, 3])
    with left:
        st.markdown("**Full comparison**")
        st.dataframe(backtest.format_metrics(result["metrics"]))
    with right:
        st.markdown(f"**All trades ({len(result['trades'])})**")
        trades_table(result["trades"], result["ticker"])


def ask_bot_panel(results):
    """Buttons that open the chatbot with a question about these results."""
    st.markdown(
        f'<div class="bt-note">💬 <b>Ask the Soros Bot about these results</b> · '
        f'{results_label(results)}</div>',
        unsafe_allow_html=True,
    )
    clicked = question_buttons(RESULT_QUESTIONS, "ask")
    if clicked:
        st.session_state.pending_question = clicked
        st.switch_page(chat_page)


def backtest_page():
    page_header("📊", "Soros-Style Strategy Backtest",
                "Test a trend-following strategy with a trailing stop-loss on up to four stocks, "
                "and compare it with simply buying and holding.")

    with st.expander("How the strategy works, in Soros's terms", icon=":material/lightbulb:"):
        st.markdown(
            "- **Ride the boom while the prevailing bias holds:** buy when the fast moving "
            "average is above the slow one (an uptrend).\n"
            "- **Recognize when the trend breaks:** sell when the fast average falls below the slow one.\n"
            "- **Survival first, cut losses fast:** sell if the price falls by the stop-loss "
            "percentage from its highest point since buying.\n"
            "- **Rejoin when the market proves the thesis:** after a stop-loss, buy back only "
            f"when the price makes a new {backtest.REENTRY_WINDOW}-day high and the uptrend still holds.\n\n"
            "Trades happen at the closing price on the signal day and include a trading cost. "
            "This is a historical simulation for education, not a prediction or financial advice."
        )

    # ----- Presets: fill in the strategy sliders with one click -----
    for key, value in SLIDER_DEFAULTS.items():
        st.session_state.setdefault(key, value)

    def apply_preset():
        preset = PRESETS.get(st.session_state.get("preset"))
        if preset:
            st.session_state.fast_ma = preset["fast"]
            st.session_state.slow_ma = preset["slow"]
            st.session_state.stop_pct = preset["stop"]

    st.segmented_control(
        "Quick presets", list(PRESETS), key="preset", on_change=apply_preset,
        help="Fills in the moving averages and stop-loss below. Click Run backtest to apply.",
    )

    # ----- Inputs (inside a form so the backtest only runs when the button is pressed) -----
    with st.form("backtest_form"):
        selected = st.multiselect(
            f"Stocks of interest (up to {MAX_STOCKS})",
            POPULAR_TICKERS,
            default=["NVDA"],
            max_selections=MAX_STOCKS,
            accept_new_options=True,
            placeholder="Pick from the list, or type any ticker and press Enter",
            help="Type any ticker available on Yahoo Finance, e.g. GOOGL or META.",
        )
        c1, c2, c3, c4 = st.columns(4)
        start = c1.date_input("Start date", value=date(2015, 1, 1),
                              min_value=date(1995, 1, 1), max_value=date.today())
        end = c2.date_input("End date", value=date.today(),
                            min_value=date(1995, 1, 1), max_value=date.today())
        capital = c3.number_input("Starting capital ($)", min_value=1_000,
                                  max_value=10_000_000, value=10_000, step=1_000)
        cost_pct = c4.number_input("Trading cost per trade (%)", min_value=0.0,
                                   max_value=2.0, value=0.1, step=0.05)

        c5, c6, c7 = st.columns(3)
        fast = c5.slider("Fast moving average (days)", 5, 100, key="fast_ma",
                         help="Short-term trend. Buy signals need this above the slow average.")
        slow = c6.slider("Slow moving average (days)", 50, 300, step=10, key="slow_ma",
                         help="Long-term trend. When the fast average drops below it, the strategy sells.")
        stop_pct = c7.slider("Trailing stop-loss (%)", 0, 40, key="stop_pct",
                             help="Sell if the price falls this much from its peak since buying. 0 means no stop-loss.")

        submitted = st.form_submit_button("Run backtest", type="primary", icon=":material/play_arrow:")

    # Run on button press, and once automatically with the defaults on the first visit
    if submitted or "bt_results" not in st.session_state:
        tickers = list(dict.fromkeys(t.strip().upper() for t in selected if t.strip()))
        if not tickers:
            st.warning("Pick at least one stock.")
            return
        if start >= end:
            st.warning("The start date must be before the end date.")
            return

        results, errors = {}, []
        progress = st.progress(0.0, text="Starting backtests...")
        for i, ticker in enumerate(tickers):
            progress.progress(i / len(tickers), text=f"Downloading {ticker} and running the backtest...")
            try:
                results[ticker] = cached_backtest(
                    ticker, str(start), str(end + timedelta(days=1)),
                    fast, slow, stop_pct / 100, cost_pct / 100, capital,
                )
            except Exception as e:
                errors.append(f"**{ticker}**: {e}")
        progress.empty()

        st.session_state.bt_results = results
        st.session_state.bt_errors = errors

    results = st.session_state.bt_results
    for err in st.session_state.get("bt_errors", []):
        st.warning(f"Skipped {err}")
    if not results:
        st.error("None of the selected stocks could be backtested. Check the ticker symbols.")
        return

    ask_bot_panel(results)

    log_scale = st.toggle(
        "Log scale for charts", value=True,
        help="Recommended for stocks that grew a lot: equal percentage moves look the same size.",
    )

    # ----- Comparison across stocks (2 or more) -----
    if len(results) > 1:
        st.subheader(f"Comparing {len(results)} stocks")
        df = comparison_frame(results)
        comparison_insights(df)
        comparison_table(df)
        left, right = st.columns(2)
        with left:
            st.plotly_chart(growth_comparison_chart(results, log_scale), key="growth_compare")
        with right:
            st.plotly_chart(risk_return_chart(df), key="risk_return")
        st.divider()
        st.subheader("Detailed view")
        choice = st.segmented_control(
            "Show details for", list(results), default=list(results)[0], key="detail_ticker",
        )
        ticker = choice if choice in results else list(results)[0]
    else:
        st.subheader("Results")
        ticker = list(results)[0]

    stock_detail(results[ticker], log_scale)
    footer()


# =====================================================================
# Navigation (top bar)
# =====================================================================
import pairs_page as pairs_module  # noqa: E402  (the Pairs Trading page lives in its own file)
from eval_page import evaluation_page  # noqa: E402  (the Evaluation page lives in its own file)

home = st.Page(home_page, title="Home", icon=":material/home:", default=True)
chat_page = st.Page(chatbot_page, title="Ask Soros Bot", icon=":material/forum:")
pairs_pg = st.Page(pairs_module.pairs_page, title="Pairs Trading", icon=":material/compare_arrows:")
backtest_pg = st.Page(backtest_page, title="Trend Backtest", icon=":material/candlestick_chart:")
eval_pg = st.Page(evaluation_page, title="Evaluation", icon=":material/analytics:")
pairs_module.CHAT_PAGE = chat_page  # lets the Pairs Trading page open the chat

st.navigation([home, chat_page, pairs_pg, backtest_pg, eval_pg], position="top").run()