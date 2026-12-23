# app.py
# The web page for the HR policy assistant (Streamlit).
# It only calls ask() from answer.py. The pipeline itself is not changed.

# ----- Section 1: Imports -----
import streamlit as st   # builds the web page

# Page settings: must be the first Streamlit command
st.set_page_config(page_title="HR Policy Assistant", page_icon="📘")

# ----- Section 2: Settings -----
MAX_HISTORY = 10         # how many recent questions each visitor sees
MAX_QUESTIONS = 20       # questions allowed per visit (protects the free API limits)
MAX_SAVED = 500          # how many answers the query cache keeps

EXAMPLES = [
    "How long is the probation period?",
    "do we get the day off on our bday?",
    "Can I bring my dog to the office?",
]


# ----- Section 3: Load the pipeline and the query cache -----

@st.cache_resource(show_spinner="Loading the models. The first time takes a little while...")
def load_pipeline():
    """Import the pipeline once. The import loads the models, so we do it here
    to show a loading message, and Streamlit keeps it ready for every visitor."""
    from answer import ask
    from retrieval import chunk_by_id
    return ask, chunk_by_id


@st.cache_resource
def get_query_cache():
    """The query cache: {cleaned question: result}. Shared by all visitors.
    It is emptied whenever the app restarts."""
    return {}


ask, chunk_by_id = load_pipeline()
query_cache = get_query_cache()

# Each visitor's own data. It disappears when they refresh or close the page.
st.session_state.setdefault("history", [])   # recent questions, newest first
st.session_state.setdefault("current", None) # the question and result shown now
st.session_state.setdefault("count", 0)      # how many times this visitor ran the pipeline


# ----- Section 4: Functions -----

def safe(text):
    """Stop Streamlit from reading $ signs as maths formulas."""
    return text.replace("$", "\\$")


def is_complete(result):
    """False if the rewrite or the meaning check failed (for example, an API limit).
    Such a result may be worse than usual, so we don't save it in the cache."""
    record = result["record"]
    rewrite_failed = record["rewritten"] is None
    check_failed = record["path"] == "B" and record["same_meaning"] is None
    return not (rewrite_failed or check_failed)


def get_result(question):
    """Return the saved answer if this question was asked before, else run the pipeline."""
    key = " ".join(question.lower().split())   # ignore capitals and extra spaces
    if key in query_cache:
        return query_cache[key]

    if st.session_state.count >= MAX_QUESTIONS:
        st.warning(f"You've reached the limit of {MAX_QUESTIONS} questions for this visit.")
        return None

    st.session_state.count += 1
    try:
        with st.spinner("Searching the handbook..."):
            result = ask(question)             # the whole pipeline
    except Exception as error:
        print(f"Pipeline error: {error!r}")    # details go to the terminal, not the page
        st.error("Something went wrong. Please try again in a minute.")
        return None

    if is_complete(result):
        if len(query_cache) >= MAX_SAVED:      # cache is full: remove the oldest answer
            query_cache.pop(next(iter(query_cache)))
        query_cache[key] = result
    return result


def ask_later(question):
    """Used by buttons: remember which question to run when the page reloads."""
    st.session_state.pending = question


def show_again(item):
    """Used by the recent questions list: show a past answer again."""
    st.session_state.current = item


# ----- Section 5: Sidebar with the recent questions -----
sidebar = st.sidebar.container()   # filled at the end, so it includes the newest question


# ----- Section 6: The page -----
st.title("HR Policy Assistant")
st.write("Ask a question about GitLab's public People Group handbook. "
         "Answers come only from the handbook, with links to the source.")
st.info("Work in progress: this assistant is still being evaluated, so check the source "
        "before relying on an answer. It is a student project, not an official GitLab tool.")

with st.form("question_form"):
    typed = st.text_input("Your question", max_chars=300,
                          placeholder="For example: How long is the probation period?")
    submitted = st.form_submit_button("Ask")

# The question to run now: typed in the box, or chosen with a button
question = st.session_state.pop("pending", None)
if submitted and typed.strip():
    question = typed.strip()

if question:
    result = get_result(question)
    if result:
        item = {"question": question, "result": result}
        st.session_state.current = item
        # Add to the recent questions: newest first, no repeats, at most MAX_HISTORY
        others = [h for h in st.session_state.history if h["question"] != question]
        st.session_state.history = [item] + others[:MAX_HISTORY - 1]

# Before the first question: show a few examples to click
if st.session_state.current is None:
    st.write("Or try one of these:")
    for example in EXAMPLES:
        st.button(example, on_click=ask_later, args=(example,))


# ----- Section 7: Show the answer -----
if st.session_state.current:
    result = st.session_state.current["result"]
    st.subheader(safe(st.session_state.current["question"]))
    st.markdown(safe(result["text"]))

    # "Did you mean ...?": let the visitor accept the suggestion with one click
    if result["outcome"] == "clarify":
        suggestion = result["record"]["rewritten"]
        st.button("Yes, search for that", on_click=ask_later, args=(suggestion,))

    # The sources the answer cites, each with its handbook text
    if result["sources"]:
        st.markdown("**Sources**")
        for source in result["sources"]:
            st.markdown(f"[{source['n']}] [{safe(source['title'])}]({source['link']}): "
                        f"{safe(source['section'])}")
            with st.expander(f"Read the text of source {source['n']}"):
                text = chunk_by_id[source["chunk_id"]]["text"]
                body = text.split("\n\n", 1)[-1]   # leave out the header line
                st.markdown(safe(body))

# Fill the sidebar
with sidebar:
    st.header("Recent questions")
    if not st.session_state.history:
        st.caption("Your questions will appear here. Only you can see them, "
                   "and they disappear when you close the page.")
    for i, item in enumerate(st.session_state.history):
        st.button(item["question"], key=f"history_{i}", on_click=show_again, args=(item,))