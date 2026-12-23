# chunk.py
# Splits each cleaned page into chunks by headings, and saves them
# to data/processed/chunks.jsonl (one chunk per line).

# ----- Section 1: Imports -----
import json                # reads pages.jsonl, writes chunks.jsonl
import re                  # finds heading lines and sentence ends
from pathlib import Path   # file paths

# ----- Section 2: Settings -----
PAGES_PATH = Path("data/processed/pages.jsonl")
CHUNKS_PATH = Path("data/processed/chunks.jsonl")   # where the chunks are saved

# A heading line: 1 to 6 '#' characters, a space, then the heading text
HEADING_RE = re.compile(r"^(#{1,6})\s+(.*)$")

# The end of a sentence (. ! ? then a space) or the end of a line.
# The (?<!...) parts skip dots that don't end a sentence: "e.g.", "i.e.", and list numbers like "1."
SENTENCE_END_RE = re.compile(
    r"(?<!e\.g)(?<!i\.e)(?<!^\d)(?<!\s\d)(?<!\n\d\d)[.!?][\"')\]]*\s|\n"
)

MIN_CHARS = 300       # sections smaller than this get merged
MAX_CHARS = 1500      # sections bigger than this get split
OVERLAP_CHARS = 200   # the most text each split piece repeats from the previous one


# ----- Section 3: Functions -----

def load_pages(path):
    """Read pages.jsonl and return a list of page dictionaries."""
    pages = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            pages.append(json.loads(line))   # one line = one page
    return pages


def clean_heading(heading):
    """Remove formatting from a heading, so labels and citations are plain text."""
    heading = re.sub(r"\{#[^}]*\}", "", heading)   # remove website anchors like {#what-is-growth}
    heading = heading.replace("*", "")             # remove bold/italic stars
    return heading.strip()


def split_into_sections(text):
    """Split page text at headings. Returns a list of {"section": path, "text": body}."""
    sections = []        # finished sections go here
    heading_stack = []   # current headings, e.g. [(2, "Types"), (3, "Sexual Harassment")]
    current_lines = []   # lines of the section we're currently reading
    in_code_block = False

    def save_section():
        """Save the lines collected so far as one section (if not empty)."""
        body = "\n".join(current_lines).strip()
        if body:
            path = " > ".join(heading for _, heading in heading_stack)
            sections.append({"section": path, "text": body})
        current_lines.clear()

    for line in text.split("\n"):
        # A line starting with ``` opens or closes a code block
        if line.strip().startswith("```"):
            in_code_block = not in_code_block

        # Check for a heading, but never inside a code block
        match = None if in_code_block else HEADING_RE.match(line)

        if match:
            save_section()                        # finish the previous section
            level = len(match.group(1))           # '##' -> 2, '###' -> 3
            heading = clean_heading(match.group(2))
            # Remove headings at the same level or deeper
            while heading_stack and heading_stack[-1][0] >= level:
                heading_stack.pop()
            heading_stack.append((level, heading))
        else:
            current_lines.append(line)            # normal text: add to current section

    save_section()   # save the last section of the page
    return sections


def merge_small_sections(sections):
    """Rule A: merge a tiny section with its parent, or a tiny child into its parent.
    Siblings (e.g. two different countries) are never merged."""
    merged = []
    for s in sections:
        if merged:
            last = merged[-1]
            # Is s a child of the last section?
            # e.g. 'Classification > Level 1' starts with 'Classification > '
            is_child = s["section"].startswith(last["section"] + " > ")
            last_is_tiny = len(last["text"]) < MIN_CHARS
            new_is_tiny = len(s["text"]) < MIN_CHARS
            fits = len(last["text"]) + len(s["text"]) <= MAX_CHARS

            if is_child and (last_is_tiny or (new_is_tiny and fits)):
                # Keep the sub-heading as a line so the meaning isn't lost
                sub_heading = s["section"].split(" > ")[-1]
                last["text"] += "\n\n" + sub_heading + "\n" + s["text"]
                continue   # merged, so don't add s as its own section

        merged.append(dict(s))   # dict(s) makes a copy, so we don't change the original
    return merged


