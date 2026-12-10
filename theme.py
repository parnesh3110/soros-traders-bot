"""
theme.py - The app's look in one place: colors, custom CSS, page headers, labels,
stat rows, question chips, the footer and the shared chart layout. Used by app.py,
pairs_page.py and eval_page.py.

The style is quiet and editorial: a near-black page, warm ivory text, one muted gold
accent, a serif for headlines (Instrument Serif), Inter for body text, small monospace
labels and thin dividers. The Home page shows two black-and-white photos of George Soros
that fade with scrolling. Fonts and base colors are set in .streamlit/config.toml; keep
the two in sync.
"""
import streamlit as st

# ---------- Colors ----------
BLACK = "#0A0A0A"
SURFACE = "#121110"   # slightly lifted panels
LINE = "#262420"      # thin dividers
TEXT = "#ECE8E1"      # warm ivory
MUTED = "#8F8A82"     # secondary text, reference lines in charts
GOLD = "#C8A96A"      # the accent: our strategy, key numbers, links
SECONDARY = "#A9A49B" # the comparison series in charts (buy & hold, asset X, ...)
GREEN = "#7DC49A"     # buy / long / profit
RED = "#E07B6E"       # sell / short / loss
SERIES = [GOLD, TEXT, "#7FA6C9", "#C98F6F"]  # one color per compared stock

MONO = "'IBM Plex Mono', ui-monospace, monospace"
BODY = "Inter, sans-serif"

