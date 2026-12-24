# results_page.py
# The results dashboard on the Home page: an interactive view of the final test.
# This file prepares the data. The dashboard itself is in the dashboard/ folder:
#   dashboard.js  = what it does (filters, clicks, animation)
#   dashboard.css = how it looks (colours, sizes, layout)
# It only reads saved results. It makes no Groq or Jev calls and doesn't use the pipeline.

# ----- Section 1: Imports -----
import json                    # reads the saved results
from pathlib import Path       # file paths

import streamlit as st         # builds the web page

# ----- Section 2: Settings -----
TEST_PATH = Path("data/eval/final_test_results.json")   # saved by final_test.py
DEV_PATH = Path("data/eval/dev_retrieval.json")         # saved by eval_retrieval.py
DASHBOARD_DIR = Path("dashboard")

OLD_LIMIT, NEW_LIMIT = 0, -7.5       # the first refusal limit, and the tuned one

# The 5 answers I didn't mark as correct: {id: (my mark, what went wrong)}
MISTAKES = {
    "q01": ("wrong", "The search matched \"five years\" to a Dutch tax ruling instead of the "
                     "work anniversary gift."),
    "q30": ("wrong", "It used the process for physical threats, not the one for a rude coworker."),
    "q20": ("wrong", "It refused, although the handbook does cover this."),
    "q12": ("partly", "The rule is correct, but it starts with \"Yes\" when the answer is \"No\"."),
    "q40": ("partly", "It gives the rule, but doesn't say that Brazil isn't on the list."),
}

# The 15 questions in the list: all 5 mistakes, 7 correct answers and 3 refusals.
# The other 15 count in every number and chart, and all 30 are on GitHub
LISTED = [*MISTAKES, "q33", "q31", "q02", "q11", "q26", "q27", "q38", "q44", "q49", "q46"]
ALL_ANSWERS = ("https://github.com/Ayu-98-kumari/hr-policy-rag/blob/main/"
               "data/eval/final_test_answers.txt")

# This page is wider than the others, so more of the dashboard fits on the screen
WIDE = ("<style>.stMainBlockContainer {max-width: 1320px; padding: 3.25rem 2.5rem 6rem;}"
        "@media (max-width: 640px) {.stMainBlockContainer {padding: 4rem 1rem 6rem;}}</style>")


# ----- Section 3: Prepare the data -----

@st.cache_data
def load_data():
    """Read both result files and keep only what the dashboard needs.
    Streamlit remembers the result, so the files are read once."""
    test = json.loads(TEST_PATH.read_text(encoding="utf-8"))["questions"]
    dev = json.loads(DEV_PATH.read_text(encoding="utf-8"))["pipeline_records"]

    questions = []
    for qid, r in test.items():
        answerable = r["group"] == "answerable"
        # My mark: a known mistake, or correct. A right refusal has its own mark
        mark, reason = MISTAKES.get(qid, ("correct" if answerable else "refused", None))
        questions.append({
            "id": qid,
            "type": r["type"] if answerable else "unanswerable",
            "question": r["question"], "expected": r["expected"], "answer": r["answer"],
            "mark": mark, "reason": reason, "listed": qid in LISTED,
            "answered": r["outcome"] == "answer", "seconds": r["seconds"],
            "ranks": r["ranks"] if answerable else None,   # where each search put the right section
        })
    order = ["wrong", "partly", "correct", "refused"]      # mistakes first
    questions.sort(key=lambda q: order.index(q["mark"]))

    points = [{
        "question": r["question"],
        "good": r["type"] != "unanswerable",
        # the score of the question version the pipeline chose
        "score": r["s_rew"] if r["chosen"] == "rewritten" else r["s_orig"],
    } for r in dev if r["type"] != "partial"]              # partial ones fit neither group

    return {"questions": questions, "dev": points, "limit": NEW_LIMIT, "old_limit": OLD_LIMIT,
            "all_answers": ALL_ANSWERS}


# ----- Section 4: The page -----

def results_page():
    st.html(WIDE)
    if not (TEST_PATH.exists() and DEV_PATH.exists()):
        st.info("The results files are missing.")
        return

    # Give the dashboard its look and its behaviour, then send it the data
    dashboard = st.components.v2.component(
        "results_dashboard",
        html='<div class="dash"></div>',
        css=(DASHBOARD_DIR / "dashboard.css").read_text(encoding="utf-8"),
        js=(DASHBOARD_DIR / "dashboard.js").read_text(encoding="utf-8"),
    )
    dashboard(data=load_data(), key="results_dashboard")

