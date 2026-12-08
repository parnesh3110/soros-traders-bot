"""
rag.py - Retrieval-Augmented Generation (RAG) backend for the Soros Trader Bot.

Pipeline:
  1. Load the QA CSV files and clean them
  2. Turn each QA pair into one document
  3. Embed the documents with paraphrase-MiniLM-L6-v2
  4. Store the embeddings in a FAISS index (saved to disk)
  5. For a question: retrieve the most similar QA pairs
  6. Send them + the question to an LLM on Groq, which writes the answer
"""
import os
import json

os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
os.environ.setdefault("HF_HUB_DISABLE_IMPLICIT_TOKEN", "1")

import faiss
import numpy as np
import pandas as pd
from dotenv import load_dotenv
from groq import Groq
from sentence_transformers import SentenceTransformer

load_dotenv()

# ---------- Settings ----------
# Every CSV here needs the columns: Questions, Answers, Label
DATA_PATHS = [
    "data/Soros_Combined_QA.csv",  # our Soros QA dataset from the earlier assignment
    "data/Strategy_QA.csv",        # explains the trend-following backtest strategy
    "data/Pairs_QA.csv",           # explains pairs trading and cointegration (team requirement)
]
INDEX_DIR = "faiss_index"
INDEX_FILE = os.path.join(INDEX_DIR, "index.faiss")
DOCS_FILE = os.path.join(INDEX_DIR, "docs.json")
EMBED_MODEL_NAME = "sentence-transformers/paraphrase-MiniLM-L6-v2"
LLM_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")

SYSTEM_PROMPT = """You are the Soros Trader Bot, an assistant that explains George Soros's life, ideas and trading approach, and the two strategies in this app: the course's pairs trading model (with cointegration testing) and a Soros-style trend-following backtest.
Answer using ONLY the context provided with each question, plus the user's latest backtest results when they are included (pairs trading results, trend backtest results, or both, each clearly labelled).
When the question is about the user's own backtest results, use the numbers exactly as they appear in those results (never invent, estimate or recalculate numbers), and explain them using the strategy rules and Soros's ideas from the context.
If the user asks what would have happened with different assets, dates or settings, do not predict or estimate the outcome: say the app would need to run that backtest, and suggest running it on the Pairs Trading or Trend Backtest page. You may share related facts from the context, but always say which period they come from. Cointegration alone does not guarantee a profit.
When discussing a cointegration test, compare the test statistic with the critical value, and the p-value with 0.05. Never compare a p-value with a critical value.
If the user asks about their results but no backtest results are included, tell them to run a backtest on the Pairs Trading or Trend Backtest page and make sure "Let the bot use my latest results" is switched on in the chat sidebar. Never ask the user to paste results.
If neither the context nor the backtest results contain the answer, reply that this is outside what you know about George Soros and the strategy, and suggest asking about his life, strategy, timing, risk management, psychology, pairs trading, or how the backtest strategies work. Do not guess or make up facts.
Never mention "the context" or "the provided information" to the user; speak as if the knowledge is your own.
Keep answers clear and concise (2-5 sentences, or a short list when explaining several results) unless the user asks for more detail.
You are an educational tool: do not give personal financial advice."""

# Loaded once, then reused (so the app stays fast)
_embedder = None
_index = None
_docs = None
_client = None


# ---------- Step 1: Load and clean the data ----------
def load_and_clean(paths=DATA_PATHS):
    """Load all QA CSVs, tidy the text and merge duplicate questions."""
    frames = [pd.read_csv(p) for p in paths if os.path.exists(p)]
    if not frames:
        raise FileNotFoundError(f"No QA files found. Expected: {paths}")
    df = pd.concat(frames, ignore_index=True)

    df = df.dropna(subset=["Questions", "Answers"])
    for col in ["Questions", "Answers", "Label"]:
        df[col] = df[col].astype(str).str.strip()

    # A simplified version of each question, used only to spot duplicates
    # (e.g. "Soros's" and "Soros’s" count as the same question)
    df["key"] = (
        df["Questions"].str.lower()
        .str.replace(r"[^a-z0-9 ]", "", regex=True)
        .str.replace(r"\s+", " ", regex=True)
        .str.strip()
    )

    # Duplicate questions get their answers combined into one entry
    merged = (
        df.groupby("key", sort=False)
        .agg(
            question=("Questions", "first"),
            answer=("Answers", lambda answers: " ".join(dict.fromkeys(answers))),
            label=("Label", "first"),
        )
        .reset_index(drop=True)
    )
    return merged


# ---------- Steps 2-4: Embed and index ----------
def get_embedder():
    global _embedder
    if _embedder is None:
        _embedder = SentenceTransformer(EMBED_MODEL_NAME)
    return _embedder


