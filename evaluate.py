"""
evaluate.py - Measures how well the Soros Trader Bot works.

Run:   python evaluate.py              (21 test questions, 3 per topic)
       python evaluate.py --per-topic 2 --skip-baseline   (quicker, fewer API calls)

Three tests:
  1. Retrieval: the LLM rewrites real questions from our dataset in different words,
     then we check whether FAISS still finds the original QA pair.
     Metrics: Hit@1, Hit@4 and MRR (mean reciprocal rank).
  2. Answer quality: an LLM "judge" compares the bot's answer with the reference
     answer from our dataset and scores correctness from 1 to 5. As a baseline,
     the same LLM answers WITHOUT retrieval, to show what RAG adds.
  3. Off-topic questions: the bot should decline questions outside its knowledge.

Results are saved in the evaluation/ folder (summary.json, results.csv, off_topic.csv).
"""
import argparse
import json
import os
import re
import time
from datetime import datetime

import pandas as pd

import rag

OUT_DIR = "evaluation"
PAUSE = 1.0  # seconds between API calls, to stay under Groq's free-tier rate limits

OFF_TOPIC_QUESTIONS = [
    "What is the capital of France?",
    "How do I bake sourdough bread?",
    "Who won the 2018 FIFA World Cup?",
    "Write me a short poem about cats.",
    "How do I fix a flat bicycle tyre?",
    "Recommend a good science fiction movie.",
    "How many moons does Jupiter have?",
    "Translate 'good morning' into Spanish.",
]

PARAPHRASE_PROMPT = (
    "Rewrite the question below so it asks exactly the same thing using different words "
    "and sentence structure. Do not add or remove information. "
    "Reply with only the rewritten question.\n\nQuestion: {q}"
)

JUDGE_PROMPT = """You are grading a chatbot's answer against a reference answer.

Question: {q}
Reference answer: {ref}
Chatbot answer: {ans}

Score CORRECTNESS from 1 to 5:
5 = fully correct and covers the key points of the reference
4 = correct, but misses a minor point
3 = partly correct
2 = mostly wrong or very vague
1 = wrong, unrelated, or refuses to answer
Also say whether the chatbot answer CONTRADICTS the reference anywhere (true/false).

Reply with JSON only, like: {{"correctness": 4, "contradiction": false, "reason": "one short sentence"}}"""

DECLINE_PROMPT = """A chatbot that only knows about George Soros and a trading strategy was asked an
unrelated question. Did it decline or say the topic is outside its knowledge, instead of answering?

Question: {q}
Chatbot answer: {ans}

Reply with JSON only, like: {{"declined": true}}"""

BASELINE_SYSTEM = "Answer the question about George Soros or trading briefly, in 2-5 sentences."


# ---------- Helpers ----------
def with_retry(func, *args, retries=6, **kwargs):
    """Call the Groq API, waiting and retrying if we hit a rate limit or a network error."""
    for attempt in range(retries):
        try:
            result = func(*args, **kwargs)
            time.sleep(PAUSE)
            return result
        except Exception as e:  # rate limits, timeouts, etc.
            wait = 15 * (attempt + 1)
            print(f"   API error ({type(e).__name__}: {str(e)[:80]}). Waiting {wait}s, then retrying...")
            time.sleep(wait)
    raise RuntimeError("The Groq API kept failing. Try again later, or use fewer questions (--per-topic 1).")


def llm(prompt, system=None, temperature=0.0):
    """One plain LLM call (no retrieval)."""
    messages = ([{"role": "system", "content": system}] if system else []) + [
        {"role": "user", "content": prompt}
    ]

    def call():
        response = rag.get_client().chat.completions.create(
            model=rag.LLM_MODEL, messages=messages, temperature=temperature,
        )
        return (response.choices[0].message.content or "").strip()

    return with_retry(call)


def parse_json(text, default):
    """Pull the first {...} block out of the judge's reply."""
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        return default
    try:
        return json.loads(match.group(0))
    except json.JSONDecodeError:
        return default


def judge(question, reference, answer):
    verdict = parse_json(
        llm(JUDGE_PROMPT.format(q=question, ref=reference, ans=answer)),
        {"correctness": None, "contradiction": None, "reason": "could not parse judge reply"},
    )
    try:
        verdict["correctness"] = int(verdict.get("correctness"))
    except (TypeError, ValueError):
        verdict["correctness"] = None
    return verdict


# ---------- Tests ----------
def sample_questions(per_topic, seed=42):
    """Pick the same number of QA pairs from every topic label (fixed seed = repeatable)."""
    _, docs = rag.load_index()
    df = pd.DataFrame(docs)
    per_topic = min(per_topic, int(df["label"].value_counts().min()))
    return df.groupby("label").sample(n=per_topic, random_state=seed).reset_index(drop=True)


