"""Nối giao diện với `TopicPredictor` trong src/predictor.py của repo nghiên cứu.

Repo nghiên cứu gọi mô hình như trong main.py:
    TopicPredictor(Config(), "svm").predict(["review 1", "review 2"])   # trả về bảng (DataFrame)
Bảng gồm: text, chu_de_du_doan, 5 cột 0/1 (giao_hang…) và 5 cột xác suất p_giao_hang… Lớp này:
- đọc models/model_card.json để biết mô hình tốt nhất (ô "Tự động"), nhãn và ngưỡng;
- chỉ nạp PhoBERT MỘT lần: TopicPredictor đầu tiên được tạo, các mô hình còn lại dùng chung bộ mã hóa và
  tokenizer đó, chỉ nạp thêm file .joblib của mô hình học máy (tránh giữ 4 bản PhoBERT ~540 MB trong RAM);
- lấy các cột xác suất p_<nhãn> (không lấy cột 0/1) rồi đưa cho PredictionService. Quy tắc 6.4 do giao diện áp dụng
  lại từ điểm từng chủ đề; kết quả trùng với src.evaluate.decide.
"""
from __future__ import annotations

import copy
import importlib
import json
import logging
import threading
from collections.abc import Mapping
from pathlib import Path

from app.constants import LABELS, MODEL_NAMES, THRESHOLD
from app.prediction import PredictionError, _key

log = logging.getLogger("lk.repo_predictor")

MODEL_ORDER = ("lr", "svm", "lgbm", "phobert")          # thứ tự trong README và trong ô chọn mô hình
DEFAULT_MODELS_DIR = Path(__file__).resolve().parents[1] / "models"

# Mẫu tên cột chứa điểm của một nhãn, theo thứ tự ưu tiên; {k} là khóa nhãn (giao_hang…), {v} là tên tiếng Việt
# trong model_card.json. TopicPredictor của repo trả về p_{k} (xác suất) và {k} (cờ 0/1), nên các mẫu xác suất phải
# đứng trước mẫu trần "{k}": cột 0/1 chỉ được dùng khi bảng không có cột xác suất nào.
COLUMN_PATTERNS = ("p_{k}", "prob_{k}", "proba_{k}", "score_{k}", "{k}_prob", "{k}_proba", "{k}_score",
                   "p_{v}", "prob_{v}", "{v}_prob", "{k}", "{v}")
CLEAN_COLUMNS = ("text_clean", "clean", "cleaned", "text_cleaned")
SEG_COLUMNS = ("text_seg", "seg", "segmented", "text_segmented")


def load_model_card(models_dir=None) -> dict:
    path = Path(models_dir or DEFAULT_MODELS_DIR) / "model_card.json"
    try:
        card = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise PredictionError(f"Không thấy {path}. Hãy giải nén thư mục models/ đã huấn luyện vào repo.") from exc
    except ValueError as exc:
        raise PredictionError(f"{path} không phải JSON hợp lệ: {exc}") from exc
    scores = card.get("val_macro_f1")
    if not isinstance(scores, Mapping) or not scores:
        raise PredictionError("model_card.json thiếu mục val_macro_f1 (điểm từng mô hình trên tập val).")
    unknown = [m for m in scores if m not in MODEL_ORDER]
    if unknown:
        raise PredictionError(f"model_card.json có mô hình lạ: {', '.join(unknown)}.")
    best = card.get("best_model")
    if best not in scores:
        raise PredictionError(f"best_model '{best}' trong model_card.json không nằm trong các mô hình đã huấn luyện.")
    labels = card.get("labels")
    if labels is not None and list(labels) != list(LABELS):
        raise PredictionError("Danh sách nhãn trong model_card.json khác với 5 nhãn của giao diện "
                              f"({', '.join(LABELS)}).")
    thr = card.get("threshold")
    if thr is not None and abs(float(thr) - THRESHOLD) > 1e-9:
        log.warning("Ngưỡng trong model_card.json (%s) khác ngưỡng mặc định của giao diện (%s).", thr, THRESHOLD)
    return card


def _column_for(label, display, columns):
    """Tìm cột chứa điểm của một nhãn; so khớp không phân biệt hoa thường và dấu.

    Mẫu đứng trước trong COLUMN_PATTERNS thắng. Chỉ báo lỗi khi cùng một mẫu khớp nhiều cột."""
    keyed = [(c, _key(c)) for c in columns]
    for pattern in COLUMN_PATTERNS:
        want = _key(pattern.format(k=label, v=display))
        found = [c for c, k in keyed if k == want]
        if len(found) > 1:
            raise PredictionError(f"Có nhiều cột cùng chứa điểm của nhãn {label}: {', '.join(map(str, found))}.")
        if found:
            return found[0]
    return None


def _first_column(columns, names):
    lowered = {_key(c): c for c in columns}
    for n in names:
        if _key(n) in lowered:
            return lowered[_key(n)]
    return None


