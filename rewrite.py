# rewrite.py
# 1. Rewrites informal employee questions into standard HR terms with an LLM (Groq).
# 2. Checks whether a rewrite still means the same as the original question
#    (with Jev, or with the Groq LLM for comparison).

# ----- Section 1: Imports -----
import time                      # to measure how long each call takes
from dotenv import load_dotenv   # reads the .env file (API keys)
from groq import Groq            # Groq's Python package
from typesafe_sdk import TypeSafeClient, Noul   # NEW: Jev (TypeSafe's package)

# ----- Section 2: Settings -----
REWRITE_MODEL = "openai/gpt-oss-20b"   # small, fast model: simple jobs
TEMPERATURE = 0                        # same input -> (nearly) same output every time
MAX_TOKENS = 300                       # room for the model's short thinking + the reply
REASONING_EFFORT = "low"               # think only a little: simple task, faster
PROMPT_VERSION = "v1"                  # change this whenever the rewrite prompt changes

MEANING_BACKEND = "jev"     # NEW: "jev" or "llm" (which one does the meaning check)
MEANING_THRESHOLD = 0.8     # NEW: Jev probability needed to count as "same meaning".
                            # PLACEHOLDER: tune on the dev set ("trial phase" scored 0.83)

# Rewrite prompt (v1). The question goes in the user message.
SYSTEM_PROMPT = """You are a search query optimizer for an HR policy retrieval system.
Rewrite the user's question in standard HR terminology to improve document retrieval.

Rules:
- Preserve the original intent.
- Do not add facts, numbers, names or details not in the question.
- Do not answer the question.
- If the question is already clear, change it minimally.
- Return only the rewritten question, on one line, without quotes or explanations."""

# Meaning-check prompt for the LLM backend
MEANING_PROMPT = """You compare two questions sent to an HR policy assistant.
Answer "yes" if both ask for the same information, with the same intent and scope.
Otherwise answer "no".
Reply with one word only: yes or no."""

# NEW: meaning-check question for Jev (phrased so that HIGH = yes)
JEV_QUESTIONS = {
    "same_meaning": Noul(
        instructions="Do question_1 and question_2 ask for the same information, "
                     "with the same intent and scope?"
    )
}


# ----- Section 3: The clients -----
load_dotenv()                  # makes GROQ_API_KEY and TYPESAFE_API_KEY available
client = Groq()                # Groq: finds its key automatically
jev_client = TypeSafeClient()  # NEW: Jev: finds its key automatically


# ----- Section 4: Helper to call the LLM -----

def ask_llm(system_prompt, user_message):
    """Send one system + user message to the model. Returns (reply_text, seconds)."""
    start = time.perf_counter()
    response = client.chat.completions.create(
        model=REWRITE_MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message},
        ],
        temperature=TEMPERATURE,
        max_completion_tokens=MAX_TOKENS,
        reasoning_effort=REASONING_EFFORT,
    )
    seconds = time.perf_counter() - start
    text = (response.choices[0].message.content or "").strip()
    return text, seconds


# ----- Section 5: Rewriting -----

def rewrite_query(question):
    """Return (rewritten_question, seconds_taken).
    Falls back to the original question if the model returns nothing."""
    text, seconds = ask_llm(SYSTEM_PROMPT, question)

    # Remove quotes the model sometimes adds around its answer
    text = text.strip('"').strip("'").strip()

    # Safety net: if the reply is empty, use the original question
    if not text:
        return question, seconds
    return text, seconds


# ----- Section 6: Meaning check -----                         # CHANGED (whole section)

def same_meaning_llm(original, rewritten):
    """Groq yes/no check. Returns (True / False / None, info)."""
    try:
        text, seconds = ask_llm(MEANING_PROMPT,
                                f"Question 1: {original}\nQuestion 2: {rewritten}")
    except Exception:
        return None, {"backend": "llm", "probability": None, "seconds": 0.0}   # error: unknown

    info = {"backend": "llm", "probability": None, "seconds": seconds}
    answer = text.lower().strip(" .\"'")
    if answer.startswith("yes"):
        return True, info
    if answer.startswith("no"):
        return False, info
    return None, info                                   # unclear reply: unknown


def same_meaning_jev(original, rewritten):
    """Jev check. Returns (True / False / None, info); info includes the probability."""
    start = time.perf_counter()
    try:
        response = jev_client.system_one(
            state={"question_1": original, "question_2": rewritten},
            questions=JEV_QUESTIONS,
        )
        probability = response.answers["same_meaning"].noul   # 0 to 1: how sure it is "yes"
    except Exception:
        return None, {"backend": "jev", "probability": None, "seconds": 0.0}   # error: unknown

    info = {"backend": "jev", "probability": probability,
            "seconds": time.perf_counter() - start}
    return probability >= MEANING_THRESHOLD, info


def same_meaning(original, rewritten):
    """Use whichever backend MEANING_BACKEND names. Returns (True / False / None, info)."""
    if MEANING_BACKEND == "jev":
        return same_meaning_jev(original, rewritten)
    return same_meaning_llm(original, rewritten)


# ----- Section 7: Test (only runs when this file is run directly) -----   # CHANGED
if __name__ == "__main__":
    pairs = [
        ("How long is the probation period?", None),
        ("What is the trial phase for new hires?", None),
        ("Who do I report harassment to?", None),
        ("Can I bring my dog to the office?", None),
        # A deliberately WRONG rewrite, to check the meaning check says no
        ("Can I work from another country for a month?", "What is the relocation policy?"),
    ]
    for original, rewritten in pairs:
        if rewritten is None:
            rewritten, t = rewrite_query(original)
            print(f"\nOriginal:  {original}\nRewritten: {rewritten}  ({t:.2f} s)")
        else:
            print(f"\nOriginal:  {original}\nRewritten: {rewritten}  (deliberately wrong)")

        # Compare both meaning-check backends on the same pair
        jev_result, jev_info = same_meaning_jev(original, rewritten)
        llm_result, llm_info = same_meaning_llm(original, rewritten)
        p = jev_info["probability"]
        p_text = f"{p:.2f}" if p is not None else "error"
        print(f"   Jev: {jev_result} (p = {p_text}, {jev_info['seconds']:.2f} s)   "
              f"LLM: {llm_result} ({llm_info['seconds']:.2f} s)")