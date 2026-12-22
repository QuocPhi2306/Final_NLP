"""Development-only model. NOT a research result or a substitute for PhoBERT."""
from pathlib import Path
import re
import unicodedata
import html
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.multiclass import OneVsRestClassifier
from app.constants import LABELS
from app.prediction import decide

def mock_clean(text):
    text = unicodedata.normalize("NFC", html.unescape(str(text))).casefold()
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"https?://\S+|www\.\S+", " url ", text)
    text = re.sub(r"\b[\w.+-]+@[\w.-]+\.[a-z]{2,}\b", " email ", text)
    text = re.sub(r"(?<!\w)(?:\+84|0)(?:[ .-]?\d){8,10}(?!\w)", " phone ", text)
    text = re.sub(r"(.)\1{2,}", r"\1", text)
    words = {"ko": "không", "k": "không", "dc": "được", "sp": "sản phẩm"}
    text = re.sub(r"\b(?:ko|k|dc|sp)\b", lambda m: words[m.group()], text)
    return " ".join(text.split())

class MockPredictor:
    LABELS = list(LABELS)
    def __init__(self, path: Path):
        if not path.is_file():
            raise FileNotFoundError(f"Không tìm thấy CSV gán nhãn: {path}")
        df = pd.read_csv(path, encoding="utf-8-sig", dtype={"text": str})
        missing = {"text", *LABELS} - set(df.columns)
        if missing:
            raise ValueError(f"Thiếu cột huấn luyện mock: {sorted(missing)}")
        df = df.dropna(subset=["text"]).copy()
        y = df[list(LABELS)].apply(pd.to_numeric, errors="raise")
        if not y.isin([0, 1]).all().all():
            raise ValueError("Các cột nhãn phải là 0 hoặc 1.")
        keep = y.sum(axis=1).gt(0) & df["text"].str.strip().ne("")
        texts = [mock_clean(t) for t in df.loc[keep, "text"]]
        y = y.loc[keep].astype(int)
        if len(y) < 10 or any(y[k].nunique() != 2 for k in LABELS):
            raise ValueError("Dữ liệu mock phải có đủ ví dụ dương và âm cho 5 nhãn.")
        self.vectorizer = TfidfVectorizer(ngram_range=(1, 2), min_df=1, sublinear_tf=True)
        X = self.vectorizer.fit_transform(texts)
        self.model = OneVsRestClassifier(LogisticRegression(
             class_weight="balanced", max_iter=1200, random_state=42))
        self.model.fit(X, y.to_numpy())
        self.training_count = len(y)
        print(f"[MOCK ONLY] TF-IDF + LR fitted on {self.training_count} reviews. Not a benchmark.")

    def available_models(self):
        return ["mock"]

    def default_model(self):
        return "mock"

    def preprocess(self, text):
        return {"clean": mock_clean(text), "seg": None}

    def predict(self, texts, model="auto", threshold=0.5):
        if model not in ("auto", "mock"):
            raise ValueError("Chế độ mock không chứa mô hình thật.")
        clean = [mock_clean(t) for t in texts]
        matrix = self.model.predict_proba(self.vectorizer.transform(clean))
        result = []
        for text, row in zip(clean, matrix):
            probs = dict(zip(LABELS, map(float, row)))
            labels, fallback = decide(probs, threshold)
            result.append({"probs": probs, "labels": labels, "fallback": fallback,
                           "clean": text, "seg": None})
        return result

