# pipeline.py
# The full retrieval decision flow:
#   Step 1: rewrite the question
#   Step 2: check the rewrite keeps the meaning (Jev)
#   Path A (same meaning): search with both, keep the question whose best chunk scores higher
#   Path B (different meaning / error): trust the original; if it finds nothing,
#           suggest the rewrite ("Did you mean...?") only if the rewrite finds an answer
#   Finally: answer, refuse, or clarify, based on the best reranker score

# ----- Section 1: Imports -----
from retrieval import bm25_search, semantic_search, rrf_combine, rerank, chunks, POOL_SIZE
from rewrite import rewrite_query, same_meaning

# ----- Section 2: Settings -----
ANSWER_THRESHOLD = 0.0   # lowest reranker score we answer with.
                         # PLACEHOLDER: will be tuned on the dev set
TOP_K = 5                # chunks returned (and later sent to the answering LLM)


# ----- Section 3: Helpers -----

def get_pool(queries):
    """BM25 top 20 + semantic top 20 for each question, combined with RRF.
    Returns the WHOLE pool (nothing cut)."""
    lists = []
    for q in queries:
        lists += [bm25_search(q, POOL_SIZE), semantic_search(q, POOL_SIZE)]
    return rrf_combine(lists, k=len(chunks))


def rerank_top(question, pool):
    """Rerank the pool with one question. Returns (top_k_results, best_score)."""
    top = rerank(question, pool, TOP_K)
    return top, top[0][1]


# ----- Section 4: The pipeline -----

def run_pipeline(question):
    """Returns a dictionary with the outcome ("answer", "refuse" or "clarify"),
    the chunks to use, a suggestion (for "clarify"), and a record of every decision."""
    record = {"question": question, "rewritten": None, "same_meaning": None,
              "meaning_probability": None,
              "path": None, "s_orig": None, "s_rew": None, "chosen": None}

    # ---- Step 1: rewrite ----
    try:
        rewritten, _ = rewrite_query(question)
    except Exception:
        rewritten = None                     # API error: no rewrite available
    record["rewritten"] = rewritten

    identical = rewritten is not None and rewritten.strip().lower() == question.strip().lower()

    # ---- Step 2: decide the path ----
    if rewritten is None:
        path = "B"                           # error: trust the original
    elif identical:
        path = "A1"                          # Path A with ONE question (no meaning check needed)
    else:
        same, info = same_meaning(question, rewritten)
        record["same_meaning"] = same
        record["meaning_probability"] = info["probability"]   # Jev's probability (None for the LLM check)
        path = "A2" if same is True else "B" # unknown (None) is treated as "no": play safe
    record["path"] = path

    # ---- Path A, one question ----
    if path == "A1":
        pool = get_pool([question])
        top, best = rerank_top(question, pool)
        record.update(s_orig=best, chosen="original")

    # ---- Path A, both questions: keep the better one ----
    elif path == "A2":
        pool = get_pool([question, rewritten])            # one combined pool
        top_o, s_o = rerank_top(question, pool)           # judged with the original
        top_r, s_r = rerank_top(rewritten, pool)          # judged with the rewrite
        record.update(s_orig=s_o, s_rew=s_r)
        if s_r > s_o:                                     # tie -> original
            top, best = top_r, s_r
            record["chosen"] = "rewritten"
        else:
            top, best = top_o, s_o
            record["chosen"] = "original"

    # ---- Path B: original first ----
    else:
        pool = get_pool([question])
        top, best = rerank_top(question, pool)
        record.update(s_orig=best, chosen="original")

        if best < ANSWER_THRESHOLD and rewritten is not None:
            # The original found nothing good: would the rewrite find an answer?
            pool_r = get_pool([rewritten])
            top_r, s_r = rerank_top(rewritten, pool_r)
            record["s_rew"] = s_r
            if s_r >= ANSWER_THRESHOLD:
                return {"outcome": "clarify", "suggestion": rewritten,
                        "chunks": [], "record": record}

    # ---- Final decision (Path A, and Path B when not clarifying) ----
    if best >= ANSWER_THRESHOLD:
        return {"outcome": "answer", "suggestion": None, "chunks": top, "record": record}
    return {"outcome": "refuse", "suggestion": None, "chunks": [], "record": record}


# ----- Section 5: Test (only runs when this file is run directly) -----
if __name__ == "__main__":
    questions = [
        "How long is the probation period?",
        "What is the trial phase for new hires?",
        "What is the trial period for new employees?",
        "Who do I report harassment to?",
        "Can I bring my dog to the office?",
    ]
    for q in questions:
        result = run_pipeline(q)
        r = result["record"]
        p = r["meaning_probability"]
        print(f"\nQ: {q}")
        print(f"   rewritten:    {r['rewritten']}")
        print(f"   same meaning: {r['same_meaning']} (p = {p if p is None else round(p, 2)})"
              f"   path: {r['path']}   chosen: {r['chosen']}")
        s_o = f"{r['s_orig']:.2f}" if r["s_orig"] is not None else "-"
        s_r = f"{r['s_rew']:.2f}" if r["s_rew"] is not None else "-"
        print(f"   S_orig: {s_o}   S_rew: {s_r}")
        print(f"   OUTCOME: {result['outcome'].upper()}")
        if result["suggestion"]:
            print(f"   Did you mean: {result['suggestion']}")
        for chunk, score in result["chunks"]:
            print(f"      {score:6.2f}  {chunk['chunk_id']:35}  [{chunk['section']}]")