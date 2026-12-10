# Soros Trader Bot

A GenAI trading assistant: a RAG chatbot that answers questions about George Soros, pairs trading and our strategies (Part I), plus two backtests (Part II): the course's **pairs trading model** with an optional cointegration test on any pair you choose, and a **Soros-style trend-following strategy** on NVIDIA or any stocks you choose. The bot can also explain your own backtest results.

**Stack:** Streamlit · sentence-transformers (`paraphrase-MiniLM-L6-v2`) · FAISS · Groq (`openai/gpt-oss-20b`) · yfinance · statsmodels · Plotly

---

## Prerequisites

| Requirement  | Version / notes                                                                       |
| ------------ | ------------------------------------------------------------------------------------- |
| Python       | **3.12** (tested on 3.12.15; 3.11.8 also works). Avoid 3.13+ and Apple's built-in 3.9 |
| Git          | Any recent version                                                                    |
| Groq API key | Free at [console.groq.com](https://console.groq.com) → API Keys                       |
| Internet     | Needed for the Groq API, the first embedding-model download (~90 MB) and stock prices |

Tested package versions:

| Package               | Version |
| --------------------- | ------- |
| streamlit             | 1.68.0  |
| pandas                | 3.1.2   |
| groq                  | 1.7.0   |
| python-dotenv         | 1.2.4   |
| sentence-transformers | 6.3.0   |
| torch                 | 2.15.0  |
| faiss-cpu             | 1.16.0  |
| yfinance              | 1.8.0   |
| plotly                | 7.2.0   |
| statsmodels           | 0.15.0  |

---

## Setup

**1. Get the code**

```bash
git clone https://github.com/rutuja6814/Traders-ChatBot.git
cd Traders-ChatBot
```

**2. Create and activate a virtual environment**

```bash
# Mac (Homebrew Python 3.12)
/opt/homebrew/bin/python3.12 -m venv venv
source venv/bin/activate

# Windows
py -3.12 -m venv venv
venv\Scripts\activate
```

You should see `(venv)` in the terminal. Activate it every time you open a new terminal.

**3. Install packages** (takes a few minutes because of PyTorch)

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

To install the exact tested versions instead:

```bash
pip install streamlit==1.68.0 pandas==3.1.2 groq==1.7.0 python-dotenv==1.2.4 sentence-transformers==6.3.0 faiss-cpu==1.16.0 yfinance==1.8.0 plotly==7.2.0 statsmodels==0.15.0
```

**4. Add your Groq key**

Create a file named `.env` in the project folder:

```
GROQ_API_KEY=gsk_your_key_here
GROQ_MODEL=openai/gpt-oss-20b
```

`.env` is in `.gitignore`. Never commit it. If Groq retires the model, pick a current one at [console.groq.com/docs/models](https://console.groq.com/docs/models) and change `GROQ_MODEL`.

**5. Check everything works**

```bash
python check_setup.py
```

All 5 lines should show ✅.

---

## Run

| What                     | Command                                            | Notes                                                                  |
| ------------------------ | -------------------------------------------------- | ---------------------------------------------------------------------- |
| **The app**              | `streamlit run app.py`                             | Opens at http://localhost:8501. Stop with Ctrl+C                       |
| Test the chatbot backend | `python rag.py`                                    | Builds the FAISS index on first run (~680 QA pairs)                    |
| Test the pairs model     | `python pairs.py`                                  | Reproduces the course notebook's gold / oil / bitcoin results          |
| Test the trend backtest  | `python backtest.py`                               | NVDA, 2015 to today                                                    |
| Evaluate the chatbot     | `python evaluate.py`                               | ~10–15 min, ~120 Groq calls. Results show on the app's Evaluation page |
| Quick evaluation         | `python evaluate.py --per-topic 2 --skip-baseline` | Fewer API calls                                                        |

After editing `rag.py` or `.streamlit/config.toml`, restart Streamlit. After editing `app.py`, click **Rerun** in the browser.

---

## Project structure

```
├── app.py                  # Streamlit UI: Home, Ask the Bot, Trend Backtest (and page navigation)
├── theme.py                # The look: colors, CSS, page headers, footer, chart style
├── pairs_page.py           # Pairs Trading page: backtest a pair, find cointegrated pairs
├── eval_page.py            # Evaluation page
├── rag.py                  # RAG pipeline: clean data, embed, FAISS search, Groq answer
├── pairs.py                # Cointegration test + the course notebook's pairs trading model
├── pairs_universe.py       # Suggested pairs by sector (course notebook + hedge-fund pairs list)
├── backtest.py             # Trend-following strategy simulation and metrics
├── evaluate.py             # Automated chatbot tests
├── check_setup.py          # Environment check
├── data/
│   ├── Soros_Combined_QA.csv   # Soros QA dataset (619 rows, 6 topics)
│   ├── Strategy_QA.csv         # 28 QA pairs explaining the trend strategy
│   └── Pairs_QA.csv            # 33 QA pairs explaining pairs trading and cointegration
├── evaluation/             # Saved evaluation results (created by evaluate.py)
├── static/                 # Photos of George Soros used by the site (credits in the site footer):
│   ├── soros-festival-2012.jpg  # Niccolò Caranti, CC BY-SA 3.0, via Wikimedia Commons
│   └── soros-lse-2002.jpg       # LSE Library, no known copyright restrictions, via Wikimedia Commons
├── .streamlit/config.toml  # Theme colors and fonts (black, off-white, gold; Anton, Roboto)
├── requirements.txt
├── .env                    # Your API key (not committed)
└── .gitignore
```

`faiss_index/` is created automatically and is not committed. It rebuilds whenever a CSV changes.

---

## Troubleshooting

| Problem                                    | Fix                                                                     |
| ------------------------------------------ | ----------------------------------------------------------------------- |
| `python: command not found` (Mac)          | Use `python3`, or activate the venv first                               |
| `ModuleNotFoundError`                      | Activate the venv, then `pip install -r requirements.txt`               |
| VS Code uses the wrong Python              | Cmd/Ctrl+Shift+P → **Python: Select Interpreter** → `./venv/bin/python` |
| `GROQ_API_KEY is missing`                  | Check `.env` is in the project folder, named exactly `.env`             |
| Groq model error                           | Model retired: update `GROQ_MODEL` in `.env`                            |
| Backtest says "No price data found"        | Check the ticker, or wait a minute and retry (Yahoo Finance rate limit) |
| Bot says it doesn't know something obvious | Set the sidebar **Topic filter** to "All topics"                        |
| `401 Client Error` / `token is expired` when loading the embedding model | An old Hugging Face login is saved on your computer. The app already ignores it; if another script fails, run `hf auth logout` |

---

_Educational project. Backtests use historical prices and are not financial advice._
