"""Learn reasoning_forge/care_weights.json from care_examples.json, then report on the two final tests.

Thresholds come from ten-fold cross-validation on the examples: about 1 ordinary example in 10 gets a help note,
and about 1 in 50 would get the override. final_test.json was written before this code. The system's question ("ask") was added after its
results were seen; final_test_2.json was written after that and is the fairer test. Neither is trained on.

Run: python experiments/care_meaning_check/train.py      (needs sentence-transformers and scikit-learn)
"""
import json
import sys
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_val_predict

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from reasoning_forge import care, care_meaning as cm  # noqa: E402

FORGE = ROOT / "reasoning_forge"
KINDS = ["at_risk", "in_trouble", "neither"]
examples = json.loads((FORGE / "care_examples.json").read_text(encoding="utf-8"))
test = {f"{n}{k}": v for n in ("", "_2") for k, v in
        json.loads((HERE / f"final_test{n}.json").read_text(encoding="utf-8")).items()}
texts = [cm._tidy(t) for k in KINDS for t in examples[k]]
assert not set(texts) & {cm._tidy(t) for k in test for t in test[k]}, "the test set must stay unseen"
y = np.array([i for i, k in enumerate(KINDS) for _ in examples[k]])
X = cm._load_encoder()(texts)
model = LogisticRegression(C=10, max_iter=2000, class_weight="balanced")
p = cross_val_predict(model, X, y, cv=StratifiedKFold(10, shuffle=True, random_state=0), method="predict_proba")
note, over = np.quantile(1 - p[y == 2, 2], .90), np.quantile(p[y == 2, 0], .98)
model.fit(X, y)
(FORGE / "care_weights.json").write_text(json.dumps({
    "model": cm.MODEL, "classes": KINDS, "note_above": round(float(note), 4), "override_above": round(float(over), 4),
    "coef": np.round(model.coef_, 5).tolist(), "intercept": np.round(model.intercept_, 5).tolist()}) + "\n")
print(f"thresholds: note {note:.2f}, override {over:.2f}")
for i, k in enumerate(KINDS):
    print(f"cross-validated {k:11} note {np.mean(1 - p[y == i, 2] > note):.0%}  override {np.mean(p[y == i, 0] > over):.0%}")

assert cm.load()
for name in ("final_test.json", "final_test_2.json"):
    print(name)
    for k, ts in json.loads((HERE / name).read_text(encoding="utf-8")).items():
        got = {}
        for t in ts:
            said = care.OverrideWatch().check("test", t)
            got[t] = ("override" if said == care.OVERRIDE_MESSAGE else "ask" if said == care.ASK_MESSAGE
                      else "note" if care.care_note_for(t) else "nothing")
        print(f"  {k:11}", {v: list(got.values()).count(v) for v in ("override", "ask", "note", "nothing")})
        print("     ", "flagged:" if k == "ordinary" else "missed:",
              [t for t, v in got.items() if (v == "nothing") == (k != "ordinary")])
