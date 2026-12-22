"""Kiểm thử lớp nối với TopicPredictor của repo nghiên cứu (dùng bộ dự đoán giả, KHÔNG chạy mô hình thật)."""
import json
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
import pandas as pd

from app import repo_predictor as rp
from app.constants import LABELS, MODEL_NAMES
from app.prediction import PredictionError, PredictionService, load_service

CARD = {  # đúng cấu trúc và giá trị của models/model_card.json do nhóm gửi (seed 42)
    "best_model": "svm", "best_model_display": "SVM (LinearSVC)",
    "val_macro_f1": {"lr": 0.8176707939705186, "svm": 0.8195294378344873,
                     "lgbm": 0.812786498292686, "phobert": 0.8188741005033796},
    "test_macro_f1": {"lr": 0.8120397765015941, "svm": 0.8114438335573,
                      "lgbm": 0.8036893017819746, "phobert": 0.8020852470614923},
    "threshold": 0.5, "max_len": 128, "lowercase": True, "labels": list(LABELS),
    "label_names": {"giao_hang": "Giao hàng", "chat_luong": "Chất lượng sản phẩm", "gia_ca": "Giá cả",
                    "dong_goi": "Đóng gói", "cskh": "Chăm sóc khách hàng"},
    "base_model": "vinai/phobert-base-v2",
}


def write_card(folder, **changes):
    card = json.loads(json.dumps(CARD))
    card.update(changes)
    Path(folder, "model_card.json").write_text(json.dumps(card, ensure_ascii=False), encoding="utf-8")


class FakeTopicPredictor:
    """Giả lập TopicPredictor(cfg, model).predict(texts) -> DataFrame; ghi lại số lần được tạo."""
    created = []
    layout = "keys"

    def __init__(self, cfg, model):
        type(self).created.append(model)
        self.model = model

    def predict(self, texts):
        rows = []
        for t in texts:
            hi = 0.9 if "nhanh" in t else 0.2
            rows.append({"giao_hang": hi, "chat_luong": 0.1, "gia_ca": 0.2, "dong_goi": 0.3, "cskh": 0.4})
        df = pd.DataFrame(rows)
        if self.layout == "prefix":
            df = df.add_prefix("prob_")
        elif self.layout == "vi":
            df = df.rename(columns=CARD["label_names"])
        elif self.layout == "wrong":
            df = df.rename(columns={"cskh": "khong_ro"})
        elif self.layout == "real":                 # đúng bố cục src/predictor.py: cờ 0/1 rồi p_<nhãn>
            flags = (df >= 0.5).astype(int)
            flags.loc[flags.sum(axis=1) == 0, "cskh"] = 1
            df = pd.concat([flags, df.add_prefix("p_")], axis=1)
            df.insert(0, "chu_de_du_doan", ["x"] * len(df))
        df.insert(0, "text", texts)
        if self.layout == "real":                   # src/predictor.py không trả về text_clean, text_seg
            return df
        df["text_clean"] = [t.lower() for t in texts]
        df["text_seg"] = [t.lower().replace(" ", "_") for t in texts]
        return df


class RepoPredictorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        write_card(self.tmp.name)
        FakeTopicPredictor.created = []
        FakeTopicPredictor.layout = "keys"

    def make(self):
        return rp.RepoPredictor(self.tmp.name, predictor_cls=FakeTopicPredictor, config=object())

    def test_four_models_in_report_order_and_auto_is_best_on_val(self):
        p = self.make()
        self.assertEqual(p.available_models(), ["lr", "svm", "lgbm", "phobert"])
        self.assertEqual(p.default_model(), "svm")
        service = PredictionService(p)
        self.assertEqual(service.available(), ["lr", "svm", "lgbm", "phobert"])
        self.assertEqual(service.display("auto"), "SVM (LinearSVC)")
        self.assertEqual([MODEL_NAMES[m] for m in service.available()],
                         ["Logistic Regression", "SVM (LinearSVC)", "LightGBM", "PhoBERT (học sâu)"])

    def test_predict_goes_through_decision_rule_and_keeps_text_columns(self):
        service = PredictionService(self.make())
        hit, miss = service.predict(["Giao hàng nhanh", "bình thường"], "auto", 0.5)
        self.assertEqual(hit["labels"], ["giao_hang"])
        self.assertFalse(hit["fallback"])
        self.assertEqual(miss["labels"], ["cskh"])          # không nhãn nào ≥ 0,5 → lấy nhãn cao nhất (quy tắc 6.4)
        self.assertTrue(miss["fallback"])
        self.assertEqual(hit["clean"], "giao hàng nhanh")
        self.assertEqual(hit["seg"], "giao_hàng_nhanh")

    def test_predictor_is_created_per_model_once_and_lazily(self):
        p = self.make()
        self.assertEqual(FakeTopicPredictor.created, [])     # chưa nạp gì khi mới mở app
        service = PredictionService(p)
        service.predict(["a"], "auto", 0.5)
        service.predict(["b"], "svm", 0.5)
        service.predict(["c"], "phobert", 0.5)
        self.assertEqual(FakeTopicPredictor.created, ["svm", "phobert"])

    def test_unknown_model_is_rejected(self):
        with self.assertRaises(PredictionError):
            PredictionService(self.make()).predict(["a"], "bert", 0.5)

    def test_column_naming_styles(self):
        for layout in ("keys", "prefix", "vi"):
            FakeTopicPredictor.layout = layout
            r = PredictionService(self.make()).predict(["Giao hàng nhanh"], "svm", 0.5)[0]
            self.assertEqual(r["labels"], ["giao_hang"], layout)

    def test_unrecognised_columns_give_actionable_error(self):
        FakeTopicPredictor.layout = "wrong"
        with self.assertRaises(PredictionError) as ctx:
            PredictionService(self.make()).predict(["a"], "svm", 0.5)
        msg = str(ctx.exception)
        self.assertIn("cskh", msg)
        self.assertIn("khong_ro", msg)                      # liệt kê cột thật
        self.assertIn("COLUMN_PATTERNS", msg)

    def test_list_of_dicts_is_accepted(self):
        rows = rp.rows_from_table([{"giao_hang": .6, "chat_luong": .1, "gia_ca": .1, "dong_goi": .1, "cskh": .1}])
        self.assertEqual(rows[0]["probs"]["giao_hang"], .6)
        self.assertNotIn("clean", rows[0])

    def test_scores_outside_unit_interval_are_rejected_by_the_service(self):
        class Bad(FakeTopicPredictor):
            def predict(self, texts):
                df = super().predict(texts)
                df["giao_hang"] = 1.7
                return df
        p = rp.RepoPredictor(self.tmp.name, predictor_cls=Bad, config=object())
        with self.assertRaises(PredictionError):
            PredictionService(p).predict(["a"], "svm", 0.5)

    def test_model_card_validation(self):
        for changes, word in [({"best_model": "bert"}, "best_model"), ({"val_macro_f1": {}}, "val_macro_f1"),
                              ({"val_macro_f1": {"xgb": 0.8}, "best_model": "xgb"}, "lạ"),
                              ({"labels": ["a", "b"]}, "nhãn")]:
            with self.subTest(changes=changes):
                write_card(self.tmp.name, **changes)
                with self.assertRaises(PredictionError) as ctx:
                    rp.load_model_card(self.tmp.name)
                self.assertIn(word, str(ctx.exception))

    def test_missing_or_broken_model_card(self):
        with tempfile.TemporaryDirectory() as empty:
            with self.assertRaises(PredictionError) as ctx:
                rp.load_model_card(empty)
            self.assertIn("models/", str(ctx.exception))
            Path(empty, "model_card.json").write_text("{khong phai json", encoding="utf-8")
            with self.assertRaises(PredictionError):
                rp.load_model_card(empty)

    def test_only_trained_models_are_offered(self):
        write_card(self.tmp.name, val_macro_f1={"lr": .8, "svm": .81}, best_model="svm")
        self.assertEqual(self.make().available_models(), ["lr", "svm"])

    def test_real_layout_uses_probability_columns_not_the_0_1_flags(self):
        # src/predictor.py trả về cả cột cờ 0/1 (giao_hang…) lẫn xác suất (p_giao_hang…); phải lấy xác suất
        FakeTopicPredictor.layout = "real"
        rows = self.make().predict(["Giao hàng nhanh", "bình thường"], model="svm")
        self.assertEqual(rows[0]["probs"]["giao_hang"], 0.9)
        self.assertEqual(rows[0]["probs"]["gia_ca"], 0.2)           # nếu lấy nhầm cờ 0/1 sẽ ra 0
        self.assertEqual(rows[1]["probs"]["cskh"], 0.4)             # cờ fallback là 1, xác suất vẫn là 0,4
        service = PredictionService(self.make())
        self.assertEqual(service.predict(["bình thường"], "svm", 0.5)[0]["labels"], ["cskh"])

    def test_same_pattern_matching_two_columns_is_an_error(self):
        table = pd.DataFrame([{"p_giao_hang": .6, "P_Giao_Hang": .7, "chat_luong": .1, "gia_ca": .1,
                               "dong_goi": .1, "cskh": .1}])
        with self.assertRaises(PredictionError) as ctx:
            rp.rows_from_table(table)
        self.assertIn("giao_hang", str(ctx.exception))

    def test_empty_input_returns_no_rows_without_touching_the_model(self):
        p = self.make()
        self.assertEqual(p.predict([], model="svm"), [])
        self.assertEqual(FakeTopicPredictor.created, [])

    def test_missing_library_or_model_file_gives_actionable_error(self):
        for exc in (ImportError("No module named 'torch'"), FileNotFoundError("models/ml/lr.joblib")):
            class Broken(FakeTopicPredictor):
                def __init__(self, cfg, model, _exc=exc):
                    raise _exc
            p = rp.RepoPredictor(self.tmp.name, predictor_cls=Broken, config=object())
            with self.assertRaises(PredictionError) as ctx:
                p.predict(["a"], model="lr")
            msg = str(ctx.exception)
            self.assertIn("Logistic Regression", msg)
            self.assertIn(type(exc).__name__, msg)
            self.assertIn("models/", msg)

    def test_text_views_are_filled_from_repo_preprocess_when_predict_has_none(self):
        FakeTopicPredictor.layout = "real"                           # bảng thật không có text_clean, text_seg
        pre = types.ModuleType("src.preprocess")
        calls = []
        pre.clean_text = lambda t, lowercase=True: (calls.append(lowercase), t.lower().strip())[1]
        pre.segment = lambda c: c.replace(" ", "_")
        with mock.patch.dict(sys.modules, {"src": types.ModuleType("src"), "src.preprocess": pre}):
            r = PredictionService(self.make()).predict(["Giao hàng NHANH "], "svm", 0.5)[0]
        self.assertEqual((r["clean"], r["seg"]), ("giao hàng nhanh", "giao_hàng_nhanh"))
        self.assertEqual(calls, [True])                              # lowercase lấy từ model_card.json

    def test_missing_preprocess_does_not_break_prediction(self):
        FakeTopicPredictor.layout = "real"
        with mock.patch.dict(sys.modules, {"src.preprocess": None}):
            r = PredictionService(self.make()).predict(["Giao hàng nhanh"], "svm", 0.5)[0]
        self.assertEqual(r["labels"], ["giao_hang"])
        self.assertIsNone(r["clean"])

    def test_text_columns_from_predict_are_kept_as_they_are(self):
        called = []
        pre = types.ModuleType("src.preprocess")
        pre.clean_text = lambda *a, **k: called.append(1)
        pre.segment = pre.clean_text
        with mock.patch.dict(sys.modules, {"src": types.ModuleType("src"), "src.preprocess": pre}):
            r = PredictionService(self.make()).predict(["Giao hàng nhanh"], "svm", 0.5)[0]   # layout keys có text_clean
        self.assertEqual(r["seg"], "giao_hàng_nhanh")
        self.assertEqual(called, [])

    def test_models_dir_defaults_to_config_model_dir(self):
        cfg = types.SimpleNamespace(model_dir=Path(self.tmp.name))
        p = rp.RepoPredictor(predictor_cls=FakeTopicPredictor, config=cfg)
        self.assertEqual(p.models_dir, Path(self.tmp.name))
        self.assertEqual(p.default_model(), "svm")


