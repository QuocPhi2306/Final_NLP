"""Contract and adapter between the UI and the real/mock predictor."""
from dataclasses import dataclass
import math
from collections.abc import Mapping
from pathlib import Path
import unicodedata
from app.constants import LABELS, MODEL_NAMES, THRESHOLD

class PredictionError(RuntimeError):
    pass

def _key(value):
    normalized = unicodedata.normalize("NFD", str(value).casefold())
    normalized = "".join(c for c in normalized if unicodedata.category(c) != "Mn")
    normalized = normalized.replace("đ", "d")
    return " ".join(normalized.replace("_", " ").replace("-", " ").split())

_ALIASES = {_key(k): k for k in LABELS}
_ALIASES.update({_key(v): k for k, v in LABELS.items()})
_ALIASES.update({"cham soc khach hang": "cskh"})

def decide(probs, threshold=THRESHOLD):
    if not 0 <= threshold <= 1:
        raise PredictionError("Ngưỡng phải nằm trong khoảng 0–1.")
    chosen = [k for k in LABELS if probs[k] >= threshold]
    fallback = not chosen
    return (chosen or [max(LABELS, key=lambda k: probs[k])]), fallback

def normalize_result(result, threshold):
    if not isinstance(result, Mapping) or not isinstance(result.get("probs"), Mapping):
        raise PredictionError("Predictor phải trả về dict chứa probs.")
    probs = {}
    for label, score in result["probs"].items():
        k = _ALIASES.get(_key(label))
        if k is None:
            continue
        try:
            v = float(score)
        except (TypeError, ValueError) as exc:
            raise PredictionError(f"Điểm không hợp lệ cho {label}.") from exc
        if not math.isfinite(v) or not 0 <= v <= 1:
            raise PredictionError(f"Điểm {label} phải hữu hạn, trong [0, 1].")
        if k in probs:
            raise PredictionError(f"Trùng tên nhãn {label}.")
        probs[k] = v
    if set(probs) != set(LABELS):
        raise PredictionError("Thiếu một hoặc nhiều trong 5 nhãn chuẩn.")
    labels, fallback = decide(probs, float(threshold))
    # Canonical decision is shared by both tabs; check an explicitly returned
    # decision against the project's rule, rather than silently accepting drift.
    if "labels" in result:
        actual = [_ALIASES.get(_key(v)) for v in result["labels"]]
        if set(actual) != set(labels):
            raise PredictionError("Nhãn từ Predictor không khớp quy tắc quyết định 6.4.")
    if "fallback" in result and bool(result["fallback"]) != fallback:
        raise PredictionError("Cờ fallback từ Predictor không khớp quy tắc 6.4.")
    return {"probs": {k: probs[k] for k in LABELS}, "labels": labels, "fallback": fallback,
            "clean": result.get("clean"), "seg": result.get("seg", result.get("text_seg"))}

@dataclass
class PredictionService:
    predictor: object
    is_mock: bool = False

    def available(self):
        return [str(m) for m in self.predictor.available_models() if str(m) != "auto"]

    def resolve(self, model):
        selected = str(self.predictor.default_model()) if model == "auto" else str(model)
        if selected not in self.available():
            raise PredictionError(f"Mô hình không khả dụng: {selected}")
        return selected

    def display(self, model):
        selected = self.resolve(model)
        return MODEL_NAMES.get(selected, selected)

    def predict(self, texts, model="auto", threshold=THRESHOLD):
        selected = self.resolve(model)
        raw = self.predictor.predict(list(texts), model=selected, threshold=float(threshold))
        if len(raw) != len(texts):
            raise PredictionError("Predictor trả về số kết quả không khớp đầu vào.")
        return [normalize_result(r, float(threshold)) for r in raw]

    def predict_models(self, texts, models, threshold=THRESHOLD):
        """Chạy nhiều mô hình trên cùng các văn bản: {khóa mô hình: danh sách kết quả}.

        Predictor có phương thức predict_models(texts, models=..., threshold=...) thì dùng (để mã hóa văn bản một lần cho
        mọi mô hình); không có thì gọi predict từng mô hình."""
        texts = list(texts)
        keys = [self.resolve(m) for m in models]
        fast = getattr(self.predictor, "predict_models", None)
        raw = fast(texts, models=keys, threshold=float(threshold)) if callable(fast) else \
            {k: self.predictor.predict(texts, model=k, threshold=float(threshold)) for k in keys}
        out = {}
        for k in keys:
            rows = raw.get(k) if isinstance(raw, Mapping) else None
            if rows is None or len(rows) != len(texts):
                raise PredictionError(f"Predictor trả về số kết quả không khớp đầu vào cho mô hình {k}.")
            out[k] = [normalize_result(r, float(threshold)) for r in rows]
        return out

    def seen_texts(self):
        """(tập nội dung đã làm sạch mà mô hình đã học hoặc đã dùng để chọn, hàm làm sạch) hoặc (None, None) nếu không biết."""
        seen, clean = getattr(self.predictor, "seen_clean_texts", None), getattr(self.predictor, "clean_texts", None)
        if callable(seen) and callable(clean):
            texts = seen()
            if texts is not None:
                return texts, clean
        return None, None

def load_service(mock=False, data_path=None):
    if mock:
        if data_path is None:
            raise PredictionError("Chế độ mock cần đường dẫn CSV gán nhãn (--data).")
        from src.predictor_mock import MockPredictor
        service = PredictionService(MockPredictor(Path(data_path)), True)
    else:
        try:
            from app.repo_predictor import RepoPredictor
            predictor = RepoPredictor()
            predictor._predictor_cls(), predictor._cfg()     # báo lỗi ngay khi mở app nếu thiếu src/ hoặc thư viện
            service = PredictionService(predictor, False)
        except PredictionError:
            raise
        except Exception as exc:
            raise PredictionError(
                "Không nạp được mô hình thật. Cần src/predictor.py (lớp TopicPredictor), src/config.py và thư mục "
                "models/ đã huấn luyện trong repo. Chỉ dùng --mock khi phát triển giao diện."
                f" Chi tiết: {type(exc).__name__}: {exc}"
            ) from exc
    service.resolve("auto")
    return service

