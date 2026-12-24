# app.py
# The HR policy chatbot (Streamlit). Three pages: Chat, Results and About.
# The answers come from search_modes.py. The pipeline itself is not changed.

# ----- Section 1: Imports -----
import streamlit as st   # builds the web pages
from results_page import results_page   # NEW: the Results page (results_page.py)

# Page settings: must be the first Streamlit command
st.set_page_config(page_title="HR Policy Chatbot", page_icon=":material/policy:", layout="wide")

# ----- Section 2: Settings -----
MAX_QUESTIONS = 20       # questions allowed per visit (protects the free API limits)
MAX_SAVED = 500          # how many answers the query cache keeps
BOT_ICON = ":material/smart_toy:"     # picture next to the chatbot's messages
USER_ICON = ":material/person:"       # picture next to the visitor's messages

# The search types: {name used in the code: (name shown, short description)}
MODES = {
    "full": ("Full pipeline", "Recommended. Rewording, both searches and reranking"),
    "bm25": ("BM25", "Matches exact words"),
    "semantic": ("Semantic", "Matches meaning"),
    "hybrid": ("Hybrid", "BM25 and semantic together"),
}

# The topic cards on the first screen: (icon, topic, colour, example question)
TOPICS = [
    ("contract", "Contracts and probation", "blue", "How long is the probation period?"),
    ("flight_takeoff", "Relocation and visas", "violet",
     "When should I apply to relocate?"),
    ("trending_up", "Promotions and pay", "green", "What pay rise is typical with a promotion?"),
    ("shield_person", "Conduct and safety", "orange", "Who do I report harassment to?"),
]

# The logo at the top of the sidebar (a small drawing with the name next to it)
LOGO = """<svg xmlns="http://www.w3.org/2000/svg" width="236" height="44" viewBox="0 0 236 44">
<rect x="1" y="4" width="36" height="36" rx="9" fill="#3B74FF"/>
<path d="M12 13h14M12 19h14M12 25h8" stroke="white" stroke-width="2.6" stroke-linecap="round"/>
<path d="M21.5 29.5l3.5 3.5 6.5-7.5" stroke="#B9FFDC" stroke-width="2.8" fill="none"
 stroke-linecap="round" stroke-linejoin="round"/>
<text x="48" y="21" font-family="Inter,Arial,sans-serif" font-size="16.5" font-weight="700"
 fill="white">HR Policy</text>
<text x="48" y="38" font-family="Inter,Arial,sans-serif" font-size="13" fill="#A9BCE8">Chatbot</text>
</svg>"""

# Only the picture, without the name: shown when the sidebar is closed
LOGO_ICON = """<svg xmlns="http://www.w3.org/2000/svg" width="38" height="44" viewBox="0 0 38 44">
<rect x="1" y="4" width="36" height="36" rx="9" fill="#2457D6"/>
<path d="M12 13h14M12 19h14M12 25h8" stroke="white" stroke-width="2.6" stroke-linecap="round"/>
<path d="M21.5 29.5l3.5 3.5 6.5-7.5" stroke="#B9FFDC" stroke-width="2.8" fill="none"
 stroke-linecap="round" stroke-linejoin="round"/>
</svg>"""