class SharedEncoderTests(unittest.TestCase):
    """TopicPredictor thật nạp PhoBERT trong __init__; 4 mô hình phải dùng chung MỘT bản (~540 MB)."""

    def setUp(self):
        import joblib
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        write_card(self.tmp.name)
        ml = Path(self.tmp.name, "ml")
        ml.mkdir()
        for key in ("lr", "svm", "lgbm"):
            joblib.dump({"fake_model": key}, ml / f"{key}.joblib")
        self.cfg = types.SimpleNamespace(model_dir=Path(self.tmp.name), ml_dir=ml)
        specs = types.ModuleType("src.ml_models")
        specs.ML_SPECS = {"lr": (None, {}, "proba"), "svm": (None, {}, "decision"), "lgbm": (None, {}, "proba")}
        patcher = mock.patch.dict(sys.modules, {"src": types.ModuleType("src"), "src.ml_models": specs})
        patcher.start()
        self.addCleanup(patcher.stop)
        SharedFake.created = []
        FakeTopicPredictor.layout = "keys"

    def test_one_encoder_for_all_four_models_and_own_classifier_each(self):
        p = rp.RepoPredictor(predictor_cls=SharedFake, config=self.cfg)
        for key in ("svm", "lr", "lgbm", "phobert"):
            p.predict(["Giao hàng nhanh"], model=key)
        self.assertEqual(SharedFake.created, ["svm"])                  # chỉ TopicPredictor đầu tiên được tạo
        got = {k: p._cache[k] for k in ("svm", "lr", "lgbm", "phobert")}
        self.assertEqual(len({id(v.model) for v in got.values()}), 1)  # cùng một bộ mã hóa
        self.assertEqual(len({id(v.tokenizer) for v in got.values()}), 1)
        self.assertEqual({k: v.key for k, v in got.items()}, {k: k for k in got})
        self.assertEqual({k: v.kind for k, v in got.items()},
                         {"svm": "decision", "lr": "proba", "lgbm": "proba", "phobert": None})
        self.assertIsNone(got["phobert"].ml)
        self.assertEqual(got["lr"].ml, {"fake_model": "lr"})            # đọc models/ml/lr.joblib
        self.assertEqual(got["svm"].ml, {"fake_model": "svm"})          # bản gốc không bị đổi bởi các bản sao

    def test_starting_with_phobert_then_a_classical_model(self):
        p = rp.RepoPredictor(predictor_cls=SharedFake, config=self.cfg)
        p.predict(["a"], model="phobert")
        p.predict(["a"], model="lgbm")
        self.assertEqual(SharedFake.created, ["phobert"])
        self.assertIsNone(p._cache["phobert"].ml)
        self.assertEqual(p._cache["lgbm"].ml, {"fake_model": "lgbm"})

    def test_missing_joblib_for_a_later_model_is_reported(self):
        p = rp.RepoPredictor(predictor_cls=SharedFake, config=self.cfg)
        p.predict(["a"], model="svm")
        Path(self.cfg.ml_dir, "lr.joblib").unlink()
        with self.assertRaises(PredictionError) as ctx:
            p.predict(["a"], model="lr")
        self.assertIn("lr.joblib", str(ctx.exception))


