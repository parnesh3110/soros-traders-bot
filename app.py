"""
app.py - Streamlit user interface for the Soros Trader Bot.
Run with:  streamlit run app.py

Pages:
  Home              - landing page: the idea (reflexivity), the three tools, how they work
  01 Ask the Bot    - RAG chatbot over our Soros + strategy QA data (Part I),
                      which can also explain the user's latest backtest results.
                      A left pane lists past chats (saved by chat_history.py).
  02 Pairs Trading  - the course's pairs trading model (pairs_page.py)
  03 Trend Backtest - stock selection + Soros-style strategy backtest (Part II)
The look (colors, CSS, headers, chart style) lives in theme.py.
"""
from datetime import date, timedelta
from html import escape

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import backtest
import chat_history
import rag
import theme
from theme import GOLD, GREEN, MUTED, RED, SECONDARY, SERIES

st.set_page_config(page_title="Soros Trader Bot", page_icon="📈", layout="wide")
theme.apply()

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
# Six well-documented dates (also covered in our QA dataset)
LIFE = [
    ("1930", "Born in Budapest, Hungary."),
    ("1944", "Survives the Nazi occupation of Budapest under a false identity."),
    ("1947", "Leaves for London, and later studies at the London School of Economics."),
    ("1956", "Moves to New York and starts out in arbitrage trading."),
    ("1970", "Founds Soros Fund Management, later home of the Quantum Fund."),
    ("1992", "Bets against the pound on Black Wednesday, reportedly making about $1 billion."),
]


def home_page():
    # ----- Hero over the 2012 photo (the photos are drawn by CSS in theme.py) -----
    theme.html(
        '<span class="home-page"></span>'
        '<section class="hero">'
        '<div class="label reveal">CSYE 7380 · Final project</div>'
        '<h1 class="reveal d1">Think like<br><em>George Soros.</em></h1>'
        f'<p class="reveal d2">An AI assistant built on {n_docs:,} questions and answers about Soros, '
        "alongside the pairs trading model from our course.</p>"
        '</section>'
    )
    with st.container(key="hero_cta", horizontal=True):
        st.page_link(chat_page, label="Ask the bot", icon=":material/arrow_forward:")
        st.page_link(pairs_pg, label="Explore pairs trading", icon=":material/arrow_forward:")

    # ----- 01: the idea behind the project -----
    theme.html(
        '<div class="sec"><div class="label"><b>01</b> · Our lens</div><h2>Reflexivity</h2></div>'
        '<div class="prose"><div></div>'
        '<p>Soros argued that markets do not simply reflect reality. Investors act on imperfect views, '
        'and their actions can change the very fundamentals they are trying to price. '
        '<b>That feedback loop is how booms and busts build.</b></p>'
        '<p>Our project uses that lens twice. The chatbot explains his ideas from our own dataset, and the '
        'pairs model tests the opposite assumption: that a spread returns to its mean. Testing for '
        '<b>cointegration</b> first checks whether that assumption holds.</p>'
        '</div>'
    )

    # ----- One line on reflexivity: the LSE photo fades in behind it while it is on screen -----
    theme.html(
        '<section class="statement"><div class="label">Reflexivity, in one line</div>'
        "<h2>Prices don't just reflect reality.<br><em>They change it.</em></h2></section>"
    )

    # ----- 02: a life in six dates -----
    years = "".join(f'<div class="yr"><b>{y}</b><span>{t}</span></div>' for y, t in LIFE)
    theme.html('<div class="sec"><div class="label"><b>02</b> · The trader</div><h2>A life in six dates</h2></div>'
               f'<div class="life">{years}</div>')

    # ----- 03: the three tools -----
    theme.html('<div class="sec"><div class="label"><b>03</b> · The project</div><h2>What you can do here</h2></div>')
    tools = [
        ("01", "Ask the bot", "Questions about Soros's life, ideas, timing, risk and psychology, answered from "
         "our dataset with sources.", chat_page),
        ("02", "Pairs trading", "Test whether two assets are cointegrated, then backtest the course notebook's "
         "pairs model.", pairs_pg),
        ("03", "Trend backtest", "A Soros-style trend-following strategy with a trailing stop-loss, compared "
         "with buy and hold.", backtest_pg),
    ]
    for num, title, text, page in tools:
        with st.container(key=f"tool_{num}"):
            # Same left offset as the section headings above
            c1, c2, c3 = st.columns([2, 6.5, 1.5], vertical_alignment="center")
            c1.html(f'<div class="tool-num">{num}</div>')
            c2.html(f'<div class="tool-title">{title}</div><div class="tool-text">{text}</div>')
            c3.page_link(page, label="Open", icon=":material/arrow_forward:")

    # ----- 04: how it works, in two lines -----
    theme.html(
        '<div class="sec"><div class="label"><b>04</b> · How it works</div><h2>Under the hood</h2></div>'
        '<div class="flow"><div class="label">The chatbot</div>'
        f'<p>Your question<i>→</i>MiniLM embeddings<i>→</i>FAISS search over {n_docs:,} QA pairs'
        '<i>→</i>a Groq LLM writes an answer grounded in them</p></div>'
        '<div class="flow"><div class="label">The pairs model</div>'
        '<p>Two assets<i>→</i>cointegration test<i>→</i>OLS hedge ratio β and the spread'
        '<i>→</i>trade beyond ±1.2σ, exit near the mean<i>→</i>profit and loss</p></div>'
    )
    theme.footer()