def rows_from_table(table, label_names=None):
    """Bảng kết quả của TopicPredictor (DataFrame hoặc danh sách dict) → danh sách dict {probs, clean, seg}."""
    if hasattr(table, "to_dict") and hasattr(table, "columns"):
        columns = list(table.columns)
        records = table.to_dict("records")
    else:
        records = [dict(r) for r in table]
        columns = list(records[0]) if records else []
    label_names = label_names or LABELS
    cols = {k: _column_for(k, label_names.get(k, LABELS[k]), columns) for k in LABELS}
    missing = [k for k, c in cols.items() if c is None]
    if records and missing:
        raise PredictionError(
            "Không nhận ra cột điểm của nhãn: " + ", ".join(missing) +
            ". Các cột TopicPredictor trả về: " + ", ".join(map(str, columns)) +
            ". Sửa COLUMN_PATTERNS trong app/repo_predictor.py cho khớp.")
    clean_col, seg_col = _first_column(columns, CLEAN_COLUMNS), _first_column(columns, SEG_COLUMNS)
    out = []
    for r in records:
        item = {"probs": {k: r[c] for k, c in cols.items()}}
        if clean_col is not None:
            item["clean"] = r[clean_col]
        if seg_col is not None:
            item["seg"] = r[seg_col]
        out.append(item)
    return out