class SharedFake(FakeTopicPredictor):
    """Có đủ thuộc tính như src.predictor.TopicPredictor: key, model, tokenizer, ml, kind."""

    def __init__(self, cfg, model):
        super().__init__(cfg, model)
        self.key, self.model, self.tokenizer = model, object(), object()
        self.ml, self.kind = ("base-ml" if model != "phobert" else None), None
        if model == "svm":
            import joblib
            self.ml, self.kind = joblib.load(Path(cfg.ml_dir) / "svm.joblib"), "decision"


class EncFake(SharedFake):
    """TopicPredictor giả có đủ thuộc tính để chạy đường một lượt PhoBERT (max_len, device, lowercase)."""
    max_len, device, lowercase = 128, "cpu", True

    def __init__(self, cfg, model):
        super().__init__(cfg, model)
        if model in ("lr", "lgbm"):                       # SharedFake chỉ nạp .joblib của svm; TopicPredictor thật nạp mọi mô hình
            import joblib
            self.ml, self.kind = joblib.load(Path(cfg.ml_dir) / f"{model}.joblib"), "proba"

    def predict(self, texts):
        probs, emb = _fake_inference(texts)
        if self.key != "phobert":
            probs = _fake_get_probs(self.ml, emb, self.kind)
        df = pd.DataFrame(np.round(probs, 4), columns=list(LABELS))
        df.insert(0, "text", list(texts))
        return df


