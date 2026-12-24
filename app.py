# app.py
# The HR policy chatbot (Streamlit). Three pages: Home, Chat and How it works,
# plus a small chat window that opens from every page.
# The answers come from search_modes.py. The pipeline itself is not changed.

# ----- Section 1: Imports -----
import re                # finds words in a question

import streamlit as st   # builds the web pages
from how_page import how_page           # the How it works page (how_page.py)
from results_page import results_page   # the results dashboard (results_page.py)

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

# About me: shown in the banner and in the chat
AUTHOR = "Ayushi Kumari"
AUTHOR_FIELD = "AI/ML and Data Analytics"
AUTHOR_LINE = "I build AI systems and measure how well they work."
GITHUB = "https://github.com/Ayu-98-kumari/hr-policy-rag"
LINKEDIN = "https://www.linkedin.com/in/ayushi-kumari-0898bb274/"

# A fixed reply to "Who built this chatbot?". It doesn't use the pipeline
AUTHOR_QUESTION = "Who built this chatbot?"
AUTHOR_REPLY = (
    f"That's **{AUTHOR}**! She built me to answer HR questions without making things up. Then she "
    "tested me on 30 of them and put all my results on the Home page, even the ones I got wrong. 😄"
    f"\n\n[GitHub]({GITHUB})" + (f" · [LinkedIn]({LINKEDIN})" if LINKEDIN else ""))

