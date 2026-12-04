"""Run this once after installing requirements to confirm everything works.
Usage:  python check_setup.py
"""
import os
import sys

print(f"Python version: {sys.version.split()[0]}\n")

# 1. Packages
try:
    import streamlit, pandas, groq, dotenv, sentence_transformers, faiss, yfinance, plotly  # noqa
    import langchain_community, langchain_huggingface, langchain_core  # noqa
    print("✅ 1/5 All packages imported")
except ImportError as e:
    sys.exit(f"❌ 1/5 Missing package: {e.name}. Run: pip install -r requirements.txt")

# 2. Embedding model (downloads ~90 MB the first time)
from sentence_transformers import SentenceTransformer
model = SentenceTransformer("sentence-transformers/paraphrase-MiniLM-L6-v2")
vecs = model.encode(["What is reflexivity?", "Soros theory of markets", "Nvidia stock price"])
print(f"✅ 2/5 Embedding model works (vector size {vecs.shape[1]})")

# 3. FAISS search
import faiss
index = faiss.IndexFlatL2(vecs.shape[1])
index.add(vecs[1:])
_, ids = index.search(vecs[:1], 1)
print(f"✅ 3/5 FAISS works (closest match to 'reflexivity' is item {ids[0][0]}, expected 0)")

# 4. Groq API key + model
from dotenv import load_dotenv
load_dotenv()
key = os.getenv("GROQ_API_KEY")
model_name = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")
if not key or key == "paste_your_key_here":
    print("❌ 4/5 No Groq key found. Put GROQ_API_KEY=... in a file named .env")
else:
    try:
        from groq import Groq
        reply = Groq(api_key=key).chat.completions.create(
            model=model_name,
            messages=[{"role": "user", "content": "Reply with exactly: setup ok"}],
        )
        print(f"✅ 4/5 Groq works with {model_name}: {reply.choices[0].message.content.strip()}")
    except Exception as e:
        print(f"❌ 4/5 Groq call failed: {e}\n   If the model was retired, pick a current one at "
              "console.groq.com/docs/models and set GROQ_MODEL in .env")

# 5. Stock data
import yfinance as yf
prices = yf.download("NVDA", period="1mo", progress=False, auto_adjust=True)
if prices.empty:
    print("❌ 5/5 Could not download NVDA prices (check your internet connection)")
else:
    print(f"✅ 5/5 yfinance works ({len(prices)} days of NVDA data downloaded)")

print("\nDone. If everything shows ✅, your setup is complete.")