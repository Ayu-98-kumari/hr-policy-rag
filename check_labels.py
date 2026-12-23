# check_labels.py
# Checks the answer key (dev.jsonl + test.jsonl) against our chunks:
#   Check 1: does each label (file + section) exist in chunks.jsonl?
#   Check 2: is the quote really inside that section?
# The terminal shows only question ids. Full details go to label_problems.txt.

# ----- Section 1: Imports -----
import json                 # reads the JSON lines files
import re                   # cleans formatting out of the text
from pathlib import Path    # file paths

# ----- Section 2: Settings -----
CHUNKS_PATH = Path("data/processed/chunks.jsonl")
EVAL_DIR = Path("data/eval")
DETAILS_PATH = EVAL_DIR / "label_problems.txt"   # details for you to read


# ----- Section 3: Functions -----

def load_jsonl(path):
    """Read a file with one JSON object per line."""
    with path.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def simplify(text):
    """Remove formatting, so only the words are compared."""
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)   # [text](url) -> text
    text = re.sub(r"[*_`\[\]]", "", text)                  # remove * _ ` [ ]
    text = text.replace("’", "'").replace("“", '"').replace("”", '"')   # curly -> straight quotes
    return re.sub(r"\s+", " ", text).strip().lower()       # single spaces, lowercase


def find_chunks(chunks, file, section):
    """All chunks with this label (or from a smaller section inside it)."""
    return [c for c in chunks
            if c["file"] == file
            and (c["section"] == section or c["section"].startswith(section + " > "))]


# ----- Section 4: Check every question -----
chunks = load_jsonl(CHUNKS_PATH)
details = []        # full explanation of each problem
checked = 0         # questions checked
skipped = 0         # unanswerable questions (no label to check)
problem_ids = []    # questions with at least one problem

for set_name in ["dev", "test"]:
    for q in load_jsonl(EVAL_DIR / f"{set_name}.jsonl"):
        if not q["sources"]:          # unanswerable: nothing to compare
            skipped += 1
            continue
        checked += 1
        problems = []
        labelled_chunks = []          # chunks from all the labels of this question

        # Check 1: does each label exist?
        for source in q["sources"]:
            found = find_chunks(chunks, source["file"], source["section"])
            if found:
                labelled_chunks += found
            else:
                problems.append("label not found")
                details.append(f"{q['id']} ({set_name}): LABEL NOT FOUND\n"
                               f"   {source['file']} | {source['section']}")

        # Check 2: is the quote inside one of the labelled chunks?
        quote = simplify(q["quote"])
        if not any(quote in simplify(c["text"]) for c in labelled_chunks):
            problems.append("quote not found")
            # Help with fixing: which section does contain the quote?
            files = {s["file"] for s in q["sources"]}
            places = sorted({c["section"] for c in chunks
                             if c["file"] in files and quote in simplify(c["text"])})
            details.append(f"{q['id']} ({set_name}): QUOTE NOT FOUND in the labelled section\n"
                           f"   quote: {q['quote']}\n"
                           f"   found in: {places if places else 'nowhere in this file'}")

        if problems:
            problem_ids.append(q["id"])
            print(f"❌ {q['id']} ({set_name}): {', '.join(problems)}")

# ----- Section 5: Summary -----
DETAILS_PATH.write_text("\n\n".join(details), encoding="utf-8")
print(f"\nChecked: {checked}   OK: {checked - len(problem_ids)}   "
      f"with problems: {len(problem_ids)}   skipped (unanswerable): {skipped}")
print(f"Details saved to {DETAILS_PATH}")