# =====================================================================
# Page: Chatbot
# =====================================================================
def render_sources(sources, used_backtest=None):
    """Show the QA pairs (and backtest results, if used) behind an answer, as a compact list."""
    label = f"Sources · {len(sources)}" + (" + your backtest" if used_backtest else "")
    with st.expander(label):
        items = []
        if used_backtest:
            items.append(f'<div class="src"><div class="src-meta">Your latest backtest results</div>'
                         f'<div class="src-a">{escape(used_backtest)}</div></div>')
        for s in sources:
            items.append(
                f'<div class="src"><div class="src-meta"><b>{escape(s["label"])}</b> · match {s["score"]:.2f}</div>'
                f'<div class="src-q">{escape(s["question"])}</div>'
                f'<div class="src-a">{escape(s["answer"])}</div></div>'
            )
        st.html("".join(items))


def suggestion_chips(questions, key):
    """Suggested questions as a centered, wrapping row of pills. Returns the clicked question, if any."""
    clicked = None
    with st.container(horizontal=True, horizontal_alignment="center", key=f"suggest_{key}"):
        for q in questions:
            if st.button(q, key=f"{key}_{q}"):
                clicked = q
    return clicked


def speaker(role):
    """Invisible marker inside each message so the CSS can style user bubbles and bot answers
    differently (the bot's answers get a small gold mark, like a signature)."""
    theme.html(f'<div class="who {role}"></div>')


# ----- Chat history (left pane) -----
def _new_chat():
    st.session_state.chat_id = None
    st.session_state.messages = []


def _open_chat(chat_id):
    st.session_state.chat_id = chat_id
    st.session_state.messages = st.session_state.chats[chat_id]["messages"]


def _rename_chat(chat_id):
    title = st.session_state.get(f"rename_{chat_id}", "").strip()
    if title:
        st.session_state.chats[chat_id]["title"] = title
        chat_history.save(st.session_state.chat_uid, st.session_state.chats)


def _delete_chat(chat_id):
    st.session_state.chats.pop(chat_id, None)
    chat_history.save(st.session_state.chat_uid, st.session_state.chats)
    if st.session_state.chat_id == chat_id:
        _new_chat()


def _regenerate():
    """Drop the last answer and ask its question again."""
    msgs = st.session_state.messages
    if len(msgs) >= 2 and msgs[-1]["role"] == "assistant":
        msgs.pop()
        st.session_state.retry_question = msgs.pop()["content"]