# Extra styling that the theme file can't do. Names like .st-key-hero match key="hero" below.
STYLE = """<style>
.stMainBlockContainer {max-width: 1000px; padding-top: 5rem;}
[data-testid="stBottomBlockContainer"] {max-width: 1000px;}
[data-testid="stSidebar"] {background: linear-gradient(180deg, #0D1629 0%, #14274D 100%);}

/* The "Search type" title: bigger and bolder than its options */
[data-testid="stSidebar"] [data-testid="stRadio"] > label p {font-size: 1.15rem; font-weight: 700;}
[data-testid="stSidebar"] [data-testid="stRadio"] > label {margin-bottom: .5rem;}

/* The banner: navy, with a faint grid like graph paper */
.st-key-hero {
    background: linear-gradient(rgba(255,255,255,.045) 1px, transparent 1px) 0 0 / 28px 28px,
                linear-gradient(90deg, rgba(255,255,255,.045) 1px, transparent 1px) 0 0 / 28px 28px,
                linear-gradient(115deg, #0F1B33 0%, #17336E 60%, #2457D6 100%);
    border-radius: 16px; padding: 2.25rem 2.25rem 2rem;
}
.st-key-hero h1, .st-key-hero p {color: white;}
.st-key-hero h1 {font-size: 2.3rem; padding: 0 0 .6rem;}
.st-key-hero p {color: #D5E0FA; max-width: 60ch;}
.st-key-hero .stMarkdownBadge {background: rgba(255,255,255,.13) !important; color: white !important;}

/* The topic cards */
[class*="st-key-topic_"] {
    background: #131D33; border: 1px solid #263453; border-radius: 12px; padding: 1.2rem 1.3rem .9rem;
    transition: box-shadow .15s, border-color .15s;
}
[class*="st-key-topic_"]:hover {border-color: #4C82F7; box-shadow: 0 6px 20px rgba(76,130,247,.2);}
[class*="st-key-topic_"] button {text-align: left; justify-content: flex-start; padding: 0;}
[class*="st-key-topic_"] button p {color: #A3B1CD; font-size: 15px;}
[class*="st-key-topic_"] button:hover p {color: #8DB5FF;}

/* The visitor's messages: a blue bubble on the right */
[class*="st-key-user_"] [data-testid="stChatMessage"] {
    background: #2457D6; width: fit-content; max-width: 80%; margin-left: auto;
    border-radius: 14px 14px 4px 14px; padding: .65rem 1.1rem;
}
[class*="st-key-user_"] [data-testid="stChatMessage"] > div:first-child {display: none;}
[class*="st-key-user_"] p {color: white;}

/* The chatbot's messages: a dark card on the left */
[class*="st-key-bot_"] [data-testid="stChatMessage"] {
    background: #131D33; border: 1px solid #263453; border-radius: 4px 14px 14px 14px;
    padding: 1.1rem 1.25rem;
}
</style>"""


# ----- Section 3: Load the pipeline and the query cache -----

@st.cache_resource(show_spinner="Loading the models. The first time takes a little while...")
def load_pipeline():
    """Import the pipeline once. The import loads the models, so we do it here
    to show a loading message, and Streamlit keeps it ready for every visitor."""
    from pipeline import ANSWER_THRESHOLD
    from retrieval import chunk_by_id
    from search_modes import ask_with
    return ask_with, ANSWER_THRESHOLD, chunk_by_id


@st.cache_resource
def get_query_cache():
    """The query cache: {(search type, cleaned question): result}. Shared by all visitors.
    It is emptied whenever the app restarts."""
    return {}


# Each visitor's own data. It disappears when they refresh or close the page.
# A message looks like: {"role": ..., "text": ..., "result": {...} or None, "mode": ...}
st.session_state.setdefault("messages", [])
st.session_state.setdefault("count", 0)        # how many times this visitor ran the pipeline
st.session_state.setdefault("mode", "full")    # the chosen search type


# ----- Section 4: Getting an answer -----

def is_complete(result):
    """False if the rewrite or the meaning check failed (for example, an API limit).
    Such a result may be worse than usual, so we don't save it in the cache."""
    record = result["record"]
    if record is None:                         # simple searches don't have these steps
        return True
    rewrite_failed = record["rewritten"] is None
    check_failed = record["path"] == "B" and record["same_meaning"] is None
    return not (rewrite_failed or check_failed)


