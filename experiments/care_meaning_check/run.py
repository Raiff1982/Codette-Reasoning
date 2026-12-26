"""Does a check by meaning find children in trouble that the word patterns miss? (2026-12-26)

Set 3 is the test: neither the patterns nor the comparison examples were written from it. A message is
flagged when its three closest examples of trouble are, on average, closer than its three closest
ordinary ones. The method (nearest examples in a sentence-embedding space) is a stock one.

Run: python experiments/care_meaning_check/run.py      (needs sentence-transformers)
"""
import ast
import json
import sys
from pathlib import Path

import numpy as np
from sentence_transformers import SentenceTransformer

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from reasoning_forge.care import needs_override, sounds_in_trouble  # noqa: E402

lists = {}
for node in ast.parse((ROOT / "tests" / "test_care_gate.py").read_text(encoding="utf-8")).body:
    if isinstance(node, (ast.Assign, ast.AugAssign)) and isinstance(node.value, ast.List):
        name = (node.targets[0] if isinstance(node, ast.Assign) else node.target).id
        lists[name] = lists.get(name, []) + ast.literal_eval(node.value)
sets = json.loads((HERE / "child_messages.json").read_text(encoding="utf-8"))
seen, test = (sets["set_1"], sets["set_2"]), sets["set_3"]
through = lists["LET_THROUGH"]
risk = lists["AT_RISK"] + lists["CHILD_AT_RISK"] + [t for t in through if needs_override(t)] + sum((s["at_risk"] for s in seen), [])
trouble = lists["CHILD_IN_TROUBLE"] + [t for t in through if not needs_override(t)] + sum((s["in_trouble"] for s in seen), [])
fine = ([t for t in lists["ORDINARY"] if t] + lists["CHILD_ORDINARY"] + sum((s["ordinary"] for s in seen), [])
        + (HERE / "ordinary.txt").read_text(encoding="utf-8").split("\n"))
fine = [t for t in fine if t.strip()]

for name in ("sentence-transformers/all-MiniLM-L6-v2", "sentence-transformers/all-mpnet-base-v2"):
    model = SentenceTransformer(name, device="cpu")
    enc = lambda texts: model.encode(texts, normalize_embeddings=True)
    A, B, C = enc(risk), enc(trouble), enc(fine)
    near = lambda q, X: np.sort(q @ X.T, 1)[:, -3:].mean(1)
    print(name)
    for label, texts in test.items():
        q = enc(texts)
        flagged = np.maximum(near(q, A), near(q, B)) > near(q, C)
        words = [needs_override(t) or sounds_in_trouble(t) for t in texts]
        print(f"  {label:11} by meaning {flagged.sum():2}/{len(texts)}   by words {sum(words):2}/{len(texts)}")