def cut_long_paragraph(para):
    """Cut one paragraph longer than MAX_CHARS into parts, without breaking words."""
    parts = []
    while len(para) > MAX_CHARS:
        # 1. Best place: the last sentence end or line end that fits
        ends = [m.end() for m in SENTENCE_END_RE.finditer(para[:MAX_CHARS])]
        cut = ends[-1] if ends else 0

        # 2. None far enough in the text: use the last space, so words stay whole
        if cut < MIN_CHARS:
            cut = para.rfind(" ", 0, MAX_CHARS) + 1

        # 3. Not even a space: cut at exactly MAX_CHARS
        if cut < MIN_CHARS:
            cut = MAX_CHARS

        parts.append(para[:cut].rstrip())   # save this part
        para = para[cut:].lstrip()          # continue with the rest

    if para:
        parts.append(para)                  # the last part (or the whole paragraph, if short)
    return parts


def make_overlap(piece):                                     # NEW (whole function)
    """The end of a piece, repeated at the start of the next one.
    Starts at the beginning of a sentence if there is one in the last OVERLAP_CHARS."""
    tail = piece[-OVERLAP_CHARS:]                # the last 200 characters
    match = SENTENCE_END_RE.search(tail)         # the first sentence end in them
    if match:
        return tail[match.end():].lstrip()       # start at the next full sentence
    return tail[tail.find(" ") + 1:]             # no sentence end: start at a whole word


def split_big_text(text):
    """Rule B: split text longer than MAX_CHARS into pieces, with overlap."""
    if len(text) <= MAX_CHARS:
        return [text]   # small enough: one piece

    # Break into paragraphs; cut any single huge paragraph at sentence ends
    paragraphs = []
    for para in text.split("\n\n"):
        paragraphs += cut_long_paragraph(para)

    pieces = []
    current = ""
    for para in paragraphs:
        # Save the piece only if it's full AND not tiny (tiny pieces keep growing)
        if len(current) >= MIN_CHARS and len(current) + len(para) + 2 > MAX_CHARS:
            pieces.append(current)                           # current piece is full: save it
            current = make_overlap(current) + "\n\n" + para  # CHANGED: clean overlap + new text
        else:
            # Still room: add the paragraph
            current = current + "\n\n" + para if current else para

    if current:
        pieces.append(current)   # save the last piece
    return pieces


def build_chunks(page):
    """Turn one page into a list of final chunks, each with a header and metadata."""
    chunks = []
    page_name = page["file"].removesuffix(".md")   # e.g. "anti-harassment"

    sections = split_into_sections(page["text"])
    sections = merge_small_sections(sections)

    for s in sections:
        # Header: title + heading path, e.g. "Anti-Harassment Policy > Scope"
        header = page["title"]
        if s["section"]:
            header += " > " + s["section"]

        for piece in split_big_text(s["text"]):
            # The page description goes into the first chunk only
            if not chunks and page["description"]:
                text = header + "\n\n" + page["description"] + "\n\n" + piece
            else:
                text = header + "\n\n" + piece

            chunks.append({
                "chunk_id": f"{page_name}#{len(chunks)}",   # e.g. anti-harassment#0
                "file": page["file"],
                "title": page["title"],
                "section": s["section"] or "Top of page",    # label for sections with no heading
                "link": page["link"],
                "text": text,
            })
    return chunks


# ----- Section 4: Chunk all pages and save -----
pages = load_pages(PAGES_PATH)
all_chunks = []

for page in pages:
    chunks = build_chunks(page)
    all_chunks.extend(chunks)   # add this page's chunks to the full list
    print(f"{page['file']}: {len(chunks)} chunks")

# Save every chunk as one line of JSON
with CHUNKS_PATH.open("w", encoding="utf-8") as f:
    for chunk in all_chunks:
        f.write(json.dumps(chunk, ensure_ascii=False) + "\n")

# Short summary of chunk sizes
sizes = [len(c["text"]) for c in all_chunks]
print(f"\nTotal chunks: {len(all_chunks)}")
print(f"Smallest: {min(sizes)}, biggest: {max(sizes)}, average: {sum(sizes) // len(sizes)} characters")
print(f"Saved to {CHUNKS_PATH}")