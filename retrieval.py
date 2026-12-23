# retrieval.py
# Search over the chunks.
# BM25, semantic search, hybrid (RRF), reranking,
# and query strategies: original, rewritten (by an LLM), or both.

# ----- Section 1: Imports -----
import json                      # reads chunks.jsonl
import re                        # splits text into words
from pathlib import Path         # file paths
from rank_bm25 import BM25Okapi  # the BM25 scoring algorithm
import chromadb                  # the vector database
from sentence_transformers import SentenceTransformer, CrossEncoder
from rewrite import rewrite_query   # NEW: the LLM query rewriting function (rewrite.py)

# ----- Section 2: Settings -----
CHUNKS_PATH = Path("data/processed/chunks.jsonl")
CHROMA_DIR = "chroma_db"                  # where build_index.py saved the vectors
COLLECTION_NAME = "handbook_chunks"       # must match build_index.py
MODEL_NAME = "BAAI/bge-small-en-v1.5"     # must be the SAME model used in build_index.py

# bge's recommended instruction, added in front of QUESTIONS only (not chunks)
QUERY_INSTRUCTION = "Represent this sentence for searching relevant passages: "

POOL_SIZE = 20   # how many results to take from EACH search before combining
RRF_K = 60       # standard RRF constant

RERANKER_NAME = "cross-encoder/ms-marco-MiniLM-L-6-v2"   # the reranker model

METHODS = ["bm25", "semantic", "hybrid", "rerank"]        # NEW: the 4 retrieval methods
STRATEGIES = ["original", "rewritten", "both"]            # NEW: the 3 query strategies


# ----- Section 3: Load the chunks -----

def load_chunks(path):
    """Read chunks.jsonl and return a list of chunk dictionaries."""
    chunks = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            chunks.append(json.loads(line))   # one line = one chunk
    return chunks


chunks = load_chunks(CHUNKS_PATH)

# Look up a chunk by its id, e.g. chunk_by_id["anti-harassment#15"]
chunk_by_id = {c["chunk_id"]: c for c in chunks}


# ----- Section 4: BM25 -----

def tokenize(text):
    """Lowercase the text and split it into words (letters and numbers only)."""
    return re.findall(r"[a-z0-9]+", text.lower())


# Build the BM25 index once: every chunk turned into a list of words
bm25 = BM25Okapi([tokenize(c["text"]) for c in chunks])


def bm25_search(query, k=5):
    """Return the top k chunks for the query, as a list of (chunk, score)."""
    scores = bm25.get_scores(tokenize(query))   # one score per chunk

    # Positions of the k highest scores, best first
    top = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:k]

    return [(chunks[i], scores[i]) for i in top]


# ----- Section 5: Semantic search -----

# Load the model (needed to turn each QUESTION into a vector)
model = SentenceTransformer(MODEL_NAME)

# Open the saved vectors (no re-embedding: build_index.py already did that)
client = chromadb.PersistentClient(path=CHROMA_DIR)
collection = client.get_collection(COLLECTION_NAME)


def semantic_search(query, k=5):
    """Return the top k chunks closest in meaning, as a list of (chunk, similarity)."""
    # Add bge's instruction in front of the question, then turn it into a vector
    query_vector = model.encode(QUERY_INSTRUCTION + query, normalize_embeddings=True).tolist()

    # Ask Chroma for the k closest chunk vectors
    results = collection.query(query_embeddings=[query_vector], n_results=k)

    ids = results["ids"][0]              # [0] = results for our one question
    distances = results["distances"][0]

    # Convert distance to similarity (higher = better), and look up each full chunk
    return [(chunk_by_id[i], 1 - d) for i, d in zip(ids, distances)]


# ----- Section 6: RRF and hybrid search -----                   # CHANGED

def rrf_combine(result_lists, k=5):                               # NEW
    """Combine ANY number of ranked lists with Reciprocal Rank Fusion.
    Returns the top k as a list of (chunk, rrf_score). Duplicates appear once."""
    rrf_scores = {}   # chunk_id -> RRF score
    for results in result_lists:
        for rank, (chunk, _) in enumerate(results, start=1):
            cid = chunk["chunk_id"]
            rrf_scores[cid] = rrf_scores.get(cid, 0) + 1 / (RRF_K + rank)

    # Sort chunk ids by RRF score, best first
    best = sorted(rrf_scores, key=lambda cid: rrf_scores[cid], reverse=True)[:k]
    return [(chunk_by_id[cid], rrf_scores[cid]) for cid in best]


def hybrid_search(query, k=5, pool_size=POOL_SIZE):               # CHANGED: now uses rrf_combine
    """BM25 top pool_size + semantic top pool_size, combined with RRF."""
    return rrf_combine([bm25_search(query, pool_size), semantic_search(query, pool_size)], k)


