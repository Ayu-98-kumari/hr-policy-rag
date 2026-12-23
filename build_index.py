# build_index.py
# Turns every chunk into a vector with bge-small and saves them in Chroma.
# Run this once, and again whenever chunks.jsonl changes.

# ----- Section 1: Imports -----
import json                                            # reads chunks.jsonl
from pathlib import Path                               # file paths
import chromadb                                        # the vector database
from sentence_transformers import SentenceTransformer  # runs the embedding model

# ----- Section 2: Settings -----
CHUNKS_PATH = Path("data/processed/chunks.jsonl")
CHROMA_DIR = "chroma_db"                    # folder where Chroma saves its data
COLLECTION_NAME = "handbook_chunks"         # name of our "table" in Chroma
MODEL_NAME = "BAAI/bge-small-en-v1.5"       # embedding model (reads up to 512 tokens)


# ----- Section 3: Load the chunks -----
def load_chunks(path):
    """Read chunks.jsonl and return a list of chunk dictionaries."""
    chunks = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            chunks.append(json.loads(line))   # one line = one chunk
    return chunks


chunks = load_chunks(CHUNKS_PATH)
texts = [c["text"] for c in chunks]           # just the text of each chunk
print(f"Loaded {len(chunks)} chunks")


# ----- Section 4: Turn every chunk into a vector -----
# First run downloads the model (~130 MB); after that it loads from your Mac
model = SentenceTransformer(MODEL_NAME)

embeddings = model.encode(
    texts,
    batch_size=32,               # embed 32 chunks at a time (faster)
    normalize_embeddings=True,   # same length for every vector (standard for cosine)
    show_progress_bar=True,      # shows a progress bar in the terminal
)
# embeddings.shape = (number of chunks, numbers per vector)
print(f"Made {embeddings.shape[0]} vectors, each with {embeddings.shape[1]} numbers")


# ----- Section 5: Save in Chroma -----
client = chromadb.PersistentClient(path=CHROMA_DIR)   # opens/creates the chroma_db folder

# Delete the old collection if there is one, so old and new chunks never mix
try:
    client.delete_collection(COLLECTION_NAME)
except Exception:
    pass   # first run: nothing to delete

collection = client.create_collection(
    name=COLLECTION_NAME,
    metadata={"hnsw:space": "cosine"},   # measure closeness with cosine similarity
)

collection.add(
    ids=[c["chunk_id"] for c in chunks],       # e.g. "anti-harassment#15"
    embeddings=embeddings.tolist(),            # the vectors (as plain Python lists)
    documents=texts,                           # the chunk text
    metadatas=[                                # information for citations
        {"file": c["file"], "title": c["title"], "section": c["section"], "link": c["link"]}
        for c in chunks
    ],
)

print(f"Saved {collection.count()} chunks in Chroma ({CHROMA_DIR}/)")