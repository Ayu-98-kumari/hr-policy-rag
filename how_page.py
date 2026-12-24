# how_page.py
# The "How it works" page: an animated map of the pipeline.
# This file holds the example questions. The map itself is in the dashboard/ folder:
#   flow.js  = what it does (the steps, the arrows, the animation)
#   flow.css = how it looks
# It makes no Groq or Jev calls and doesn't use the pipeline.

# ----- Section 1: Imports -----
from pathlib import Path       # file paths

import streamlit as st         # builds the web page

# ----- Section 2: The examples -----
DASHBOARD_DIR = Path("dashboard")

# Four real questions. The numbers come from real runs of the chatbot on Dec 23 and 24.
# Each step is (name of the step in flow.js, what happened, number to show on the map).
EXAMPLES = [
    {"short": "Pay rise", "question": "What pay bump is typical when someone moves up a level in their role?",
     "steps": [
         ("question", "", ""),
         ("reword", "\"What is the typical salary increase associated with a promotion to a "
                    "higher role level?\"", ""),
         ("jev", "High enough, so the rewording is trusted.", "96%"),
         ("both", "Your own words and the rewording are both searched.", ""),
         ("search", "Your own words score -6.14 and the rewording scores 2.97, so the "
                    "rewording wins.", ""),
         ("limit", "Well above the limit of -7.5.", "2.97"),
         ("write", "The 5 pieces contain the answer.", ""),
         ("answer", "About 5% to 10% more cash compensation.", ""),
     ]},
    {"short": "Typo", "question": "What si the probation ?",
     "steps": [
         ("question", "", ""),
         ("reword", "\"What is the probationary period?\"", ""),
         ("jev", "Below 80%, so the rewording isn't trusted.", "49%"),
         ("own", "The search uses your own words, typo included.", ""),
         ("search", "It still finds the probation section.", ""),
         ("limit", "Above the limit of -7.5.", "-5.42"),
         ("write", "The 5 pieces contain the answer.", ""),
         ("answer", "A trial period of 1 to 9 months, depending on the location.", ""),
     ]},
    {"short": "New baby 🎉", "question": "just had a baby 🎉 does the company send anything??",
     "steps": [
         ("question", "", ""),
         ("reword", "\"Does the company provide any benefits or support for new parents after "
                    "having a baby?\"", ""),
         ("jev", "Below 80%. A gift isn't the same as benefits.", "74%"),
         ("own", "The search uses your own words.", ""),
         ("search", "The right page comes first, but it's a weak match.", ""),
         ("limit", "Below the limit of -7.5, so it doesn't answer.", "-9.24"),
         ("retry", "The rewording does find a good match.", ""),
         ("mean", "It asks you before using the rewording.", ""),
     ]},
    {"short": "Dog at work", "question": "Can I bring my dog to the office?",
     "steps": [
         ("question", "", ""),
         ("reword", "\"Is it permissible to bring a pet dog to the workplace?\"", ""),
         ("jev", "High enough, so the rewording is trusted.", "96%"),
         ("both", "Both questions are searched.", ""),
         ("search", "No piece matches well.", ""),
         ("limit", "Below the limit of -7.5.", "-9.14"),
         ("unknown", "It refuses instead of making something up.", ""),
     ]},
]

# This page is wider than the chat, so the map and the story fit side by side
WIDE = ("<style>.stMainBlockContainer {max-width: 1240px; padding: 3.25rem 2.5rem 6rem;}"
        "@media (max-width: 640px) {.stMainBlockContainer {padding: 4rem 1rem 6rem;}}</style>")


# ----- Section 3: The page -----

def how_page():
    st.html(WIDE)
    st.title("How it works", anchor=False)

    # Give the map its look and its behaviour, then send it the examples
    flow = st.components.v2.component(
        "pipeline_flow",
        html='<div class="flow"></div>',
        css=(DASHBOARD_DIR / "flow.css").read_text(encoding="utf-8"),
        js=(DASHBOARD_DIR / "flow.js").read_text(encoding="utf-8"),
    )
    flow(data={"examples": EXAMPLES}, key="pipeline_flow")
