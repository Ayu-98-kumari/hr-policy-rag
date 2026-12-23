# check_tokens.py
# Counts the real number of tokens in each chunk, using bge-small's own tokenizer,
# to check that every chunk fits in the model's 512-token limit.

import json
from sentence_transformers import SentenceTransformer

model = SentenceTransformer("BAAI/bge-small-en-v1.5")
tokenizer = model.tokenizer   # the model's own tokenizer (sub-word pieces)

# Load the chunks
with open("data/processed/chunks.jsonl", encoding="utf-8") as f:
    chunks = [json.loads(line) for line in f]

# Count tokens for each chunk
counts = []
for c in chunks:
    n_tokens = len(tokenizer.encode(c["text"]))   # number of tokens in this chunk
    counts.append((n_tokens, c["chunk_id"]))

counts.sort(reverse=True)   # biggest first

print(f"Model limit: {model.max_seq_length} tokens")
print(f"Chunks over the limit: {sum(1 for n, _ in counts if n > model.max_seq_length)}")
print("Biggest 5 chunks:")
for n, chunk_id in counts[:5]:
    print(f"  {n} tokens  {chunk_id}")