# ---------- CSS ----------
# Note: HTML strings in this app have no leading spaces on purpose. In st.markdown,
# indented lines are treated as code blocks and would show up as raw HTML.
CSS = """
<style>
:root {
  --gold: #C8A96A; --text: #ECE8E1; --muted: #8F8A82; --line: #262420; --surface: #121110;
  --display: 'Instrument Serif', Georgia, 'Times New Roman', serif;
  --mono: 'IBM Plex Mono', ui-monospace, monospace;
  --ease: cubic-bezier(.19, 1, .22, 1);
}

/* ----- Frame: header bar, nav, main column ----- */
[data-testid="stHeaderActionElements"] { display: none; }
[data-testid="stHeader"] { background: rgba(10,10,10,.8); backdrop-filter: blur(12px);
  border-bottom: 1px solid var(--line); }
[data-testid="stTopNav"]::before { content: "Soros Trader Bot"; font-family: var(--display); font-size: 1.35rem;
  color: var(--text); margin: 0 2.2rem 0 .4rem; white-space: nowrap; }
[data-testid="stTopNavLink"] * { font-size: .86rem !important; letter-spacing: .01em; }
[data-testid="stMainBlockContainer"] { padding-top: 4.5rem; }
[data-testid="stMain"] { overflow-x: hidden; }
[data-testid="stMain"] :is(h1, h2, h3) { letter-spacing: -.01em; }
/* Headings inside the bot's answers stay body text */
[data-testid="stChatMessage"] :is(h1, h2, h3, h4, h5, h6) { font-family: Inter, sans-serif !important;
  font-weight: 600 !important; font-size: 1.05rem !important; letter-spacing: 0; }
::selection { background: var(--gold); color: #000; }

/* ----- Widgets ----- */
[data-testid="stWidgetLabel"] p { font-size: .84rem; color: #B9B4AB; }
[data-testid="stTab"] p { font-size: .9rem; }
[data-testid="stExpander"] summary p { font-weight: 500; }
[data-testid^="stBaseButton-primary"], [data-testid^="stBaseButton-primary"] p { color: #0A0A0A !important; font-weight: 600; }
/* Page links read as quiet text links with an arrow */
[data-testid="stPageLink-NavLink"] { padding: .3rem 0; background: transparent !important; }
[data-testid="stPageLink-NavLink"] p { font-size: .95rem; color: var(--text); border-bottom: 1px solid #4A463F;
  padding-bottom: .15rem; transition: color .4s var(--ease), border-color .4s var(--ease); }
[data-testid="stPageLink-NavLink"]:hover p { color: var(--gold); border-color: var(--gold); }

/* ----- Motion: a gentle fade up ----- */
@keyframes rise { from { opacity: 0; transform: translateY(14px); } to { opacity: 1; transform: none; } }
.reveal { animation: rise 1.4s var(--ease) both; }
.d1 { animation-delay: .1s; } .d2 { animation-delay: .2s; } .d3 { animation-delay: .3s; }
@media (prefers-reduced-motion: reduce) { .reveal, [data-testid="stChatMessage"] { animation: none !important; } }

/* ----- Type ----- */
.label { font-family: var(--mono); font-size: .7rem; letter-spacing: .14em; text-transform: uppercase;
  color: var(--muted); margin: 1.6rem 0 .7rem; }
.label b { color: var(--gold); font-weight: 500; }
.serif { font-family: var(--display); }

/* ----- Home: hero ----- */
.hero { min-height: calc(100vh - 10rem); display: flex; flex-direction: column; justify-content: flex-end;
  padding: 0 0 1.4rem; view-timeline: --hero block; }
.hero > .label { margin-bottom: auto; }
.hero h1 { font-family: var(--display); font-weight: 400; letter-spacing: -.015em;
  font-size: clamp(3.4rem, 7.4vw, 7.4rem); line-height: .98; margin: 0 0 1.6rem; padding: 0; color: var(--text); }
.hero h1 em { color: var(--gold); }
.hero p { max-width: 34rem; font-size: 1.12rem; line-height: 1.7; color: #C9C4BB; margin: 0; }
.st-key-hero_cta { gap: 2.2rem; margin-bottom: 1rem; }

/* ----- Home: sections ----- */
.sec { display: grid; grid-template-columns: minmax(8rem, 13rem) 1fr; gap: 2rem; align-items: baseline;
  border-top: 1px solid var(--line); padding-top: 1.4rem; margin: 7rem 0 2.4rem; }
.sec .label { margin: 0; }
.sec h2 { font-family: var(--display); font-weight: 400; letter-spacing: -.01em;
  font-size: clamp(2.4rem, 4.4vw, 4rem); line-height: 1.02; margin: 0; padding: 0; color: var(--text); }
.prose { display: grid; grid-template-columns: minmax(8rem, 13rem) 1fr 1fr; gap: 2.4rem; }
.prose p { font-size: 1.06rem; line-height: 1.8; color: #C9C4BB; margin: 0; }
.prose p b { color: var(--text); font-weight: 500; }
[class*="st-key-tool_"] { border-top: 1px solid var(--line); padding: 1.5rem 0 1.3rem; }
.st-key-tool_04 { border-bottom: 1px solid var(--line); }
[class*="st-key-tool_"] [data-testid="stPageLink"] { display: flex; justify-content: flex-end; }
.tool-num { font-family: var(--mono); font-size: .74rem; color: var(--muted); letter-spacing: .1em; }
.tool-title { font-family: var(--display); font-size: clamp(1.7rem, 2.6vw, 2.3rem); line-height: 1.05;
  color: var(--text); transition: color .5s var(--ease); }
[class*="st-key-tool_"]:hover .tool-title { color: var(--gold); }
.tool-text { color: #9E998F; font-size: .96rem; line-height: 1.6; max-width: 40rem; margin-top: .4rem; }
.flow { display: grid; grid-template-columns: minmax(8rem, 13rem) 1fr; gap: 2rem; padding: 1.1rem 0;
  border-bottom: 1px solid var(--line); }
.flow .label { margin: .2rem 0 0; }
.flow p { margin: 0; color: #C9C4BB; font-size: 1rem; line-height: 1.7; }
.flow p i { font-style: normal; color: var(--gold); padding: 0 .45rem; }
@media (max-width: 900px) { .sec, .prose, .flow { grid-template-columns: 1fr; } }

/* ----- Home: Soros photos behind the page, driven by scrolling -----
   Photo 1 (2012) sits on the right of the hero and dims as the hero scrolls away.
   Photo 2 (LSE, 2002) fades in on the left while the statement section is on screen.
   Browsers without scroll-driven animations get a calm, static version. */
.stApp:has(.home-page) { timeline-scope: --hero, --stmt; }
.stApp:has(.home-page) [data-testid="stAppViewContainer"] { z-index: 1; background: transparent; }
.stApp:has(.home-page) [data-testid="stMain"] { background: transparent; }
.stApp:has(.home-page)::before, .stApp:has(.home-page)::after { content: ""; position: fixed; top: 0; bottom: 0;
  width: 62vw; z-index: 0; pointer-events: none; background-repeat: no-repeat; background-size: cover;
  filter: grayscale(1) contrast(.95) brightness(.62); }
.stApp:has(.home-page)::before { right: 0; background-image: url("/app/static/soros-festival-2012.jpg");
  background-position: 50% 30%;
  -webkit-mask-image: linear-gradient(90deg, transparent 0%, rgba(0,0,0,.4) 35%, #000 72%);
          mask-image: linear-gradient(90deg, transparent 0%, rgba(0,0,0,.4) 35%, #000 72%);
  animation: photo-a linear both; animation-timeline: --hero; animation-range: exit 0% exit 100%; }
.stApp:has(.home-page)::after { left: 0; opacity: 0; background-image: url("/app/static/soros-lse-2002.jpg");
  background-position: 46% 35%;
  -webkit-mask-image: linear-gradient(270deg, transparent 0%, rgba(0,0,0,.4) 35%, #000 72%);
          mask-image: linear-gradient(270deg, transparent 0%, rgba(0,0,0,.4) 35%, #000 72%);
  animation: photo-b linear both; animation-timeline: --stmt; animation-range: cover 0% cover 100%; }
@keyframes photo-a { from { opacity: .9; } to { opacity: .1; } }
@keyframes photo-b { 0% { opacity: 0; } 40%, 60% { opacity: .7; } 100% { opacity: 0; } }
@supports not (animation-timeline: view()) {
  .stApp:has(.home-page)::before { opacity: .35; }
  .stApp:has(.home-page)::after { display: none; }
}
@media (prefers-reduced-motion: reduce) { .stApp:has(.home-page)::before { animation: none; opacity: .35; }
  .stApp:has(.home-page)::after { display: none; } }

/* ----- Home: one line on reflexivity, over photo 2 ----- */
.statement { min-height: 100vh; display: flex; flex-direction: column; justify-content: center; align-items: flex-end;
  text-align: right; view-timeline: --stmt block; }
.statement h2 { font-family: var(--display); font-weight: 400; font-style: italic; letter-spacing: -.01em;
  font-size: clamp(2.6rem, 5.4vw, 5.4rem); line-height: 1.05; margin: 1rem 0 0; padding: 0; color: var(--text); }
.statement h2 em { color: var(--gold); }
.statement .label { margin: 0; }

/* ----- Home: a life in six dates ----- */
.life { display: grid; grid-template-columns: repeat(6, 1fr); gap: 1.8rem; margin-top: .4rem; }
.yr { border-top: 1px solid #3A3731; padding-top: 1.2rem; position: relative; }
.yr::before { content: ""; position: absolute; top: -3.5px; left: 0; width: 6px; height: 6px; border-radius: 50%;
  background: var(--gold); }
.yr b { display: block; font-family: var(--display); font-weight: 400; font-size: clamp(1.9rem, 2.6vw, 2.5rem);
  line-height: 1; color: var(--text); margin-bottom: .55rem; }
.yr span { color: #A9A49B; font-size: .92rem; line-height: 1.55; }
@media (max-width: 900px) { .life { grid-template-columns: 1fr 1fr; } }

/* ----- Page header (every page except Home), with a faint photo on the right ----- */
.ph { padding: 1rem 0 1.8rem; border-bottom: 1px solid var(--line); margin-bottom: 1.8rem; }
.ph h1 { font-family: var(--display); font-weight: 400; letter-spacing: -.015em;
  font-size: clamp(2.6rem, 5vw, 4.6rem); line-height: 1; margin: .8rem 0 .9rem; padding: 0; color: var(--text); }
.ph.compact h1 { font-size: clamp(2.3rem, 3.8vw, 3.4rem); }
.ph p { color: #B9B4AB; max-width: 46rem; font-size: 1.04rem; line-height: 1.6; margin: 0; }
.ph .label { margin: 0; }
.ph:not(.compact) { position: relative; isolation: isolate; }
.ph:not(.compact)::after { content: ""; position: absolute; z-index: -1; top: -4.5rem; bottom: 0; right: -5rem;
  width: min(52vw, 780px); background: url("/app/static/soros-lse-2002.jpg") 48% 32% / cover no-repeat;
  filter: grayscale(1) contrast(.95); opacity: .22;
  -webkit-mask-image: linear-gradient(90deg, transparent 0%, #000 65%), linear-gradient(0deg, transparent 0%, #000 50%);
  -webkit-mask-composite: source-in;
          mask-image: linear-gradient(90deg, transparent 0%, #000 65%), linear-gradient(0deg, transparent 0%, #000 50%);
          mask-composite: intersect; }

/* ----- Stats: a row of numbers split by thin lines ----- */
.stats { display: grid; grid-template-columns: repeat(auto-fit, minmax(165px, 1fr)); gap: 1px;
  background: var(--line); border: 1px solid var(--line); margin: .4rem 0 1.6rem; }
.stat { background: #0A0A0A; padding: 1.1rem 1.2rem 1.2rem; }
.stat .num { font-family: var(--display); font-size: 2.3rem; line-height: 1.05; color: var(--gold); }
.stat .lbl { font-size: .8rem; color: var(--muted); margin-top: .4rem; }  /* no uppercase: it would turn β, α, σ into Β, A, Σ */

/* ----- Notes, metric cards and badges ----- */
.insight { background: var(--surface); border: 1px solid var(--line); border-left: 2px solid var(--gold);
  border-radius: .25rem; padding: .95rem 1.15rem; margin-bottom: .8rem; color: #DDD8CF; }
.insight b { color: var(--gold); font-weight: 500; }
.bt-note { border: 1px solid rgba(200,169,106,.3); background: rgba(200,169,106,.05); border-radius: .25rem;
  padding: .75rem 1rem; color: #DDD8CF; font-size: .92rem; margin: 1.2rem 0 .6rem; }
.bt-note b { color: var(--gold); font-weight: 500; }
.mcard { border: 1px solid var(--line); border-radius: .25rem; padding: 1rem 1.2rem; margin-bottom: .6rem; }
.mcard .mlabel { font-size: .82rem; color: var(--muted); display: flex; align-items: center; gap: .4rem; }
.mcard .tip { cursor: help; color: var(--muted); border: 1px solid #3A3731; border-radius: 50%; width: 1.05rem;
  height: 1.05rem; display: inline-flex; align-items: center; justify-content: center; font-size: .62rem; }
.mcard .mvalue { font-family: var(--display); font-size: 2.5rem; line-height: 1.1; color: var(--text); margin: .3rem 0 .1rem; }
.mcard .mcompare { color: var(--muted); font-size: .88rem; margin-bottom: .55rem; }
.badge { display: inline-block; font-size: .74rem; padding: .2rem .5rem; border-radius: .2rem; }
.badge.better { background: rgba(125,196,154,.12); color: #7DC49A; }
.badge.worse { background: rgba(224,123,110,.12); color: #E07B6E; }
.badge.same { background: rgba(143,138,130,.15); color: #C9C4BB; }

/* ----- Question chips (Ask the bot about these results) ----- */
[class*="st-key-chips_"] button { border-radius: 999px; min-height: 0; padding: .35rem .95rem; }
[class*="st-key-chips_"] button p { font-size: .86rem; }

/* ----- Ask page: a centered reading column, no sidebar, no avatars ----- */
[data-testid="stMainBlockContainer"]:has(.chat-page),
.stApp:has(.chat-page) [data-testid="stBottomBlockContainer"] { max-width: 56rem; }
.stApp:has(.chat-page) [data-testid="stBottomBlockContainer"] { padding-bottom: 2rem; }
.st-key-chat_tools { margin: -.6rem 0 .8rem; }
.st-key-chat_tools > div:first-child { flex: 1; }
.chat-status { margin: 0; }
.chat-intro { font-size: 1.1rem; line-height: 1.7; color: #C9C4BB; max-width: 42rem; margin: .6rem 0 2.2rem; }
[class*="st-key-suggest_"] { border-top: 1px solid var(--line); margin-bottom: 1.4rem; }
[class*="st-key-suggest_"] button { border-bottom: 1px solid var(--line) !important; border-radius: 0;
  padding: 1rem .2rem; transition: color .5s var(--ease), padding .5s var(--ease); }
[class*="st-key-suggest_"] button > div, [class*="st-key-suggest_"] button > div > span { width: 100%;
  justify-content: space-between; }
[class*="st-key-suggest_"] button p { font-family: var(--display); font-size: 1.45rem; text-align: left; }
[class*="st-key-suggest_"] button:hover { padding-left: .6rem; color: var(--gold); }
[data-testid="stChatMessageAvatarCustom"] { display: none; }
[data-testid="stChatMessage"] { background: transparent; padding: 1.4rem 0 1.2rem; border-top: 1px solid var(--line);
  gap: 0; animation: rise .9s var(--ease) both; }
.who { font-family: var(--mono); font-size: .68rem; letter-spacing: .14em; text-transform: uppercase;
  color: var(--muted); margin-bottom: .55rem; }
.who.assistant { color: var(--gold); }
[data-testid="stChatMessage"]:has(.who.user) [data-testid="stMarkdownContainer"] p { font-family: var(--display);
  font-size: 1.7rem; color: var(--text); line-height: 1.25; }
[data-testid="stChatMessage"]:has(.who.assistant) [data-testid="stMarkdownContainer"] p,
[data-testid="stChatMessage"]:has(.who.assistant) li { font-size: 1.04rem; line-height: 1.75; color: #D6D1C8; }
[data-testid="stChatMessage"] [data-testid="stExpander"] { border: none; margin-top: .4rem; }
[data-testid="stChatMessage"] [data-testid="stExpander"] details { border: none; }
[data-testid="stChatMessage"] [data-testid="stExpander"] summary { padding-left: 0; background: transparent !important; }
/* !important: the answer-text rule above would otherwise also size this label */
[data-testid="stChatMessage"] [data-testid="stExpander"] summary p { font-family: var(--mono) !important;
  font-size: .7rem !important; letter-spacing: .12em; text-transform: uppercase; color: var(--muted) !important; font-weight: 400; }
[data-testid="stChatMessage"] [data-testid="stExpander"] summary:hover p { color: var(--gold) !important; }
.src { border-top: 1px solid var(--line); padding: .9rem 0; }
.src-meta { font-family: var(--mono); font-size: .66rem; letter-spacing: .1em; text-transform: uppercase; color: var(--muted); }
.src-meta b { color: var(--gold); font-weight: 500; }
.src-q { color: var(--text); font-weight: 500; margin: .35rem 0 .25rem; }
.src-a { color: #A9A49B; font-size: .94rem; line-height: 1.6; }

/* ----- Footer ----- */
.foot { border-top: 1px solid var(--line); margin-top: 7rem; padding: 1.4rem 0 2rem; }
.foot-row { display: flex; justify-content: space-between; gap: 1rem; flex-wrap: wrap; font-size: .8rem; color: var(--muted); }
.foot-row + .foot-row { margin-top: .5rem; }
.foot-row a { color: var(--muted); text-decoration: underline; text-underline-offset: 2px; }
.foot-row a:hover { color: var(--gold); }
.foot .serif { font-size: 1.15rem; color: var(--text); }
</style>
"""