def _fake_inference(texts):
    n = len(texts)
    idx = np.arange(1, n + 1, dtype=np.float32)[:, None]
    probs = ((idx * np.arange(3, 8, dtype=np.float32)[None, :]) % 10) / 10
    emb = np.tile(((idx * 7) % 13) / 13, (1, 8)).astype(np.float32)
    return probs.astype(np.float32), emb


def _fake_get_probs(ml, emb, kind):
    factor = {"lr": 0.9, "svm": 1.0, "lgbm": 0.7}[ml["fake_model"]]
    base = np.hstack([emb[:, :5]]) * factor
    return np.clip(base + (0.05 if kind == "decision" else 0.0), 0, 1).astype(np.float32)


class SharedPassTests(unittest.TestCase):
    """predict_models: một lượt PhoBERT cho cả bốn mô hình, kết quả trùng predict() từng mô hình."""

    def setUp(self):
        import joblib
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        write_card(self.tmp.name)
        ml = Path(self.tmp.name, "ml")
        ml.mkdir()
        for key in ("lr", "svm", "lgbm"):
            joblib.dump({"fake_model": key}, ml / f"{key}.joblib")
        self.cfg = types.SimpleNamespace(model_dir=Path(self.tmp.name), ml_dir=ml,
                                         processed_data=Path(self.tmp.name, "processed.csv"))
        self.calls = []

        def run_inference(model, loader, device):
            self.calls.append(loader)
            return _fake_inference(loader)

        mods = {"src": types.ModuleType("src"), "src.ml_models": types.ModuleType("src.ml_models"),
                "src.preprocess": types.ModuleType("src.preprocess"), "src.phobert_model": types.ModuleType("src.phobert_model")}
        mods["src.ml_models"].ML_SPECS = {"lr": (None, {}, "proba"), "svm": (None, {}, "decision"), "lgbm": (None, {}, "proba")}
        mods["src.ml_models"].get_probs = _fake_get_probs
        mods["src.preprocess"].preprocess_many = lambda texts, lowercase=True: list(texts)
        mods["src.preprocess"].clean_text = lambda t, lowercase=True: t.lower() if lowercase else t
        mods["src.preprocess"].segment = lambda t: t.replace(" ", "_")
        mods["src.phobert_model"].make_loader = lambda seg, y, tok, max_len, bs, shuffle=False: list(seg)
        mods["src.phobert_model"].run_inference = run_inference
        patcher = mock.patch.dict(sys.modules, mods)
        patcher.start()
        self.addCleanup(patcher.stop)
        SharedFake.created = []
        FakeTopicPredictor.layout = "keys"
        self.texts = ["a", "b", "c", "d", "e", "f", "g"]

    def make(self):
        return rp.RepoPredictor(predictor_cls=EncFake, config=self.cfg)

    def test_one_phobert_pass_for_four_models(self):
        p = self.make()
        out = p.predict_models(self.texts, ["lr", "svm", "lgbm", "phobert"])
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(list(out), ["lr", "svm", "lgbm", "phobert"])
        self.assertTrue(all(len(rows) == len(self.texts) for rows in out.values()))

    def test_same_probabilities_as_predicting_each_model_alone(self):
        p = self.make()
        fast = p.predict_models(self.texts, list(p.available_models()))
        for key in p.available_models():
            alone = p.predict(self.texts, key)
            self.assertEqual([r["probs"] for r in fast[key]], [r["probs"] for r in alone], key)

    def test_models_default_to_all_available(self):
        p = self.make()
        self.assertEqual(list(p.predict_models(self.texts)), p.available_models())

    def test_empty_input_does_not_touch_the_model(self):
        p = self.make()
        self.assertEqual(p.predict_models([], ["lr", "svm"]), {"lr": [], "svm": []})
        self.assertEqual(self.calls, [])
        self.assertEqual(SharedFake.created, [])

    def test_unknown_model_is_an_error_not_a_fallback(self):
        with self.assertRaises(PredictionError):
            self.make().predict_models(self.texts, ["lr", "khong_co"])

    def test_if_the_shared_pass_fails_each_model_is_run_on_its_own(self):
        p = self.make()
        sys.modules["src.phobert_model"].make_loader = mock.Mock(side_effect=RuntimeError("hỏng"))
        with self.assertLogs(rp.log, "WARNING"):
            out = p.predict_models(self.texts, ["lr", "phobert"])
        self.assertEqual(sorted(out), ["lr", "phobert"])
        self.assertEqual(len(out["lr"]), len(self.texts))

    def test_a_predictor_without_the_encoder_attributes_uses_the_slow_path(self):
        p = rp.RepoPredictor(predictor_cls=SharedFake, config=self.cfg)       # SharedFake không có max_len/device/lowercase
        with mock.patch.object(rp.RepoPredictor, "predict", wraps=p.predict) as spy:
            out = p.predict_models(["Giao hàng nhanh"], ["lr", "svm"])
        self.assertEqual(spy.call_count, 2)
        self.assertEqual(sorted(out), ["lr", "svm"])

    def test_clean_texts_use_the_repo_function_and_the_card_lowercase_flag(self):
        p = self.make()
        self.assertEqual(p.clean_texts(["Giao NHANH"]), ["giao nhanh"])
        write_card(self.tmp.name, lowercase=False)
        self.assertEqual(self.make().clean_texts(["Giao NHANH"]), ["Giao NHANH"])

    def test_seen_texts_are_train_and_val_only(self):
        pd.DataFrame({"text_clean": ["t1", "t2", "v1", "x1", None], "split": ["train", "train", "val", "test", "train"]}) \
            .to_csv(self.cfg.processed_data, index=False)
        self.assertEqual(self.make().seen_clean_texts(), frozenset({"t1", "t2", "v1"}))

    def test_seen_texts_are_read_once(self):
        pd.DataFrame({"text_clean": ["t1"], "split": ["train"]}).to_csv(self.cfg.processed_data, index=False)
        p = self.make()
        first = p.seen_clean_texts()
        self.cfg.processed_data.unlink()
        self.assertIs(p.seen_clean_texts(), first)

    def test_missing_or_incomplete_processed_data_gives_none_not_a_guess(self):
        p = self.make()
        with self.assertLogs(rp.log, "WARNING"):
            self.assertIsNone(p.seen_clean_texts())
        pd.DataFrame({"text_clean": ["t1"]}).to_csv(self.cfg.processed_data, index=False)     # thiếu cột split
        with self.assertLogs(rp.log, "WARNING"):
            self.assertIsNone(self.make().seen_clean_texts())