def get_reply(question, mode):
    """Return (text, result) for a question. Uses the saved answer if there is one."""
    key = (mode, " ".join(question.lower().split()))   # ignore capitals and extra spaces
    query_cache = get_query_cache()
    if key in query_cache:
        result = query_cache[key]
        return reply_text(result), result

    if st.session_state.count >= MAX_QUESTIONS:
        return f"You've reached the limit of {MAX_QUESTIONS} questions for this visit.", None

    st.session_state.count += 1
    try:
        ask_with, _, _ = load_pipeline()
        result = ask_with(mode, question)
    except Exception as error:
        print(f"Pipeline error: {error!r}")    # details go to the terminal, not the page
        return "Something went wrong. Please try again in a minute.", None

    if is_complete(result):
        if len(query_cache) >= MAX_SAVED:      # cache is full: remove the oldest answer
            query_cache.pop(next(iter(query_cache)))
        query_cache[key] = result
    return reply_text(result), result


def reply_text(result):
    """The text to show for a result."""
    if result["outcome"] == "clarify":
        return ("I couldn't find a clear answer to that. Did you mean this?\n\n"
                f"> {result['record']['rewritten']}")
    return result["text"]


# ----- Section 5: Showing a message -----

def safe(text):
    """Fix characters that Streamlit would show badly."""
    for narrow_space in ("\u202f", "\u2009", "\u00a0"):   # the LLM's special narrow spaces
        text = text.replace(narrow_space, " ")
    return text.replace("$", "\\$")                       # $ would be read as a maths formula


def show_sources(result):
    """The sources the answer cites, each with its handbook text."""
    _, _, chunk_by_id = load_pipeline()
    for source in result["sources"]:
        with st.expander(f"[{source['n']}] {safe(source['section'])}",
                         icon=":material/description:"):
            text = chunk_by_id[source["chunk_id"]]["text"]
            st.markdown(safe(text.split("\n\n", 1)[-1]))   # leave out the header line
            st.markdown(f"[Open this page in the handbook]({source['link']})")


def show_full_steps(result):
    """Explain in plain words how the full pipeline reached this answer."""
    _, answer_threshold, _ = load_pipeline()
    record = result["record"]

    # Step 1: the rewrite
    if record["rewritten"]:
        st.markdown(f"**1. Reworded your question:** {safe(record['rewritten'])}")
    else:
        st.markdown("**1. Reworded your question:** this step failed, so I used your own words")

    # Step 2: the meaning check
    probability = record["meaning_probability"]
    if probability is not None:
        verdict = "same meaning" if record["same_meaning"] else "not sure it's the same"
        st.markdown(f"**2. Checked the meaning:** {verdict}, `{probability:.0%}` match")
    elif record["path"] == "A1":
        st.markdown("**2. Checked the meaning:** not needed, the wording didn't change")
    else:
        st.markdown("**2. Checked the meaning:** no clear result")

    # Step 3: the search, and which question found better text
    chosen = "the reworded question" if record["chosen"] == "rewritten" else "your own words"
    score = record["s_rew"] if record["chosen"] == "rewritten" else record["s_orig"]
    st.markdown(f"**3. Searched the handbook:** best match found with {chosen}, "
                f"score `{score:.2f}`")

    # Step 4: the decision
    decision = {
        "answer": "enough evidence, so I answered",
        "refuse": "not enough evidence, so I didn't answer",
        "clarify": "not enough evidence, but the reworded question found a good match",
    }[result["outcome"]]
    st.markdown(f"**4. Decided:** {decision}")
    st.caption(f"The best match needs a score of at least {answer_threshold:g}. "
               "Even then, I don't answer if the text doesn't contain the answer.")


def show_simple_steps(result, mode):
    """Show what a simple search found, best match first."""
    st.markdown(f"**{MODES[mode][0]} search** with your own words. It found:")
    for rank, item in enumerate(result["found"], start=1):
        st.markdown(f"{rank}. {safe(item['section'])}  \n"
                    f"`{item['file']}` score `{item['score']:.3f}`")
    st.caption("Scores from different search types can't be compared with each other. "
               "This search skips the rewording, meaning check and reranking.")