def apply():
    """Inject the custom CSS. Call once per run, right after st.set_page_config."""
    st.markdown(CSS, unsafe_allow_html=True)


def html(markup):
    st.markdown(markup, unsafe_allow_html=True)


def page_header(number, label, title, subtitle, compact=False):
    """Numbered page header, e.g. 02 / PAIRS TRADING, then a serif title and one sentence."""
    html(
        f'<header class="ph{" compact" if compact else ""}">'
        f'<div class="label reveal"><b>{number}</b> / {label}</div>'
        f'<h1 class="reveal d1">{title}</h1>'
        f'<p class="reveal d2">{subtitle}</p></header>'
    )


def label(text):
    """A small monospace section label, used instead of bold text headings."""
    html(f'<div class="label">{text}</div>')


def chips(questions, key):
    """A wrapping row of small pill buttons. Returns the clicked question, if any."""
    clicked = None
    with st.container(horizontal=True, key=f"chips_{key}"):
        for q in questions:
            if st.button(q, key=f"{key}_{q}", icon=":material/arrow_outward:", icon_position="right"):
                clicked = q
    return clicked


def stat(number, text, color=None):
    style = f' style="color:{color}"' if color else ""
    return f'<div class="stat"><div class="num"{style}>{number}</div><div class="lbl">{text}</div></div>'