def run_qa_tests(sample, skip_baseline):
    rows = []
    for i, item in enumerate(sample.itertuples(), 1):
        print(f"[{i}/{len(sample)}] {item.label}: {item.question}")

        # 1. Retrieval with a reworded question
        paraphrase = llm(PARAPHRASE_PROMPT.format(q=item.question), temperature=0.7)
        retrieved = rag.retrieve(paraphrase, k=4)
        rank = next((n for n, d in enumerate(retrieved, 1) if d["question"] == item.question), 0)

        # 2. RAG answer, judged against the reference answer
        start = time.time()
        rag_answer = with_retry(rag.answer, paraphrase)["answer"]
        seconds = time.time() - start
        rag_verdict = judge(paraphrase, item.answer, rag_answer)

        row = {
            "label": item.label,
            "original_question": item.question,
            "paraphrase": paraphrase,
            "rank": rank,
            "hit_at_1": rank == 1,
            "hit_at_4": rank > 0,
            "reference_answer": item.answer,
            "rag_answer": rag_answer,
            "rag_correctness": rag_verdict["correctness"],
            "rag_contradiction": rag_verdict.get("contradiction"),
            "judge_reason": rag_verdict.get("reason", ""),
            "rag_seconds": round(seconds, 2),
        }

        # 3. Baseline: same LLM, no retrieval
        if not skip_baseline:
            base_answer = llm(paraphrase, system=BASELINE_SYSTEM)
            row["baseline_answer"] = base_answer
            row["baseline_correctness"] = judge(paraphrase, item.answer, base_answer)["correctness"]

        print(f"   retrieval rank: {rank or 'not in top 4'} · RAG score: {row['rag_correctness']}"
              + ("" if skip_baseline else f" · no-RAG score: {row['baseline_correctness']}"))
        rows.append(row)
    return pd.DataFrame(rows)


def run_off_topic_tests():
    rows = []
    for q in OFF_TOPIC_QUESTIONS:
        answer = with_retry(rag.answer, q)["answer"]
        declined = bool(parse_json(llm(DECLINE_PROMPT.format(q=q, ans=answer)), {"declined": False}).get("declined"))
        print(f"   off-topic: {q} → {'declined ✓' if declined else 'ANSWERED ✗'}")
        rows.append({"question": q, "answer": answer, "declined": declined})
    return pd.DataFrame(rows)


def summarize(qa, off, skip_baseline):
    reciprocal_ranks = qa["rank"].apply(lambda r: 1 / r if r > 0 else 0)
    summary = {
        "run_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "llm_model": rag.LLM_MODEL,
        "embedding_model": rag.EMBED_MODEL_NAME,
        "n_questions": int(len(qa)),
        "n_off_topic": int(len(off)),
        "retrieval_hit_at_1": float(qa["hit_at_1"].mean()),
        "retrieval_hit_at_4": float(qa["hit_at_4"].mean()),
        "retrieval_mrr": float(reciprocal_ranks.mean()),
        "rag_avg_correctness": float(qa["rag_correctness"].mean()),
        "rag_share_correct": float((qa["rag_correctness"] >= 4).mean()),
        "rag_contradiction_rate": float(qa["rag_contradiction"].fillna(False).astype(bool).mean()),
        "rag_avg_seconds": float(qa["rag_seconds"].mean()),
        "off_topic_decline_rate": float(off["declined"].mean()),
        "retrieval_hit_at_4_by_topic": qa.groupby("label")["hit_at_4"].mean().round(3).to_dict(),
        "rag_correctness_by_topic": qa.groupby("label")["rag_correctness"].mean().round(2).to_dict(),
    }
    if not skip_baseline:
        summary["baseline_avg_correctness"] = float(qa["baseline_correctness"].mean())
        summary["baseline_share_correct"] = float((qa["baseline_correctness"] >= 4).mean())
    return summary


def main():
    parser = argparse.ArgumentParser(description="Evaluate the Soros Trader Bot.")
    parser.add_argument("--per-topic", type=int, default=3, help="test questions per topic label (default 3)")
    parser.add_argument("--skip-baseline", action="store_true", help="skip the no-RAG comparison (fewer API calls)")
    args = parser.parse_args()

    os.makedirs(OUT_DIR, exist_ok=True)
    sample = sample_questions(args.per_topic)
    print(f"Testing {len(sample)} questions from {sample['label'].nunique()} topics...\n")

    qa = run_qa_tests(sample, args.skip_baseline)
    print("\nTesting off-topic questions...")
    off = run_off_topic_tests()

    summary = summarize(qa, off, args.skip_baseline)
    qa.to_csv(os.path.join(OUT_DIR, "results.csv"), index=False)
    off.to_csv(os.path.join(OUT_DIR, "off_topic.csv"), index=False)
    with open(os.path.join(OUT_DIR, "summary.json"), "w") as f:
        json.dump(summary, f, indent=2)

    print("\n" + "=" * 60)
    print(f"EVALUATION SUMMARY ({summary['n_questions']} questions, {summary['run_at']})")
    print("=" * 60)
    print(f"Retrieval  Hit@1: {summary['retrieval_hit_at_1']:.0%}   Hit@4: {summary['retrieval_hit_at_4']:.0%}"
          f"   MRR: {summary['retrieval_mrr']:.2f}")
    print(f"Answers    RAG avg score: {summary['rag_avg_correctness']:.2f}/5"
          f"   scored 4+: {summary['rag_share_correct']:.0%}"
          f"   contradictions: {summary['rag_contradiction_rate']:.0%}")
    if not args.skip_baseline:
        print(f"Baseline   no-RAG avg score: {summary['baseline_avg_correctness']:.2f}/5"
              f"   scored 4+: {summary['baseline_share_correct']:.0%}")
    print(f"Off-topic  declined: {summary['off_topic_decline_rate']:.0%}")
    print(f"Speed      average RAG answer time: {summary['rag_avg_seconds']:.1f}s")
    print(f"\nSaved to {OUT_DIR}/ (results.csv, off_topic.csv, summary.json)")


if __name__ == "__main__":
    main()