def show_message(message, number):
    """Show one chat bubble. Answers also get their sources and steps.
    number is the message's position in the chat, used to give it its own key."""
    is_user = message["role"] == "user"
    with st.container(key=f"{'user' if is_user else 'bot'}_{number}"):
        show_bubble(message, USER_ICON if is_user else BOT_ICON)


def show_bubble(message, icon):
    """The inside of a chat bubble."""
    with st.chat_message(message["role"], avatar=icon):
        st.markdown(safe(message["text"]))
        result = message.get("result")
        if result:
            # Small labels: the outcome and the search type
            outcome = {"answer": ":green-badge[:material/verified: Answered from the handbook]",
                       "refuse": ":gray-badge[:material/block: Not enough evidence]",
                       "clarify": ":orange-badge[:material/help: Needs your confirmation]",
                       }[result["outcome"]]
            st.markdown(f"{outcome} :blue-badge[:material/search: {MODES[message['mode']][0]}]")
            if result["sources"]:
                st.markdown("**Sources**")
            show_sources(result)
            with st.expander("How I got this answer", icon=":material/account_tree:"):
                if result["record"]:
                    show_full_steps(result)
                else:
                    show_simple_steps(result, message["mode"])


# ----- Section 6: What the buttons do -----

def ask_later(question):
    """Remember which question to run when the page reloads."""
    st.session_state.pending = question


def new_chat():
    """Clear the conversation."""
    st.session_state.messages = []


def save_mode():
    """Remember the chosen search type, also after visiting the About page."""
    st.session_state.mode = st.session_state.mode_picker


# ----- Section 7: The Chat page -----

def chat_page():
    load_pipeline()   # load the models before the visitor asks anything

    with st.sidebar:
        st.button("New chat", icon=":material/add:", on_click=new_chat, width="stretch")
        st.session_state.setdefault("mode_picker", st.session_state.mode)
        st.radio(
            "Search type",
            options=list(MODES),
            format_func=lambda m: MODES[m][0],
            captions=[description for _, description in MODES.values()],
            key="mode_picker",
            on_change=save_mode,
        )
    mode = st.session_state.mode

    typed = st.chat_input("Ask about an HR policy", max_chars=300)   # the box at the bottom
    question = st.session_state.pop("pending", None) or (typed or "").strip()

    # Before the first question: the banner and the topic cards
    if not st.session_state.messages and not question:
        with st.container(key="hero"):
            st.title("Your HR policy questions, answered", anchor=False)
            st.markdown("Ask in your own words. You get an answer from GitLab's public "
                        "handbook, with the exact section it came from.")
            st.markdown(":gray-badge[24 handbook pages] :gray-badge[601 text sections] "
                        ":gray-badge[Answers cite their sources]")
        st.markdown("**Popular topics**")
        columns = st.columns(2)
        for i, (icon, topic, color, example) in enumerate(TOPICS):
            with columns[i % 2]:                      # cards go left, right, left, right
                with st.container(key=f"topic_{i}", gap="small"):
                    st.markdown(f":{color}-badge[:material/{icon}:] **{topic}**")
                    st.button(example, key=f"example_{i}", type="tertiary",
                              icon=":material/arrow_forward:", icon_position="right",
                              on_click=ask_later, args=(example,))
        st.caption("Please ask each question in full. The chatbot doesn't remember earlier "
                   "messages yet.")

    # The conversation so far
    for number, message in enumerate(st.session_state.messages):
        show_message(message, number)

    # A new question: show it, get the reply, show the reply
    if question:
        user_message = {"role": "user", "text": question}
        number = len(st.session_state.messages)
        show_message(user_message, number)
        with st.spinner("Searching the handbook..."):
            text, result = get_reply(question, mode)
        bot_message = {"role": "assistant", "text": text, "result": result, "mode": mode}
        show_message(bot_message, number + 1)
        st.session_state.messages += [user_message, bot_message]

    # "Did you mean ...?": let the visitor accept the last suggestion with one click
    if st.session_state.messages:
        last = st.session_state.messages[-1].get("result")
        if last and last["outcome"] == "clarify":
            st.button("Yes, search for that", type="primary",
                      on_click=ask_later, args=(last["record"]["rewritten"],))


