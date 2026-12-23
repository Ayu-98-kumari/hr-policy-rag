# HR Policy Assistant

A question-answering assistant over GitLab's public People Group handbook.
It answers with citations, and says "I don't know" when the handbook doesn't
have enough evidence.

> **Work in progress.** The evaluation on a separate test set is still under way.
> This is a student project and is not affiliated with GitLab.

## How it works

1. **Rewrite:** an LLM rewrites informal questions into HR terms
   ("trial phase" becomes "probationary period")
2. **Meaning check:** Jev checks that the rewrite still asks the same thing
3. **Search:** BM25 and semantic search, combined with Reciprocal Rank Fusion
4. **Rerank:** a cross-encoder picks the 5 most relevant chunks
5. **Decide:** answer, refuse, or ask "Did you mean...?"
6. **Answer:** an LLM answers only from those chunks and cites each source

## Data

24 handbook pages, split by headings into 601 chunks. Small sections are merged
with their parent, and long ones are split at the end of a sentence.

## Tech

Python, Streamlit, Chroma, sentence-transformers (bge-small and a MiniLM
cross-encoder), rank-bm25, Groq (gpt-oss-20b and gpt-oss-120b), TypeSafe Jev

## Run it locally

Create a `.env` file with your own keys:

```
GROQ_API_KEY=your_key
TYPESAFE_API_KEY=your_key
```

Then run:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

## Credit

The handbook text in `data/` and `chroma_db/` comes from the
[GitLab Handbook](https://gitlab.com/gitlab-com/content-sites/handbook),
copyright GitLab. Its license is in `LICENSE-GITLAB-HANDBOOK`. The text was
cleaned and split into chunks for this project.