class RepoPredictor:
    """Bộ dự đoán theo giao diện mà PredictionService cần (available_models, default_model, predict)."""

    def __init__(self, models_dir=None, predictor_cls=None, config=None):
        self._cls = predictor_cls
        self._config = config
        self._cache = {}
        self._base = None                      # TopicPredictor đầu tiên: giữ PhoBERT dùng chung cho mọi mô hình
        self._seen = None                      # tập review đã học/đã dùng để chọn mô hình (đọc một lần khi cần)
        self._lock = threading.Lock()
        self.models_dir = Path(models_dir) if models_dir else self._default_models_dir()
        self.card = load_model_card(self.models_dir)
        self.label_names = dict(self.card.get("label_names") or LABELS)

    # --- nạp từ src của repo, chỉ khi thật sự cần
    def _predictor_cls(self):
        if self._cls is None:
            self._cls = importlib.import_module("src.predictor").TopicPredictor
        return self._cls

    def _cfg(self):
        if self._config is None:
            self._config = importlib.import_module("src.config").Config()
        return self._config

    def _default_models_dir(self):
        """Thư mục models/ theo Config của repo (cfg.model_dir); không có thì lấy models/ cạnh thư mục app/."""
        try:
            return Path(getattr(self._cfg(), "model_dir", None) or DEFAULT_MODELS_DIR)
        except Exception:                      # lỗi nạp src sẽ được báo rõ hơn ở load_service
            return DEFAULT_MODELS_DIR

    def available_models(self):
        return [m for m in MODEL_ORDER if m in self.card["val_macro_f1"]]

    def default_model(self):
        return self.card["best_model"]

    def val_macro_f1(self, model):
        return float(self.card["val_macro_f1"][model])

    def _derive(self, model):
        """Mô hình mới dùng chung PhoBERT (bộ mã hóa + tokenizer) với TopicPredictor đã nạp.

        Chỉ thay mô hình học máy phía sau, đúng như TopicPredictor.__init__ làm: PhoBERT không có .joblib,
        còn lr/svm/lgbm đọc models/ml/<khóa>.joblib và lấy kiểu điểm (proba/decision) từ ML_SPECS."""
        base = self._base
        if not all(hasattr(base, a) for a in ("ml", "kind", "key", "model", "tokenizer")):
            return None                         # không phải TopicPredictor của repo: tạo riêng cho an toàn
        clone = copy.copy(base)                 # nông: dùng chung self.model, self.tokenizer
        clone.key = model
        if model == "phobert":
            clone.ml, clone.kind = None, None
        else:
            import joblib
            cfg = self._cfg()
            specs = importlib.import_module("src.ml_models").ML_SPECS
            clone.ml = joblib.load(Path(cfg.ml_dir) / f"{model}.joblib")
            clone.kind = specs[model][2]
        return clone

    def _get(self, model):
        if model not in self.available_models():
            raise PredictionError(f"Mô hình không khả dụng: {model}")
        with self._lock:                        # Gradio chạy các lượt gọi ở nhiều luồng
            if model not in self._cache:
                log.info("Nạp mô hình %s", model)
                try:
                    obj = self._derive(model) if self._base is not None else None
                    if obj is None:
                        obj = self._predictor_cls()(self._cfg(), model)
                        if self._base is None:
                            self._base = obj
                except (ImportError, OSError) as exc:     # thiếu thư viện (torch…) hoặc thiếu file trong models/
                    raise PredictionError(
                        f"Không nạp được mô hình {MODEL_NAMES.get(model, model)}: {type(exc).__name__}: {exc}. "
                        "Kiểm tra đã cài đủ thư viện (pip install -r requirements.txt: torch, transformers, "
                        f"underthesea, lightgbm…) và thư mục models/ có phobert_finetuned/ và ml/{model}.joblib."
                    ) from exc
                self._cache[model] = obj
            return self._cache[model]

    def _text_views(self, texts):
        """(văn bản làm sạch, văn bản tách từ) bằng đúng hàm tiền xử lý của repo.

        predict() của repo không trả về hai cột này nên không có thì giao diện chỉ hiện "(Predictor không trả về)"
        trong mục "Văn bản sau tiền xử lý"; clean_text và segment là các hàm TopicPredictor đã gọi cho cùng văn bản."""
        try:
            pre = importlib.import_module("src.preprocess")
            lower = bool(self.card.get("lowercase", True))
            clean = [pre.clean_text(str(t), lowercase=lower) for t in texts]
            return clean, [pre.segment(c) for c in clean]
        except Exception as exc:                # chỉ để hiển thị, không làm hỏng dự đoán
            log.warning("Không dựng được văn bản tiền xử lý để hiển thị: %s", exc)
            return None

    def clean_texts(self, texts):
        """Văn bản đã làm sạch bằng đúng clean_text của repo (để đối chiếu với cột text_clean của dữ liệu đã xử lý)."""
        pre = importlib.import_module("src.preprocess")
        lower = bool(self.card.get("lowercase", True))
        return [pre.clean_text(str(t), lowercase=lower) for t in texts]

    def seen_clean_texts(self):
        """Tập text_clean của review thuộc train hoặc val trong dữ liệu đã xử lý của nhóm (mô hình đã học hoặc đã dùng để
        chọn tham số). None nếu không đọc được file đó; khi đó giao diện cảnh báo thay vì giả định không có trùng."""
        if self._seen is None:
            try:
                import pandas as pd
                path = Path(self._cfg().processed_data)
                if not path.is_file():
                    raise FileNotFoundError(path)
                df = pd.read_csv(path, usecols=["text_clean", "split"])
                part = df[df["split"].isin(["train", "val"])]
                self._seen = frozenset(part["text_clean"].dropna().astype(str))
            except Exception as exc:            # thiếu file hoặc thiếu cột: không đoán
                log.warning("Không đọc được dữ liệu đã xử lý để loại review trùng khi so sánh: %s", exc)
                self._seen = False
        return None if self._seen is False else self._seen

    def _encode_once(self, texts):
        """Một lượt PhoBERT cho mọi mô hình: (xác suất của PhoBERT, embedding 768 chiều), đúng các bước của
        TopicPredictor.predict_proba. None nếu TopicPredictor không có các thuộc tính cần dùng."""
        base = self._base
        if base is None or not all(hasattr(base, a) for a in ("model", "tokenizer", "max_len", "device", "lowercase")):
            return None
        pre = importlib.import_module("src.preprocess")
        pm = importlib.import_module("src.phobert_model")
        seg = pre.preprocess_many(texts, lowercase=base.lowercase)
        loader = pm.make_loader(seg, None, base.tokenizer, base.max_len, 32, shuffle=False)
        return pm.run_inference(base.model, loader, base.device)

    def predict_models(self, texts, models=None, threshold=THRESHOLD):
        """Chạy nhiều mô hình trên cùng các văn bản và chỉ mã hóa bằng PhoBERT MỘT lần (lr, svm, lgbm đều dùng embedding
        của PhoBERT đã fine-tune). Kết quả trùng predict() từng mô hình: xác suất cũng làm tròn 4 chữ số như
        TopicPredictor.predict. Lỗi ở đường nhanh thì quay về gọi từng mô hình."""
        texts = list(texts)
        keys = list(models or self.available_models())
        if not texts:
            return {k: [] for k in keys}
        try:
            for k in keys:
                self._get(k)                    # nạp mọi mô hình trước; mô hình đầu tiên tạo bộ PhoBERT dùng chung
            encoded = self._encode_once(texts)
            if encoded is not None:
                import numpy as np
                phobert_probs, emb = encoded
                get_probs = importlib.import_module("src.ml_models").get_probs
                out = {}
                for k in keys:
                    obj = self._get(k)
                    probs = phobert_probs if k == "phobert" else get_probs(obj.ml, emb, obj.kind)
                    probs = np.round(np.asarray(probs), 4)      # giữ nguyên kiểu số (float32) như TopicPredictor.predict
                    out[k] = [{"probs": {lab: float(p[j]) for j, lab in enumerate(LABELS)}} for p in probs]
                return out
        except PredictionError:
            raise
        except Exception as exc:
            log.warning("Đường chạy chung một lượt PhoBERT lỗi (%s: %s); chạy từng mô hình.", type(exc).__name__, exc)
        return {k: self.predict(texts, k, threshold) for k in keys}

    def predict(self, texts, model=None, threshold=THRESHOLD):
        # threshold do giao diện áp dụng (quy tắc 6.4 trong PredictionService), không đưa vào TopicPredictor
        texts = list(texts)
        if not texts:                           # TopicPredictor gọi np.vstack trên danh sách rỗng và sẽ lỗi
            return []
        selected = model or self.default_model()
        table = self._get(selected).predict(texts)
        rows = rows_from_table(table, self.label_names)
        if rows and "clean" not in rows[0] and "seg" not in rows[0]:
            views = self._text_views(texts)
            if views is not None:
                for row, clean, seg in zip(rows, *views):
                    row["clean"], row["seg"] = clean, seg
        return rows