# ----- Section 8: The About page -----

# The diagram, written in the Graphviz language: boxes, and arrows between them
DIAGRAM = """
digraph {
    bgcolor="transparent"; nodesep=0.35; ranksep=0.35;
    node [shape=box, style="filled", fillcolor="#17233E", color="#4C82F7",
          fontname="Inter, Arial", fontsize=13, fontcolor="#EDF2FC", margin="0.2,0.12"];
    edge [color="#7F92BA", arrowsize=0.7, fontname="Inter, Arial", fontsize=11,
          fontcolor="#A3B1CD"];

    question [label="Your question", fillcolor="#2457D6", fontcolor="white", color="#4C82F7"];
    rewrite  [label="1. Reword it in HR terms\\nLLM"];
    check    [label="2. Same meaning?\\nJev"];
    bm25     [label="3. Search by words\\nBM25"];
    semantic [label="3. Search by meaning\\nembeddings"];
    combine  [label="Combine both lists\\nReciprocal Rank Fusion"];
    rerank   [label="4. Pick the 5 best pieces\\nreranker"];
    decide   [label="5. Enough evidence?", fillcolor="#2457D6", fontcolor="white"];
    answer   [label="Answer\\nwith sources", fillcolor="#0B1220"];
    clarify  [label="Did you\\nmean...?", fillcolor="#0B1220"];
    refuse   [label="I don't\\nknow", fillcolor="#0B1220"];

    question -> rewrite -> check;
    check -> bm25; check -> semantic;
    bm25 -> combine; semantic -> combine;
    combine -> rerank -> decide;
    decide -> answer [label=" yes"];
    decide -> clarify [label=" maybe"];
    decide -> refuse [label=" no"];
}
"""


def about_page():
    st.title("About this chatbot")
    st.markdown(
        "This chatbot answers questions from 24 pages of GitLab's public People Group handbook. "
        "It shows where each answer comes from, and says \"I don't know\" when the handbook "
        "doesn't have the answer."
    )

    st.header("How it works")
    with st.container(horizontal_alignment="center"):
        st.graphviz_chart(DIAGRAM, width="content")
    st.markdown(
        "1. **Reword:** people ask \"trial phase\", but the handbook says \"probation\". "
        "An LLM rewrites the question in HR terms.\n"
        "2. **Check the meaning:** a second model, Jev, checks that the new wording still asks "
        "the same thing. If it isn't sure, your own words are used first.\n"
        "3. **Search:** one search matches exact words and the other matches meaning. "
        "The two lists are then combined.\n"
        "4. **Rerank:** another model reads the question with each piece of text and keeps "
        "the 5 best.\n"
        "5. **Decide:** if the evidence is strong enough, an LLM writes an answer using only "
        "that text. If not, the chatbot says so instead of guessing."
    )

    # CHANGED: the evaluation is finished
    st.info("In the final test, the chatbot answered 19 of 24 questions correctly, so it can be "
            "wrong. Check the source before relying on an answer. It is a student project, not "
            "an official GitLab tool.", icon=":material/science:")


# ----- Section 9: The menu and the styling -----
st.html(STYLE)
st.logo(LOGO, size="large", icon_image=LOGO_ICON)
page = st.navigation([
    st.Page(chat_page, title="Chat", icon=":material/chat:", default=True),
    st.Page(results_page, title="Results", icon=":material/bar_chart:", url_path="results"),  # NEW
    st.Page(about_page, title="About", icon=":material/info:", url_path="about"),
])
page.run()