def chat_sidebar(pairs_label, trend_label):
    """The left pane: new chat, search, past chats grouped by date, and settings.
    Returns the settings (topic, show_sources, use_results)."""
    chats = st.session_state.chats
    with st.sidebar:
        theme.html('<div class="sb-brand"><span>✦</span> Soros Bot</div>')
        st.button("New chat", icon=":material/edit_square:", on_click=_new_chat, width="stretch", key="sb_new")
        query = st.text_input("Search chats", placeholder="Search chats", label_visibility="collapsed",
                              icon=":material/search:", key="sb_search").strip().casefold()

        items = sorted(chats.values(), key=lambda c: c["updated"], reverse=True)
        if query:
            items = [c for c in items if query in c["title"].casefold()
                     or any(query in m["content"].casefold() for m in c["messages"])]
        if not chats:
            theme.html('<div class="sb-empty">Your chats will appear here.</div>')
        elif not items:
            theme.html('<div class="sb-empty">No chats match your search.</div>')

        heading = None
        for c in items:
            group = chat_history.group_name(c["updated"])
            if group != heading:
                theme.html(f'<div class="sb-group">{group}</div>')
                heading = group
            cid = c["id"]
            active = cid == st.session_state.chat_id
            with st.container(horizontal=True, vertical_alignment="center", gap=None,
                              key=f"hist{'_active' if active else ''}_{cid}"):
                st.button(c["title"], key=f"open_{cid}", on_click=_open_chat, args=(cid,),
                          type="tertiary", width="stretch", help=c["title"] if len(c["title"]) > 30 else None)
                with st.popover("", icon=":material/more_horiz:"):
                    st.text_input("Rename", value=c["title"], key=f"rename_{cid}")
                    st.button("Save name", key=f"ren_{cid}", on_click=_rename_chat, args=(cid,),
                              icon=":material/edit:", width="stretch")
                    st.download_button("Download", chat_history.to_markdown(c), key=f"dl_{cid}",
                                       file_name=f"soros-bot-{c['created'][:10]}-{cid}.md", mime="text/markdown",
                                       icon=":material/download:", width="stretch")
                    st.button("Delete", key=f"del_{cid}", on_click=_delete_chat, args=(cid,),
                              icon=":material/delete:", width="stretch")

        theme.html('<div class="sb-spacer"></div>')
        with st.expander("Settings", icon=":material/tune:"):
            topic = st.selectbox("Topic filter", ["All topics"] + labels, key="chat_topic",
                                 help="Only search QA pairs from one topic.")
            show_sources = st.toggle("Show sources", value=True, key="chat_show_sources")
            if pairs_label or trend_label:
                use_results = st.toggle(
                    "Let the bot use my latest results", value=True, key="chat_use_results",
                    help="Sends a summary of your latest backtests to the bot so it can explain your numbers.",
                )
                for text in (pairs_label, trend_label):
                    if text:
                        st.caption(text)
            else:
                use_results = False
                st.caption("Run a backtest on the Pairs Trading or Trend Backtest page, "
                           "and the bot can explain your results.")
        theme.html('<div class="sb-note">Chats are saved for this browser address. '
                   'Anyone with the full link can open them.</div>')
    return topic, show_sources, use_results


def chatbot_page():
    from pairs_page import PAIRS_RESULT_QUESTIONS, pairs_summary  # pairs page lives in its own file

    trend_results = latest_results()                      # from the Trend Backtest page
    pairs_result = st.session_state.get("pairs_result")   # from the Pairs Trading page
    pairs_label = (f"Pairs: {pairs_result['asset_y']} vs {pairs_result['asset_x']} · "
                   f"{pairs_result['params']['start']} to {pairs_result['params']['end']}"
                   if pairs_result is not None else None)
    trend_label = f"Trend: {results_label(trend_results)}" if trend_results else None

    theme.html('<span class="chat-page"></span>')  # marker: narrows this page to a reading column

    # Saved chats for this browser (loaded once per session, or again if the address changes)
    uid = st.session_state.chat_uid
    if st.session_state.get("chats_uid") != uid:
        st.session_state.chats = chat_history.load(uid)
        st.session_state.chats_uid = uid
        _new_chat()
    st.session_state.setdefault("chat_id", None)
    st.session_state.setdefault("messages", [])
    chats = st.session_state.chats

    # A question sent from another page ("Ask the bot about these results") starts a new chat
    pending = st.session_state.pop("pending_question", None)
    if pending and st.session_state.messages:
        _new_chat()
    retry = st.session_state.pop("retry_question", None)

    topic, show_sources, use_results = chat_sidebar(pairs_label, trend_label)

    # ----- Top bar: this chat's title and what the bot is using -----
    current = chats.get(st.session_state.chat_id)
    using = [topic]
    if use_results:
        using += [t.split(":")[0] + " results" for t in (pairs_label, trend_label) if t]
    with st.container(horizontal=True, vertical_alignment="center", key="chat_tools"):
        theme.html(f'<div class="chat-title">{escape(current["title"]) if current else "New chat"}</div>')
        theme.html(f'<div class="label chat-status">Using · {" · ".join(escape(u) for u in using)}</div>')

    # Welcome screen with suggested questions, shown before the first question
    clicked = None
    if not st.session_state.messages and not pending and not retry:
        theme.html(
            '<div class="chat-hello reveal"><div class="mark">✦</div>'
            '<h1>What would you like to know?</h1>'
            '<p>Ask about George Soros, reflexivity, pairs trading, or your own backtest results. '
            f'Answers come from our {n_docs:,} questions and answers, with sources.</p></div>'
        )
        clicked = suggestion_chips(EXAMPLE_QUESTIONS, "example")
        if use_results and pairs_label:
            theme.html(f'<div class="chat-label">About your pairs trade · <b>{escape(pairs_label[7:])}</b></div>')
            clicked = suggestion_chips(PAIRS_RESULT_QUESTIONS, "pairs_results") or clicked
        if use_results and trend_label:
            theme.html(f'<div class="chat-label">About your trend backtest · <b>{escape(trend_label[7:])}</b></div>')
            clicked = suggestion_chips(RESULT_QUESTIONS, "results") or clicked

    # Replay the conversation so far
    for msg in st.session_state.messages:
        avatar = USER_AVATAR if msg["role"] == "user" else BOT_AVATAR
        with st.chat_message(msg["role"], avatar=avatar):
            speaker(msg["role"])
            st.markdown(msg["content"])
            if show_sources and msg.get("sources"):
                render_sources(msg["sources"], msg.get("used_backtest"))
    if st.session_state.messages and st.session_state.messages[-1]["role"] == "assistant":
        st.button("Regenerate", type="tertiary", icon=":material/refresh:", key="regen", on_click=_regenerate,
                  help="Ask the last question again for a new answer.")

    question = st.chat_input("Message the Soros Bot...") or clicked or pending or retry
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
        speaker("user")
        st.markdown(question)

    with st.chat_message("assistant", avatar=BOT_AVATAR):
        speaker("assistant")
        try:
            with st.spinner("Thinking..."):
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

    # Save the chat (a new chat gets its first question as its title)
    cid = st.session_state.chat_id
    if cid not in chats:
        cid = chat_history.new_chat_id()
        chats[cid] = {"id": cid, "title": chat_history.title_from(st.session_state.messages[0]["content"]),
                      "created": chat_history.now(), "messages": st.session_state.messages}
        st.session_state.chat_id = cid
    chats[cid]["updated"] = chat_history.now()
    chat_history.save(uid, chats)
    st.rerun()  # redraw: the new chat appears in the left pane, the welcome screen disappears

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
    return theme.chart_layout(fig, title, height=height, log_scale=log_scale, percent=percent)