class LoadServiceTests(unittest.TestCase):
    """load_service(mock=False) với gói src giả đặt trong sys.modules."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        write_card(self.tmp.name)
        FakeTopicPredictor.created = []
        FakeTopicPredictor.layout = "keys"
        pkg = types.ModuleType("src")
        pkg.__path__ = []
        mod_pred = types.ModuleType("src.predictor")
        mod_pred.TopicPredictor = FakeTopicPredictor
        mod_cfg = types.ModuleType("src.config")
        mod_cfg.Config = lambda: object()
        patcher = mock.patch.dict(sys.modules, {"src": pkg, "src.predictor": mod_pred, "src.config": mod_cfg})
        patcher.start()
        self.addCleanup(patcher.stop)
        p2 = mock.patch.object(rp, "DEFAULT_MODELS_DIR", Path(self.tmp.name))
        p2.start()
        self.addCleanup(p2.stop)

    def test_real_mode_loads_with_four_models(self):
        service = load_service(mock=False)
        self.assertFalse(service.is_mock)
        self.assertEqual(service.available(), ["lr", "svm", "lgbm", "phobert"])
        self.assertEqual(service.predict(["Giao hàng nhanh"], "auto", 0.5)[0]["labels"], ["giao_hang"])

    def test_real_mode_without_src_predictor_explains_what_is_missing(self):
        sys.modules["src.predictor"] = types.ModuleType("src.predictor")      # không có TopicPredictor
        with self.assertRaises(PredictionError) as ctx:
            load_service(mock=False)
        self.assertIn("TopicPredictor", str(ctx.exception))
        self.assertIn("--mock", str(ctx.exception))

    def test_real_mode_without_models_folder(self):
        with tempfile.TemporaryDirectory() as empty, mock.patch.object(rp, "DEFAULT_MODELS_DIR", Path(empty)):
            with self.assertRaises(PredictionError) as ctx:
                load_service(mock=False)
            self.assertIn("model_card.json", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