# ----- Section 7: Reranking (cross-encoder) -----              # CHANGED

# Load the reranker
reranker = CrossEncoder(RERANKER_NAME)


def rerank(question, candidates, k=5):                            # NEW
    """Re-score any list of (chunk, score) candidates with the cross-encoder.
    Returns the top k as a list of (chunk, rerank_score)."""
    pairs = [(question, chunk["text"]) for chunk, _ in candidates]   # read question + chunk together
    scores = reranker.predict(pairs)                                  # one score per pair
    ranked = sorted(zip(candidates, scores), key=lambda x: x[1], reverse=True)[:k]
    return [(chunk, float(score)) for (chunk, _), score in ranked]


def rerank_search(query, k=5, pool_size=POOL_SIZE):               # CHANGED: now uses rerank()
    """Whole hybrid pool → cross-encoder → top k."""
    candidates = hybrid_search(query, k=pool_size * 2, pool_size=pool_size)
    return rerank(query, candidates, k)


# ----- Section 8: One search function for every combination -----   # NEW (whole section)

def search(question, method="rerank", strategy="original", k=5,
           rewritten=None, rerank_with="original", pool_size=POOL_SIZE):
    """Search with any method ("bm25", "semantic", "hybrid", "rerank")
    and any query strategy ("original", "rewritten", "both").

    rewritten:   pass a rewrite you already have, to avoid another API call
    rerank_with: which question the reranker reads ("original" or "rewritten")
    Returns the top k as a list of (chunk, score)."""

    # 1. Which question(s) to search with
    if strategy == "original":
        queries = [question]
    else:
        if rewritten is None:
            rewritten, _ = rewrite_query(question)   # one LLM call
        queries = [rewritten] if strategy == "rewritten" else [question, rewritten]

    # 2. One ranked list per (search, question)
    if method == "bm25":
        lists = [bm25_search(q, pool_size) for q in queries]
    elif method == "semantic":
        lists = [semantic_search(q, pool_size) for q in queries]
    elif method in ("hybrid", "rerank"):
        lists = []
        for q in queries:
            lists += [bm25_search(q, pool_size), semantic_search(q, pool_size)]
    else:
        raise ValueError(f"Unknown method: {method}")

    # 3a. Rerank: combine everything into ONE pool, then let the cross-encoder pick the top k
    if method == "rerank":
        pool = rrf_combine(lists, k=len(chunks))   # the whole pool, nothing cut yet
        rerank_question = question if rerank_with == "original" else queries[-1]
        return rerank(rerank_question, pool, k)

    # 3b. Only one list (e.g. BM25 with the original question): keep its own order
    if len(lists) == 1:
        return lists[0][:k]

    # 3c. Several lists: combine with RRF
    return rrf_combine(lists, k)


# ----- Section 9: Test (only runs when this file is run directly) -----   # CHANGED
if __name__ == "__main__":

    def rank_of(results, file, section):
        """Rank (1 = top) of the first chunk from the expected file + section, or 'miss'."""
        for rank, (chunk, _) in enumerate(results, start=1):
            if chunk["file"] == file and chunk["section"].startswith(section):
                return str(rank)
        return "miss"

    # (question, expected file, expected section); None = unanswerable
    tests = [
        ("How long is the probation period?", "contracts-probation-periods.md", "Probation Period"),
        ("What is the trial phase for new hires?", "contracts-probation-periods.md", "Probation Period"),
        ("What is the trial period for new employees?", "contracts-probation-periods.md", "Probation Period"),
        ("Who do I report harassment to?", "anti-harassment.md", "Reporting Alleged Harassment"),
        ("Can I bring my dog to the office?", None, None),
    ]

    for question, file, section in tests:
        rewritten, seconds = rewrite_query(question)   # rewrite ONCE, reuse for all 12
        print(f"\nQ: {question}")
        print(f"   rewritten: {rewritten}  ({seconds:.2f} s)")

        if file:
            print("   rank of correct section (top 5):")
        else:
            print("   unanswerable: reranker's top score (refusal signal):")
        print(f"   {'method':10} {'original':>9} {'rewritten':>10} {'both':>6}")

        for method in METHODS:
            row = []
            for strategy in STRATEGIES:
                results = search(question, method, strategy, rewritten=rewritten)
                if file:
                    row.append(rank_of(results, file, section))
                elif method == "rerank":
                    row.append(f"{results[0][1]:.2f}")   # top reranker score
                else:
                    row.append("-")                      # other scores aren't comparable
            print(f"   {method:10} {row[0]:>9} {row[1]:>10} {row[2]:>6}")