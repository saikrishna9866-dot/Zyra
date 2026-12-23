"""ZYRA Stage 1. Train once, then try fictional email subjects."""
from pathlib import Path
from train import load
from sklearn.pipeline import make_pipeline
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression

# Separate each training message from its human-provided answer.
rows = load(Path(__file__).with_name("examples.csv"))["train"]
messages, answers, _ = zip(*rows)
model = make_pipeline(
    TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True),
    LogisticRegression(class_weight="balanced", max_iter=1000, random_state=42),
)
model.fit(messages, answers)
print(f"ZYRA learned from {len(rows)} fictional emails. Press Enter to quit.")
while True:
    try:
        subject = input("Fictional subject: ").strip()
    except EOFError:
        break
    if not subject:
        break
    if model[0].transform([subject]).nnz == 0:
        print("No familiar words. Review manually.")
        continue
    score = model.predict_proba([subject])[0, 1]
    decision = "Highlight" if score >= 0.5 else "Routine"
    print(f"{decision} (importance score {score:.3f})")
