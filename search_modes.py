# search_modes.py
# Lets the chat page use different search types.
#   "full"     -> your complete pipeline, exactly as before (ask() in answer.py)
#   "bm25", "semantic", "hybrid" -> one simple search, then the same answering LLM
# It only calls functions that already exist, so the pipeline files don't change.

# ----- Section 1: Imports -----
from answer import ask, generate_answer   # the full pipeline, and the answering step
from retrieval import search              # one function for every search method

# ----- Section 2: Settings -----
TOP_K = 5   # how many chunks the answering LLM receives (same as the full pipeline)


# ----- Section 3: Answer with the chosen search type -----

def ask_with(mode, question):
    """Answer a question with the chosen search type.
    Always returns: outcome, text, sources, record (full pipeline only),
    and found (simple searches only: the top chunks with their scores)."""
    if mode == "full":
        return {**ask(question), "found": None}

    # Simple search: the visitor's own words, no rewriting, no Jev, no reranker
    chunks = search(question, method=mode, strategy="original", k=TOP_K)

    # The answering LLM still refuses if these chunks don't contain the answer
    out = generate_answer(question, chunks)
    return {
        "outcome": "refuse" if out["refused"] else "answer",
        "text": out["answer"],
        "sources": out["sources"],
        "record": None,
        "found": [{"section": c["section"], "file": c["file"], "score": float(s)}
                  for c, s in chunks],
    }
