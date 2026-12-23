# clean.py
# Reads the raw handbook Markdown files, cleans them,
# and saves them all to data/processed/pages.jsonl (one page per line).

# ----- Section 1: Imports -----
from pathlib import Path   # for working with file and folder paths
import yaml                # reads the front matter (title, description)
import re                  # regular expressions, for finding patterns in text
import json                # turns Python dictionaries into JSON text

# ----- Section 2: Settings -----
RAW_DIR = Path("data/raw")              # where the original files are
PROCESSED_DIR = Path("data/processed")  # where the cleaned output goes
BASE_URL = "https://handbook.gitlab.com/handbook/people-group/"  # start of each page's web link


# ----- Section 3: Functions -----

def split_front_matter(content):
    """Split a file into its front matter (as a dictionary) and its body (as text)."""
    if content.startswith("---"):
        # Cut at the first two '---' lines -> ['', front matter, body]
        parts = content.split("---", 2)
        # Turn the front matter text into a dictionary; use {} if it's empty
        meta = yaml.safe_load(parts[1]) or {}
        body = parts[2]
    else:
        # No front matter: the whole file is body
        meta = {}
        body = content
    return meta, body


def remove_shortcodes(text):
    """Delete Hugo shortcodes like {{% panel %}} or {{< youtube >}}."""
    return re.sub(r"\{\{[<%].*?[%>]\}\}", "", text, flags=re.DOTALL)


def remove_mermaid(text):                                            # NEW
    """Delete Mermaid diagrams (```mermaid ... ```): flowchart code meant to be
    drawn as a picture on the website, very token-heavy and noise for search."""
    return re.sub(r"```mermaid.*?```", "", text, flags=re.DOTALL)    # NEW


def simplify_links(text):
    """Turn [link text](url) into just: link text."""
    return re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)


def tidy_blank_lines(text):
    """Replace 3+ line breaks with one blank line, and trim the start and end."""
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def clean_page(path):
    """Read one Markdown file, clean it, and return it as a dictionary."""
    content = path.read_text(encoding="utf-8")

    # Run all the cleaning steps in order
    meta, body = split_front_matter(content)
    body = remove_shortcodes(body)
    body = remove_mermaid(body)        # NEW
    body = simplify_links(body)
    body = tidy_blank_lines(body)

    # Package the page with its metadata
    return {
        "file": path.name,                               # e.g. anti-harassment.md
        "title": meta.get("title", path.stem),           # use filename if no title
        "description": meta.get("description", ""),      # empty if no description
        "link": BASE_URL + path.stem + "/",              # the page's web address
        "text": body,                                    # the cleaned page text
    }


# ----- Section 4: Clean all files and save -----

# Create data/processed (no error if it already exists)
PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

# The output file
out_path = PROCESSED_DIR / "pages.jsonl"

# Open the output file for writing ("w"); it closes automatically at the end
with out_path.open("w", encoding="utf-8") as f:

    # Go through every .md file in data/raw, in alphabetical order
    for path in sorted(RAW_DIR.glob("*.md")):

        page = clean_page(path)   # clean this one file

        # Write the page as one line of JSON, then a line break
        f.write(json.dumps(page, ensure_ascii=False) + "\n")

        # Show progress in the terminal
        print(f"cleaned {path.name}: {len(page['text'])} characters")

print(f"Saved to {out_path}")
