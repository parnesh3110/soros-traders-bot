"""
eval_page.py - The Evaluation page of the app.
Shows the results saved by evaluate.py (run: python evaluate.py).
"""
import json
import os

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

SUMMARY_FILE = "evaluation/summary.json"
RESULTS_FILE = "evaluation/results.csv"
OFF_TOPIC_FILE = "evaluation/off_topic.csv"
GOLD, BLUE = "#D4A84B", "#5B8DEF"


def stat(number, label):
    return f'<div class="stat"><div class="num">{number}</div><div class="lbl">{label}</div></div>'


def answer_quality_chart(summary):
    """Average judge score with and without retrieval."""
    names, values, colors = ["With RAG"], [summary["rag_avg_correctness"]], [GOLD]
    if "baseline_avg_correctness" in summary:
        names.append("Without RAG (LLM only)")
        values.append(summary["baseline_avg_correctness"])
        colors.append(BLUE)
    fig = go.Figure(go.Bar(x=names, y=values, marker_color=colors,
                           text=[f"{v:.2f} / 5" for v in values], textposition="outside"))
    fig.update_yaxes(range=[0, 5.6], title="Average correctness (1 to 5)")
    fig.update_layout(title="Answer quality: does retrieval help?", height=380,
                      margin=dict(l=10, r=10, t=60, b=10))
    return fig


def retrieval_by_topic_chart(summary):
    """Share of reworded questions where FAISS found the right QA pair in the top 4."""
    by_topic = summary["retrieval_hit_at_4_by_topic"]
    topics = list(by_topic)
    values = [by_topic[t] * 100 for t in topics]
    fig = go.Figure(go.Bar(x=topics, y=values, marker_color=GOLD,
                           text=[f"{v:.0f}%" for v in values], textposition="outside"))
    fig.update_yaxes(range=[0, 112], ticksuffix="%", title="Found in top 4")
    fig.update_layout(title="Retrieval accuracy by topic", height=380,
                      margin=dict(l=10, r=10, t=60, b=10))
    return fig


def evaluation_page():
    st.markdown(
        '<div class="page-header"><div class="ph-icon">🧪</div>'
        '<div><h2>How well does the bot work?</h2>'
        '<p>Automatic tests of retrieval, answer quality and off-topic handling.</p></div></div>',
        unsafe_allow_html=True,
    )

    if not os.path.exists(SUMMARY_FILE):
        st.info("No evaluation results yet. In the terminal, run `python evaluate.py`, "
                "then refresh this page.")
        return

    with open(SUMMARY_FILE) as f:
        s = json.load(f)
    qa = pd.read_csv(RESULTS_FILE)
    off = pd.read_csv(OFF_TOPIC_FILE) if os.path.exists(OFF_TOPIC_FILE) else pd.DataFrame()

    st.caption(
        f"Last run {s['run_at']} · {s['n_questions']} test questions + {s['n_off_topic']} off-topic · "
        f"LLM: {s['llm_model']} · Embeddings: {s['embedding_model']}"
    )
    st.markdown(
        '<div class="stats">'
        + stat(f"{s['retrieval_hit_at_4']:.0%}", "Right QA pair found in top 4 (Hit@4)")
        + stat(f"{s['rag_avg_correctness']:.2f} / 5", "Average answer correctness")
        + stat(f"{s['rag_share_correct']:.0%}", "Answers scored 4 or 5")
        + stat(f"{s['off_topic_decline_rate']:.0%}", "Off-topic questions declined")
        + stat(f"{s['rag_avg_seconds']:.1f}s", "Average answer time")
        + '</div>',
        unsafe_allow_html=True,
    )

    with st.expander("How we tested", icon=":material/science:"):
        st.markdown(
            "1. **Retrieval.** We picked questions from every topic in our dataset and had the LLM "
            "rewrite each one in different words, so the test isn't just exact matching. Then we "
            "checked where FAISS ranked the original QA pair: **Hit@1** (ranked first), "
            f"**Hit@4** (in the top 4 used for answering) and **MRR** "
            f"(mean reciprocal rank, 1.0 = always first). "
            f"Results: Hit@1 {s['retrieval_hit_at_1']:.0%}, Hit@4 {s['retrieval_hit_at_4']:.0%}, "
            f"MRR {s['retrieval_mrr']:.2f}.\n"
            "2. **Answer quality.** The bot answered each reworded question. An LLM judge compared "
            "the answer with the reference answer from our dataset and scored it from 1 to 5, and "
            f"flagged contradictions ({s['rag_contradiction_rate']:.0%} of answers). As a baseline, "
            "the same LLM answered the same questions **without** retrieval.\n"
            "3. **Off-topic handling.** Questions unrelated to Soros or the strategy should be declined, "
            "not answered from general knowledge.\n\n"
            "**Limitations:** the test set is small, and an LLM judge can be lenient or strict, so "
            "these numbers are indicative rather than exact."
        )

    left, right = st.columns(2)
    with left:
        st.plotly_chart(answer_quality_chart(s), key="eval_quality")
    with right:
        st.plotly_chart(retrieval_by_topic_chart(s), key="eval_topics")

    st.subheader("Where the bot struggled")
    weak = qa[(~qa["hit_at_4"].astype(bool)) | (qa["rag_correctness"].fillna(0) <= 2)]
    if weak.empty:
        st.success("Every test question was retrieved correctly and scored 3 or higher.")
    else:
        st.dataframe(
            weak[["label", "paraphrase", "rank", "rag_correctness", "judge_reason"]].rename(columns={
                "label": "Topic", "paraphrase": "Reworded question", "rank": "Rank (0 = not in top 4)",
                "rag_correctness": "Score", "judge_reason": "Judge's reason",
            }),
            hide_index=True,
        )

    with st.expander("All test results"):
        st.dataframe(qa, hide_index=True)
    if not off.empty:
        with st.expander("Off-topic tests"):
            st.dataframe(off, hide_index=True)