# The logo at the top of the page (a small drawing with the name next to it)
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
@import url("https://fonts.googleapis.com/css2?family=Nunito:wght@400;600;700&display=swap");   /* the chat font */
[class*="st-key-user_"] :is(p, li, h1, h2, h3), [class*="st-key-bot_"] :is(p, li, h1, h2, h3),
.st-key-chat_window :is(p, li, textarea), [data-testid="stChatInput"] textarea {
    font-family: Nunito, Inter, sans-serif !important; letter-spacing: .005em;
}
.stMainBlockContainer {max-width: 1000px; padding-top: 4rem;}
[data-testid="stHeader"] {height: 2.75rem; min-height: 2.75rem;}      /* a thinner bar at the top */
[data-testid="stBottomBlockContainer"] {max-width: 1000px;}
.stMainBlockContainer h1 {font-size: 1.6rem;}      /* page titles */
.stMainBlockContainer h2 {font-size: 1.2rem; padding: .4rem 0 .1rem;}     /* section titles */
.stMainBlockContainer > div > [data-testid="stElementContainer"] p {font-size: .86rem;}   /* normal text on a page */
[data-testid="stSidebar"] {background: linear-gradient(180deg, #0D1629 0%, #14274D 100%);}

/* The "Search type" title: bigger and bolder than its options */
[data-testid="stSidebar"] [data-testid="stRadio"] > label p {font-size: 1.15rem; font-weight: 700;}
[data-testid="stSidebar"] [data-testid="stRadio"] > label {margin-bottom: .5rem;}

/* The banner: navy, with a faint grid like graph paper */
.st-key-hero {
    background: linear-gradient(rgba(255,255,255,.045) 1px, transparent 1px) 0 0 / 28px 28px,
                linear-gradient(90deg, rgba(255,255,255,.045) 1px, transparent 1px) 0 0 / 28px 28px,
                linear-gradient(115deg, #0F1B33 0%, #18366F 55%, #2A57C2 100%);
    border-radius: 14px; padding: .95rem 1.1rem .95rem 1.4rem;
}
.st-key-hero h1, .st-key-hero p {color: white;}
.st-key-hero h1 {font-size: 1.85rem; line-height: 1.22; padding: 0 0 .35rem;}
.st-key-hero p {color: #C6D3EE; max-width: 62ch; font-size: .88rem;}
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

/* The button in the banner */
.st-key-hero button {border-radius: 8px; min-height: 32px; padding: .15rem .8rem;}
.st-key-hero button p {font-size: .84rem;}
.st-key-hero [data-testid="stBaseButton-secondary"] {background: rgba(255,255,255,.1); border-color: rgba(255,255,255,.35);}

/* The left bar: tech used and numbers */
.st-key-tech, .st-key-numbers {gap: .2rem;}
.st-key-tech [data-testid="stCaptionContainer"] {margin-bottom: 0 !important;}
.st-key-tech [data-testid="stCaptionContainer"] p {margin: .3rem 0 .15rem;}
.st-key-tech .stMarkdownBadge {margin-bottom: 4px;}
.st-key-tech p {font-size: .84rem; line-height: 1.85;}
.st-key-tech details {border: 0; background: none;}
.st-key-tech summary {padding: .2rem 0; background: none !important;}
.st-key-tech [data-testid="stExpanderDetails"] {padding: 0 0 .3rem;}
.st-key-tech [data-testid="stExpanderDetails"] [data-testid="stVerticalBlock"] {gap: .2rem;}
.st-key-numbers {border-top: 1px solid #33466F; padding-top: .9rem; margin-top: .3rem;}
.st-key-numbers p {font-size: 13px; color: #8FA0C0; line-height: 1.6;}

/* The card with my name in the banner */
.st-key-author {
    background: rgba(8,16,36,.38); border: 1px solid rgba(255,255,255,.18); border-radius: 11px;
    padding: .75rem 1rem .8rem; gap: .2rem;
}
.st-key-author h3 {color: white; padding: 0; font-size: 1.1rem;}
.st-key-author p {font-size: .8rem; line-height: 1.4; margin: 0;}
.st-key-author [data-testid="stMarkdownContainer"], .st-key-author [data-testid="stCaptionContainer"] {margin-bottom: 0 !important;}
.st-key-author a {background: rgba(255,255,255,.12); border-color: rgba(255,255,255,.3); min-height: 27px !important; padding: .05rem .55rem;}
.st-key-author a p {color: white;}

/* NEW: the round chat button in the corner */
.st-key-chat_bubble {position: fixed; right: 26px; bottom: 54px; width: auto !important; z-index: 999;}
.st-key-chat_bubble button {
    border-radius: 40px; padding: .5rem 1.05rem; border: 0;
    background: white; box-shadow: 0 8px 28px rgba(0,0,0,.55);
    transition: transform .15s;
}
.st-key-chat_bubble button:hover {transform: translateY(-3px);}
.st-key-chat_bubble button:hover {background: #E3EBFF;}
.st-key-chat_bubble button [data-testid="stIconMaterial"] {color: #14337F;}
.st-key-chat_bubble button p {color: #14337F; font-weight: 650; font-size: .88rem;}

/* NEW: the small chat window */
.st-key-chat_window {
    position: fixed; right: 26px; bottom: 54px; width: 410px !important; z-index: 999; overflow: hidden;
    background: rgba(52,72,122,.72); backdrop-filter: blur(16px); -webkit-backdrop-filter: blur(16px);   /* glass */
    border: 1px solid #7F9BDC; border-radius: 16px; padding-bottom: .9rem;
    box-shadow: 0 18px 60px rgba(0,0,0,.6); animation: chat-open .22s ease;
}
@keyframes chat-open {from {opacity: 0; transform: translateY(18px);}}
.st-key-chat_top {background: linear-gradient(115deg, #2A57C2, #4C82F7); padding: .55rem .6rem .55rem 1.1rem;}
.st-key-chat_top p {color: white;}
.st-key-chat_top > :first-child {margin-right: auto;}      /* pushes the two buttons to the right */
.st-key-chat_messages {padding: 0 .9rem; max-height: calc(100vh - 260px);}
.st-key-chat_messages a, [class*="st-key-steps_"] button p {color: #8DB5FF;}
.st-key-chat_input {padding: 0 .9rem;}
.st-key-chat_window [data-testid="stChatMessage"] {padding: .6rem .85rem; font-size: 15px;}
.st-key-chat_window [class*="st-key-bot_"] [data-testid="stChatMessage"] > div:first-child {display: none;}
.st-key-chat_window [data-testid="stMarkdownContainer"] p {font-size: 15.5px;}
@media (max-width: 640px) {
    .st-key-chat_window {right: 8px; left: 8px; bottom: 8px; width: auto !important;}
    .st-key-chat_bubble {right: 16px; bottom: 50px;}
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
st.session_state.setdefault("open_steps", None)   # which answer should show its steps
st.session_state.setdefault("chat_open", False)   # NEW: is the small chat window open?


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
    if re.search(r"\bwho (built|made|created|designed|developed)\b.*\b(you|chatbot|bot|app)\b",
                 question.lower()):
        return AUTHOR_REPLY, None                      # no pipeline needed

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


def show_message(message, number, small=False):                    # CHANGED: small
    """Show one chat bubble. Answers also get their sources and steps.
    number is the message's position in the chat, used to give it its own key.
    small=True is the short version for the small chat window."""
    is_user = message["role"] == "user"
    with st.container(key=f"{'user' if is_user else 'bot'}_{'small_' if small else ''}{number}"):
        if small:
            show_small_bubble(message, USER_ICON if is_user else BOT_ICON, number)
        else:
            show_bubble(message, USER_ICON if is_user else BOT_ICON, number)


def show_small_bubble(message, icon, number):                              # NEW
    """A bubble in the small window: the text, and links to the sources."""
    with st.chat_message(message["role"], avatar=icon):
        st.markdown(safe(message["text"]))
        for source in (message.get("result") or {}).get("sources", []):
            st.caption(f"[{source['n']}] [{safe(source['section'])}]({source['link']})")
        if message.get("result"):
            if st.button("See how I got this answer", type="tertiary", key=f"steps_{number}",
                         icon=":material/arrow_forward:", icon_position="right"):
                st.session_state.open_steps = number
                st.switch_page(CHAT)


def show_bubble(message, icon, number):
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
            with st.expander("How I got this answer", icon=":material/account_tree:",
                             expanded=number == st.session_state.open_steps):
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


def open_chat(question=None):                                      # NEW
    """Open the small chat window, and ask a question if one is given."""
    st.session_state.chat_open = True
    if question:
        st.session_state.pending = question


def close_chat():                                                  # NEW
    """Close the small chat window. The conversation is kept."""
    st.session_state.chat_open = False


def save_mode():
    """Remember the chosen search type, also after visiting another page."""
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
            st.title("Ask the HR policy chatbot", anchor=False)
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

    show_conversation(question, mode)                              # CHANGED: shared with the window


def show_conversation(question, mode, small=False):                # NEW: was inside chat_page
    """Show the conversation, and answer a new question if there is one.
    The Chat page and the small window both use this, so they share one conversation."""
    for number, message in enumerate(st.session_state.messages):
        show_message(message, number, small)

    # A new question: show it, get the reply, show the reply
    if question:
        user_message = {"role": "user", "text": question}
        number = len(st.session_state.messages)
        show_message(user_message, number, small)
        with st.spinner("Searching the handbook..."):
            text, result = get_reply(question, mode)
        bot_message = {"role": "assistant", "text": text, "result": result, "mode": mode}
        show_message(bot_message, number + 1, small)
        st.session_state.messages += [user_message, bot_message]

    # "Did you mean ...?": let the visitor accept the last suggestion with one click
    if st.session_state.messages:
        last = st.session_state.messages[-1].get("result")
        if last and last["outcome"] == "clarify":
            st.button("Yes, search for that", type="primary", key=f"accept_{small}",
                      on_click=ask_later, args=(last["record"]["rewritten"],))


# ----- Section 8: The small chat window -----                     # NEW (whole section)

@st.fragment   # only this window reloads when someone chats, so the dashboard behind it stays still
def chat_window(label="Ask the chatbot"):
    """The round button in the corner, or the open chat window.
    With an empty label, the button is only an icon, so it covers less of the page."""
    if not st.session_state.chat_open:
        with st.container(key="chat_bubble"):
            st.button(label, icon=":material/chat:", type="primary", on_click=open_chat,
                      key="open_chat", help=None if label else "Ask the chatbot")
        return

    with st.container(key="chat_window", gap="small"):
        # The top bar: name, full page, close
        with st.container(key="chat_top", horizontal=True, vertical_alignment="center", gap="xsmall"):
            st.markdown("**HR Policy Chatbot**")
            if st.button("", icon=":material/open_in_full:", type="tertiary", key="expand_chat",
                         help="Open the full chat page"):
                st.switch_page(CHAT)
            st.button("", icon=":material/close:", type="tertiary", on_click=close_chat,
                      key="close_chat", help="Close")

        messages = st.container(key="chat_messages", height=400, border=False, autoscroll=True)
        with st.container(key="chat_input"):
            typed = st.chat_input("Ask about an HR policy", max_chars=300, key="small_input")
        question = st.session_state.pop("pending", None) or (typed or "").strip()

        with messages:
            if not st.session_state.messages and not question:
                st.markdown("Hi! Ask me anything about GitLab's HR policies, or try one of these:")
                for i, (_, _, _, example) in enumerate(TOPICS):
                    st.button(example, key=f"small_example_{i}", on_click=ask_later, args=(example,))
                st.button(AUTHOR_QUESTION, key="small_author", icon=":material/person:",
                          on_click=ask_later, args=(AUTHOR_QUESTION,))
            load_pipeline()   # loads the models when the window opens for the first time
            show_conversation(question, st.session_state.mode, small=True)


# ----- Section 9: The Home page -----                             # NEW (whole section)

def home_page():
    """The banner, and the results dashboard below it."""
    with st.container(key="hero"):
        left, right = st.columns([2.5, 1], gap="medium", vertical_alignment="center")
        with left:
            # \u00a0 is a space that never breaks, so "I don't know" always stays together
            st.title('The HR chatbot that knows when to say "I\u00a0don\'t\u00a0know"', anchor=False)
            st.markdown("Answers from GitLab's public handbook, with sources.")
            if st.button("See how it works", icon=":material/account_tree:", key="hero_how"):
                st.switch_page(HOW)
        with right, st.container(key="author", gap="xsmall"):
            st.caption("Built by")
            st.markdown(f"### {AUTHOR}")
            st.markdown(f"**{AUTHOR_FIELD}**")
            st.markdown(AUTHOR_LINE)
            with st.container(horizontal=True, gap="small"):
                st.link_button("GitHub", GITHUB, icon=":material/code:")
                if LINKEDIN:
                    st.link_button("LinkedIn", LINKEDIN, icon=":material/person:")
    results_page()


# ----- Section 10: The left bar -----                           # NEW (whole section)

# The tech used, in groups: {group: (colour, names)}
TECH = {
    "Search": ("blue", ["Chroma", "BM25", "bge-small embeddings", "MiniLM reranker"]),
    "AI models": ("violet", ["gpt-oss-20b", "gpt-oss-120b", "Groq", "Jev"]),
    "App": ("green", ["Python", "Streamlit", "JavaScript"]),
}
NUMBERS = ["24 handbook pages, 601 text sections", "5 search setups compared", "30 test questions",
           "Student project, not affiliated with GitLab"]


def side_bar():
    """The tech used, and a small note about the size of the project."""
    with st.sidebar:
        # expanded=True: open at first. Change it to False to start closed
        with st.container(key="tech"), st.expander("**Tech used**", expanded=True):
            for group, (colour, names) in TECH.items():
                st.caption(group)
                st.markdown(" ".join(f":{colour}-badge[{name}]" for name in names))
        with st.container(key="numbers", gap="xsmall"):
            st.markdown("  \n".join(NUMBERS))        # two spaces + new line = a line break


# ----- Section 11: The menu and the styling -----                 # CHANGED
HOME = st.Page(home_page, title="Home", icon=":material/dashboard:", default=True)
CHAT = st.Page(chat_page, title="Chat", icon=":material/chat:", url_path="chat")
HOW = st.Page(how_page, title="How it works", icon=":material/account_tree:", url_path="how-it-works")

st.html(STYLE)
st.logo(LOGO, size="large", icon_image=LOGO_ICON)
page = st.navigation([HOME, CHAT, HOW])
if page != CHAT:      # the Chat page uses this space for its search types
    side_bar()
page.run()
if page != CHAT:      # the Chat page already is a chat, so it doesn't need the window
    chat_window(label="" if page == HOW else "Ask the chatbot")