# ----- Single-stock charts -----
def price_chart(result, log_scale):
    """Price, moving averages and buy/sell markers."""
    data, p, ticker = result["data"], result["params"], result["ticker"]
    buys = data[data["signal"] == "Buy"]
    sells = data[data["signal"] == "Sell"]

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=data.index, y=data["Close"], name=f"{ticker} price",
                             line=dict(width=1.6, color=SECONDARY)))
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
                             line=dict(color=SECONDARY, width=1.6)))
    fig.update_yaxes(tickprefix="$")
    return chart_layout(fig, "Portfolio value over time", log_scale)


def drawdown_chart(result):
    """How far each portfolio was below its previous peak, day by day."""
    data = result["data"]
    fig = go.Figure()
    for col, name, color in [("buy_hold_equity", "Buy & hold", SECONDARY),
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
        color = SERIES[i % len(SERIES)]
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
        color = SERIES[i % len(SERIES)]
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
    return theme.chart_layout(fig, "Risk vs return: up and to the left is better (● strategy, ◆ buy & hold)",
                              height=470, unified=False)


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
    theme.label(f"<b>{result['ticker']}</b> · {p['start']} to {p['end']}")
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
        theme.label("Full comparison")
        st.dataframe(backtest.format_metrics(result["metrics"]))
    with right:
        theme.label(f"All trades ({len(result['trades'])})")
        trades_table(result["trades"], result["ticker"])


def ask_bot_panel(results):
    """Buttons that open the chatbot with a question about these results."""
    st.markdown(
        f'<div class="bt-note"><b>Ask the Soros Bot about these results</b> · '
        f'{results_label(results)}</div>',
        unsafe_allow_html=True,
    )
    clicked = theme.chips(RESULT_QUESTIONS, "ask")
    if clicked:
        st.session_state.pending_question = clicked
        st.switch_page(chat_page)


def backtest_page():
    theme.page_header("03", "Trend backtest", "Soros-style trend backtest",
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
            default=[],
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

    # Runs only when the button is pressed (nothing is picked or run before that)
    if submitted:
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

    if "bt_results" not in st.session_state:
        theme.html('<div class="bt-note">Pick your stocks and settings, then click <b>Run backtest</b> '
                   'to see the results.</div>')
        return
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
    theme.footer()


# =====================================================================
# Navigation (top bar)
# =====================================================================
import pairs_page as pairs_module  # noqa: E402  (the Pairs Trading page lives in its own file)

# Text-only links (like lenis.dev); url_path gives short, readable addresses
home = st.Page(home_page, title="Home", default=True)
chat_page = st.Page(chatbot_page, title="Ask the Bot", url_path="ask")
pairs_pg = st.Page(pairs_module.pairs_page, title="Pairs Trading", url_path="pairs")
backtest_pg = st.Page(backtest_page, title="Trend Backtest", url_path="trend")
pairs_module.CHAT_PAGE = chat_page  # lets the Pairs Trading page open the chat
chat_history.user_id()  # keeps this browser's chat-history id in the address on every page

st.navigation([home, chat_page, pairs_pg, backtest_pg], position="top").run()