def build_index():
    """Embed every QA pair and save a FAISS index to disk."""
    df = load_and_clean()
    docs = [
        {
            "question": row.question,
            "answer": row.answer,
            "label": row.label,
            "text": f"Q: {row.question}\nA: {row.answer}",
        }
        for row in df.itertuples()
    ]

    print(f"Embedding {len(docs)} QA pairs...")
    vectors = get_embedder().encode(
        [d["text"] for d in docs], normalize_embeddings=True, show_progress_bar=True
    )
    vectors = np.asarray(vectors, dtype="float32")

    # Inner product on normalized vectors = cosine similarity (1.0 = identical meaning)
    index = faiss.IndexFlatIP(vectors.shape[1])
    index.add(vectors)

    os.makedirs(INDEX_DIR, exist_ok=True)
    faiss.write_index(index, INDEX_FILE)
    with open(DOCS_FILE, "w", encoding="utf-8") as f:
        json.dump(docs, f, ensure_ascii=False, indent=1)
    print(f"Saved index to {INDEX_DIR}/")
    return index, docs


def load_index():
    """Load the saved index, or rebuild it if it's missing or any QA file has changed."""
    global _index, _docs
    if _index is not None:
        return _index, _docs

    existing = [p for p in DATA_PATHS if os.path.exists(p)]
    needs_build = (
        not os.path.exists(INDEX_FILE)
        or not os.path.exists(DOCS_FILE)
        or any(os.path.getmtime(p) > os.path.getmtime(INDEX_FILE) for p in existing)
    )
    if needs_build:
        _index, _docs = build_index()
    else:
        _index = faiss.read_index(INDEX_FILE)
        with open(DOCS_FILE, encoding="utf-8") as f:
            _docs = json.load(f)
    return _index, _docs


def get_labels():
    """List of topic labels, for the topic filter in the UI."""
    _, docs = load_index()
    return sorted({d["label"] for d in docs})


# ---------- Step 5: Retrieve ----------
def retrieve(question, k=4, label=None):
    """Return the k QA pairs most similar to the question.
    If label is given, only QA pairs with that topic label are returned."""
    index, docs = load_index()
    query_vec = get_embedder().encode([question], normalize_embeddings=True)
    query_vec = np.asarray(query_vec, dtype="float32")

    # When filtering by label, rank everything and keep the top matches in that label
    n_search = len(docs) if label else k
    scores, ids = index.search(query_vec, n_search)

    results = []
    for score, i in zip(scores[0], ids[0]):
        if i < 0:
            continue
        doc = docs[i]
        if label and doc["label"] != label:
            continue
        results.append({**doc, "score": float(score)})
        if len(results) == k:
            break
    return results


# ---------- Step 6: Generate the answer ----------
def get_client():
    global _client
    if _client is None:
        api_key = os.getenv("GROQ_API_KEY")
        if not api_key:
            raise RuntimeError("GROQ_API_KEY is missing. Add it to your .env file.")
        _client = Groq(api_key=api_key)
    return _client


def build_messages(question, sources, history=None, backtest_summary=None):
    """The messages sent to the LLM: system prompt, recent chat, then context + question."""
    context = "\n\n".join(
        f"[{n}] (Topic: {d['label']})\n{d['text']}" for n, d in enumerate(sources, 1)
    )
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    if history:
        messages.extend(history[-6:])  # last 3 exchanges, for follow-up questions
    user_content = f"Context:\n{context}"
    if backtest_summary:
        user_content += f"\n\nThe user's latest backtest results (from the app):\n{backtest_summary}"
    user_content += f"\n\nQuestion: {question}"
    messages.append({"role": "user", "content": user_content})
    return messages


def answer(question, k=4, label=None, history=None, backtest_summary=None):
    """Answer a question using retrieved QA pairs as context (full answer at once).

    history: optional list of earlier chat messages, e.g.
             [{"role": "user", "content": "..."}, {"role": "assistant", "content": "..."}]
    backtest_summary: optional text summary of the user's latest backtest results,
             so the bot can explain them
    Returns a dict: {"answer": str, "sources": list of retrieved QA pairs}
    """
    sources = retrieve(question, k=k, label=label)
    response = get_client().chat.completions.create(
        model=LLM_MODEL,
        messages=build_messages(question, sources, history, backtest_summary),
        temperature=0.2,
    )
    text = (response.choices[0].message.content or "").strip()
    return {"answer": text, "sources": sources}


def answer_stream(question, k=4, label=None, history=None, backtest_summary=None):
    """Same as answer(), but the reply arrives word by word (like ChatGPT).

    Returns (tokens, sources): tokens is a generator of text pieces for st.write_stream.
    """
    sources = retrieve(question, k=k, label=label)
    stream = get_client().chat.completions.create(
        model=LLM_MODEL,
        messages=build_messages(question, sources, history, backtest_summary),
        temperature=0.2,
        stream=True,
    )

    def tokens():
        for chunk in stream:
            if chunk.choices and chunk.choices[0].delta.content:
                yield chunk.choices[0].delta.content

    return tokens(), sources


# ---------- Quick test: python rag.py ----------
if __name__ == "__main__":
    test_questions = [
        "What is reflexivity?",
        "Why does the strategy use a stop-loss?",
        "Why does buy-and-hold beat the strategy on NVIDIA?",
        "What is the capital of France?",  # off-topic: should say it's not covered
    ]
    for q in test_questions:
        result = answer(q)
        print("=" * 80)
        print("Q:", q)
        print("A:", result["answer"])
        print("Sources:", ", ".join(f"{s['label']} ({s['score']:.2f})" for s in result["sources"]))