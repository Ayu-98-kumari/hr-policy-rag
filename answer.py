# answer.py
# The full question-answering flow:
#   pipeline.py decides answer / clarify / refuse;
#   for "answer", an LLM writes a cited answer using ONLY the top chunks.

# ----- Section 1: Imports -----
import re                        # finds citation numbers like [1] in the answer
import time                      # measures how long the answer takes
from dotenv import load_dotenv   # reads .env (GROQ_API_KEY)
from groq import Groq            # Groq's Python package
from pipeline import run_pipeline   # our retrieval decision flow

# ----- Section 2: Settings -----
ANSWER_MODEL = "openai/gpt-oss-120b"   # bigger model: careful reading of the sources
TEMPERATURE = 0                        # repeatable answers
MAX_TOKENS = 2000                      # room for medium thinking + the answer
REASONING_EFFORT = "medium"            # think more carefully than for rewriting
ANSWER_PROMPT_VERSION = "v1"           # change this whenever the prompt below changes

REFUSAL_TEXT = "I don't know based on the handbook."   # the exact refusal sentence

# The answering prompt (v1). {REFUSAL_TEXT} is filled in from the setting above,
# so the prompt and the code's refusal check always use the same sentence.
SYSTEM_PROMPT = f"""Answer questions about GitLab's HR policies using ONLY the numbered sources provided.

Rules:
- Do not use outside knowledge or make assumptions.
- Cite each factual sentence using its supporting source numbers, like [1] or [2][3].
- Preserve relevant policy conditions, exceptions and country-specific differences.
- If the sources are insufficient, reply exactly: {REFUSAL_TEXT}
- Be concise. Aim for 1–5 sentences."""


# ----- Section 3: The client -----
load_dotenv()      # makes GROQ_API_KEY available
client = Groq()    # finds the key automatically


# ----- Section 4: Functions -----

def format_sources(chunks):
    """Number the chunks as sources: [1], [2], ...
    (each chunk's text already starts with its title > section header)."""
    blocks = []
    for i, (chunk, _) in enumerate(chunks, start=1):
        blocks.append(f"[{i}]\n{chunk['text']}")
    return "\n\n".join(blocks)


def generate_answer(question, chunks):
    """Ask the LLM to answer from the chunks.
    Returns a dictionary: answer text, refused (True/False), cited sources, seconds."""
    user_message = f"Sources:\n\n{format_sources(chunks)}\n\nQuestion: {question}"

    start = time.perf_counter()
    response = client.chat.completions.create(
        model=ANSWER_MODEL,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},   # the rules
            {"role": "user", "content": user_message},      # sources + question
        ],
        temperature=TEMPERATURE,
        max_completion_tokens=MAX_TOKENS,
        reasoning_effort=REASONING_EFFORT,
    )
    seconds = time.perf_counter() - start

    text = (response.choices[0].message.content or "").strip()
    if not text:
        text = REFUSAL_TEXT   # safety net: an empty reply is never treated as an answer

    # NEW: the model sometimes cites as 【1†L1-L4】 or 【1】. Turn these into [1],
    # so the code below finds them and the app can show the sources
    text = re.sub(r"【(\d+)[^】]*】", r"[\1]", text)

    refused = text.startswith(REFUSAL_TEXT)

    # Find the citation numbers used in the answer, e.g. "[1]" "[3]" -> [1, 3]
    numbers = sorted({int(n) for n in re.findall(r"\[(\d+)\]", text)})
    numbers = [n for n in numbers if 1 <= n <= len(chunks)]   # ignore numbers that don't exist

    # Turn each cited number into a source the user can check
    sources = []
    for n in numbers:
        chunk = chunks[n - 1][0]   # [n - 1] because source [1] is position 0
        sources.append({"n": n, "title": chunk["title"], "section": chunk["section"],
                        "link": chunk["link"], "chunk_id": chunk["chunk_id"]})

    return {"answer": text, "refused": refused, "sources": sources, "seconds": seconds}


def ask(question):
    """The whole flow for one question. Returns the outcome, the text to show,
    the sources, and the pipeline's record of decisions."""
    result = run_pipeline(question)

    # Pipeline says "answer": let the LLM write a cited answer (it may still refuse)
    if result["outcome"] == "answer":
        out = generate_answer(question, result["chunks"])   # the ORIGINAL question
        outcome = "refuse" if out["refused"] else "answer"  # Layer 2 can still refuse
        return {"outcome": outcome, "text": out["answer"], "sources": out["sources"],
                "answer_seconds": out["seconds"], "record": result["record"]}

    # Pipeline says "clarify": suggest the rewrite (no LLM call)
    if result["outcome"] == "clarify":
        text = f'I couldn\'t find this in the handbook. Did you mean: "{result["suggestion"]}"?'
        return {"outcome": "clarify", "text": text, "sources": [],
                "answer_seconds": 0.0, "record": result["record"]}

    # Pipeline says "refuse": the fixed refusal sentence (no LLM call)
    return {"outcome": "refuse", "text": REFUSAL_TEXT, "sources": [],
            "answer_seconds": 0.0, "record": result["record"]}


# ----- Section 5: Test (only runs when this file is run directly) -----
if __name__ == "__main__":
    questions = [
        "How long is the probation period?",
        "What is the trial phase for new hires?",
        "Who do I report harassment to?",
        "Can I bring my dog to the office?",
    ]
    for q in questions:
        result = ask(q)
        print(f"\nQ: {q}")
        print(f"OUTCOME: {result['outcome'].upper()}   (answer took {result['answer_seconds']:.2f} s)")
        print(f"A: {result['text']}")
        for s in result["sources"]:
            print(f"   [{s['n']}] {s['title']} > {s['section']}")
            print(f"       {s['link']}")