def stats_row(items):
    html('<div class="stats">' + "".join(items) + "</div>")


def footer():
    html(
        '<footer class="foot"><div class="foot-row">'
        '<span class="serif">Soros Trader Bot</span>'
        "<span>CSYE 7380 final project · Answers come from our team's QA data · "
        'Backtests use historical prices · Not financial advice</span></div>'
        '<div class="foot-row"><span>Photos: '
        '<a href="https://commons.wikimedia.org/wiki/File:George_Soros_-_Festival_Economia_2012_01.JPG" '
        'target="_blank">Niccolò Caranti</a>, CC BY-SA 3.0 · '
        '<a href="https://commons.wikimedia.org/wiki/File:George_Soros,_2002.jpg" target="_blank">LSE Library</a>, '
        'no known copyright restrictions · via Wikimedia Commons</span>'
        '<span>Not affiliated with or endorsed by George Soros</span></div></footer>'
    )


def chart_layout(fig, title, height=430, log_scale=False, percent=False, unified=True):
    """Shared Plotly styling: small muted title, thin grid, transparent background."""
    fig.update_layout(
        title=dict(text=title, x=0, xanchor="left", font=dict(family=BODY, size=13, color=MUTED)),
        height=height,
        hovermode="x unified" if unified else "closest",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0, font=dict(size=11)),
        margin=dict(l=10, r=10, t=70, b=10),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
    )
    fig.update_xaxes(gridcolor=LINE, zerolinecolor=LINE, linecolor=LINE)
    fig.update_yaxes(gridcolor=LINE, zerolinecolor=LINE, linecolor=LINE)
    if log_scale:
        fig.update_yaxes(type="log")
    if percent:
        fig.update_yaxes(tickformat=".0%")
    return fig
