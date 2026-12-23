# split_eval.py
# Randomly splits data/eval/eval_questions.jsonl into dev.jsonl (40%) and test.jsonl (60%),
# keeping the same mix of question types in both. Prints only counts, never the questions.

import json                          # reads and writes JSON lines
import random                        # for the random shuffle
from collections import defaultdict  # a dictionary that creates empty lists automatically
from pathlib import Path             # file paths

EVAL_DIR = Path("data/eval")
SEED = 42          # fixed seed: the same split every time the script runs
DEV_SHARE = 0.4    # 40% of each type goes to dev, the rest to test

# 1. Read all the questions (skip any empty lines)
with (EVAL_DIR / "eval_questions.jsonl").open(encoding="utf-8") as f:
    questions = [json.loads(line) for line in f if line.strip()]

# 2. Group the questions by type
by_type = defaultdict(list)          # e.g. {"direct": [...], "informal": [...], ...}
for q in questions:
    by_type[q["type"]].append(q)

# 3. Shuffle each group and split it
rng = random.Random(SEED)            # a random generator with our fixed seed
dev, test = [], []
for qtype in sorted(by_type):        # sorted, so the order is always the same
    group = by_type[qtype]
    rng.shuffle(group)               # random order (the same every run, thanks to the seed)
    n_dev = round(len(group) * DEV_SHARE)
    dev += group[:n_dev]             # first 40% -> dev
    test += group[n_dev:]            # the rest  -> test


# 4. Save both files
def save(path, items):
    with path.open("w", encoding="utf-8") as f:
        for item in items:
            f.write(json.dumps(item, ensure_ascii=False) + "\n")


save(EVAL_DIR / "dev.jsonl", dev)
save(EVAL_DIR / "test.jsonl", test)

# 5. Print only the counts (so the test questions stay unseen here)
print(f"Total: {len(questions)}   dev: {len(dev)}   test: {len(test)}\n")
print(f"{'type':14} {'dev':>4} {'test':>5}")
for qtype in sorted(by_type):
    n_dev = sum(1 for q in dev if q["type"] == qtype)
    n_test = sum(1 for q in test if q["type"] == qtype)
    print(f"{qtype:14} {n_dev:>4} {n_test:>5}")