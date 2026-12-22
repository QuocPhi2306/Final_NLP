"""Kiểm thử so sánh mô hình trên file người dùng nạp: chọn tập test, chỉ số, và các trạng thái của thẻ trên trang.

Chạy từ thư mục ui-v3:  py -m unittest tests.test_model_eval -v
"""
import unittest

import numpy as np
import pandas as pd

from app import model_compare as mc
from app import model_eval as me
from app.constants import LABELS
from app.prediction import PredictionService

KEYS = ["lr", "svm", "lgbm", "phobert"]


def make_frame(n=200, seed=0, with_text=True):
    """n review có nhãn 0/1 (mỗi dòng ít nhất một chủ đề); nội dung mang luôn nhãn thật để bộ dự đoán giả đọc lại."""
    rng = np.random.default_rng(seed)
    Y = (rng.random((n, len(LABELS))) < 0.35).astype(int)
    Y[Y.sum(1) == 0, 0] = 1
    df = pd.DataFrame(Y, columns=list(LABELS))
    df.insert(0, "text", [f"review số {i} nhãn:{''.join(map(str, row))}" for i, row in enumerate(Y)])
    df.insert(0, "id", [f"r{i}" for i in range(n)])
    return df if with_text else df.drop(columns="text")


class FakePredictor:
    """Đọc nhãn thật từ nội dung review rồi lật một số nhãn theo từng mô hình, để biết trước kết quả mỗi mô hình."""
    # mô hình: lật nhãn ở các dòng có chỉ số chia hết cho số này (None = hoàn hảo)
    FLIP = {"lr": None, "svm": 7, "lgbm": 5, "phobert": 3}

    def __init__(self, flip=None, models=None, seen=None):
        self.flip = dict(self.FLIP, **(flip or {}))
        self.models = list(models or KEYS)
        self.seen = seen
        self.calls = []

    def available_models(self):
        return ["auto", *self.models]

    def default_model(self):
        return "svm"

    def predict(self, texts, model="auto", threshold=0.5):
        self.calls.append((model, len(texts)))
        out = []
        for t in texts:
            i = int(t.split()[2])
            bits = [int(c) for c in t.split("nhãn:")[1]]
            step = self.flip.get(model)
            if step and i % step == 0:
                bits[i % len(bits)] ^= 1
            out.append({"probs": {lab: (0.9 if b else 0.1) for lab, b in zip(LABELS, bits)}})
        return out

    def clean_texts(self, texts):
        return [str(t).lower().strip() for t in texts]

    def seen_clean_texts(self):
        return self.seen


class TruthColumns(unittest.TestCase):
    def test_five_label_columns_with_or_without_accents(self):
        self.assertEqual(me.truth_columns(["text", *LABELS]), {lab: lab for lab in LABELS})
        cols = ["text", "Giao hàng", "Chất lượng", "Giá cả", "Đóng gói", "CSKH"]
        found = me.truth_columns(cols)
        self.assertEqual(set(found), set(LABELS))
        self.assertEqual(found["giao_hang"], "Giao hàng")

    def test_missing_label_column_means_no_labels(self):
        self.assertIsNone(me.truth_columns(["text", "giao_hang", "chat_luong", "gia_ca", "dong_goi"]))
        self.assertIsNone(me.truth_columns(["text", "rating"]))

    def test_columns_written_by_the_app_are_not_mistaken_for_truth(self):
        self.assertIsNone(me.truth_columns(["text", *[f"prob_{lab}" for lab in LABELS], *[f"pred_{lab}" for lab in LABELS]]))

    def test_parse_flag(self):
        for value in (1, 1.0, "1", "1.0", True, "true", "Có", " yes "):
            self.assertEqual(me.parse_flag(value), 1, value)
        for value in (0, 0.0, "0", False, "False", "không", "no"):
            self.assertEqual(me.parse_flag(value), 0, value)
        for value in ("", "abc", None, float("nan"), 2, "0,5"):
            self.assertIsNone(me.parse_flag(value), value)


class BuildEvalSet(unittest.TestCase):
    def test_without_labels_returns_none(self):
        self.assertIsNone(me.build_eval_set(make_frame().drop(columns=list(LABELS))))

    def test_plain_labelled_file_uses_every_row(self):
        es = me.build_eval_set(make_frame(120))
        self.assertTrue(es.ok)
        self.assertEqual((len(es.df), es.Y.shape), (120, (120, 5)))
        self.assertEqual(es.info["n_used"], 120)
        self.assertFalse(es.info["leak_checked"])

    def test_labels_are_read_from_the_matching_columns(self):
        df = make_frame(60)
        es = me.build_eval_set(df)
        np.testing.assert_array_equal(es.Y, df[list(LABELS)].to_numpy())

    def test_invalid_and_no_topic_rows_are_dropped(self):
        df = make_frame(100).astype({lab: object for lab in LABELS})
        df.loc[0, "gia_ca"] = "không rõ"                  # nhãn không đọc được
        df.loc[1, list(LABELS)] = 0                       # không có chủ đề nào
        df.loc[2, "cskh"] = ""                            # thiếu nhãn
        es = me.build_eval_set(df)
        self.assertEqual((es.info["n_invalid"], es.info["n_no_topic"], es.info["n_used"]), (2, 1, 97))
        self.assertNotIn("r0", set(es.df["id"]))
        self.assertNotIn("r1", set(es.df["id"]))

    def test_label_columns_written_as_text_are_understood(self):
        df = make_frame(60)
        for lab in LABELS:
            df[lab] = df[lab].map({1: "1", 0: "0"})
        es = me.build_eval_set(df)
        self.assertEqual(es.info["n_used"], 60)

    def test_split_column_keeps_only_test_rows(self):
        df = make_frame(120)
        df["split"] = ["train"] * 50 + ["val"] * 20 + ["test"] * 50
        es = me.build_eval_set(df)
        self.assertTrue(es.info["split_column"])
        self.assertEqual((es.info["n_used"], es.info["n_not_test"]), (50, 70))
        self.assertEqual(set(es.df["split"]), {"test"})

    def test_a_column_called_split_with_other_values_is_ignored(self):
        df = make_frame(60)
        df["split"] = ["a", "b"] * 30
        es = me.build_eval_set(df)
        self.assertFalse(es.info["split_column"])
        self.assertEqual(es.info["n_used"], 60)

    def test_reviews_the_models_have_learned_are_removed(self):
        df = make_frame(100)
        seen = {t.lower() for t in df["text"].iloc[:40]}
        es = me.build_eval_set(df, seen, lambda texts: [t.lower() for t in texts])
        self.assertTrue(es.info["leak_checked"])
        self.assertEqual((es.info["n_seen"], es.info["n_used"]), (40, 60))
        self.assertTrue(set(es.df["id"]).isdisjoint({f"r{i}" for i in range(40)}))

    def test_leak_check_compares_the_cleaned_text(self):
        df = make_frame(40)
        df["text"] = [t.upper() for t in df["text"]]      # cùng nội dung sau khi làm sạch
        seen = {t.lower() for t in make_frame(40)["text"].iloc[:10]}
        es = me.build_eval_set(df, seen, lambda texts: [t.lower() for t in texts])
        self.assertEqual(es.info["n_seen"], 10)

    def test_too_many_rows_are_sampled_the_same_way_every_time(self):
        df = make_frame(500)
        a = me.build_eval_set(df, max_rows=100)
        b = me.build_eval_set(df, max_rows=100)
        self.assertEqual((len(a.df), a.info["n_sampled_out"]), (100, 400))
        self.assertEqual(list(a.df["id"]), list(b.df["id"]))
        self.assertEqual(list(a.df.index), list(range(100)))
        self.assertEqual(a.df["id"].tolist(), sorted(a.df["id"], key=lambda s: int(s[1:])))      # giữ thứ tự gốc
        c = me.build_eval_set(df, max_rows=100, seed=1)
        self.assertNotEqual(list(a.df["id"]), list(c.df["id"]))

    def test_default_cap_is_one_thousand(self):
        es = me.build_eval_set(make_frame(1200))
        self.assertEqual((es.info["n_used"], es.info["n_sampled_out"]), (1000, 200))

    def test_too_few_usable_rows_gives_a_reason_not_a_result(self):
        es = me.build_eval_set(make_frame(me.MIN_EVAL_ROWS - 1))
        self.assertFalse(es.ok)
        self.assertIsNone(es.Y)
        self.assertIn(str(me.MIN_EVAL_ROWS), es.reason)
        self.assertTrue(me.build_eval_set(make_frame(me.MIN_EVAL_ROWS)).ok)

    def test_reason_mentions_what_was_removed(self):
        df = make_frame(100)
        seen = {t.lower() for t in df["text"].iloc[:90]}
        es = me.build_eval_set(df, seen, lambda texts: [t.lower() for t in texts])
        self.assertFalse(es.ok)
        self.assertEqual(es.info["n_used"], 10)
        self.assertIn("đã học", es.reason)


class Metrics(unittest.TestCase):
    def test_same_numbers_as_sklearn_and_the_group_formulas(self):
        from sklearn.metrics import f1_score, hamming_loss, precision_score, recall_score
        rng = np.random.default_rng(3)
        for trial in range(30):
            n = int(rng.integers(5, 200))
            Y = (rng.random((n, 5)) < rng.uniform(0.02, 0.8, 5)).astype(int)    # có khi một chủ đề không có review dương nào
            P = (rng.random((n, 5)) < rng.uniform(0.02, 0.8, 5)).astype(int)    # có khi mô hình không đoán chủ đề nào
            got = me.compute_metrics(Y, P)
            want = {"macro_f1": f1_score(Y, P, average="macro", zero_division=0),
                    "micro_f1": f1_score(Y, P, average="micro", zero_division=0),
                    "macro_precision": precision_score(Y, P, average="macro", zero_division=0),
                    "macro_recall": recall_score(Y, P, average="macro", zero_division=0),
                    "hamming_loss": hamming_loss(Y, P), "subset_accuracy": float((Y == P).all(axis=1).mean())}
            for k, v in want.items():
                self.assertAlmostEqual(got[k], v, places=12, msg=f"{trial} {k}")
            for j, lab in enumerate(LABELS):
                self.assertAlmostEqual(got[f"f1_{lab}"], f1_score(Y[:, j], P[:, j], zero_division=0), places=12)

    def test_perfect_and_empty_predictions(self):
        Y = np.array([[1, 0, 0, 0, 0], [0, 1, 1, 0, 0], [0, 0, 0, 1, 1]])
        perfect = me.compute_metrics(Y, Y)
        self.assertEqual((perfect["macro_f1"], perfect["hamming_loss"], perfect["subset_accuracy"]), (1.0, 0.0, 1.0))
        none = me.compute_metrics(Y, np.zeros_like(Y))
        self.assertEqual((none["macro_f1"], none["micro_f1"], none["macro_precision"]), (0.0, 0.0, 0.0))

    def test_the_repo_function_gives_the_same_numbers_when_it_is_importable(self):
        try:
            from src.evaluate import compute_metrics as repo
        except Exception:
            self.skipTest("không có src.evaluate của nhóm trong thư mục này")
        rng = np.random.default_rng(5)
        Y = (rng.random((150, 5)) < 0.4).astype(int)
        P = (rng.random((150, 5)) < 0.4).astype(int)
        ours, theirs = me.compute_metrics(Y, P), repo(Y, P)
        for key in ("macro_f1", "micro_f1", "macro_precision", "macro_recall", "hamming_loss"):
            if key in theirs:
                self.assertAlmostEqual(ours[key], float(theirs[key]), places=9, msg=key)


def service(**kw):
    return PredictionService(FakePredictor(**kw), False)


class CompareModels(unittest.TestCase):
    def run_it(self, df=None, **kw):
        svc = service(**kw)
        es = me.build_eval_set(df if df is not None else make_frame(300, seed=2))
        return svc, es, me.compare_models(svc, es, svc.available(), 0.5, batch_size=64)

    def test_scores_come_from_the_models_and_nothing_is_ranked_or_recommended(self):
        _, es, res = self.run_it()
        self.assertEqual(res["scores"]["lr"]["macro_f1"], 1.0)          # mô hình giả "lr" đoán đúng hoàn toàn
        self.assertLess(res["scores"]["svm"]["macro_f1"], 1.0)
        self.assertEqual(res["n"], len(es.df))
        self.assertEqual(res["support"], {lab: int(es.Y[:, j].sum()) for j, lab in enumerate(LABELS)})
        for gone in ("best", "recommended", "default", "distinct", "vs_default"):
            self.assertNotIn(gone, res)

    def test_scores_follow_the_threshold_rule_with_fallback(self):
        svc = service()
        es = me.build_eval_set(make_frame(60))
        preds = me.run_models(svc, es.df["text"].tolist(), es.Y, ["lr"], 0.5)
        np.testing.assert_array_equal(preds["lr"], es.Y)  # 0,9 >= 0,5 là có; mọi dòng có ít nhất một chủ đề

    def test_batches_keep_the_row_order_and_report_progress(self):
        svc = service()
        es = me.build_eval_set(make_frame(150))
        seen = []
        res = me.compare_models(svc, es, KEYS, 0.5, batch_size=40, progress=lambda d, t: seen.append((d, t)))
        self.assertEqual(seen, [(40, 150), (80, 150), (120, 150), (150, 150)])
        _, _, whole = self.run_it(df=make_frame(150, seed=0))
        for k in KEYS:
            self.assertAlmostEqual(res["scores"][k]["macro_f1"], whole["scores"][k]["macro_f1"], places=12)

    def test_subset_of_models(self):
        svc = service()
        es = me.build_eval_set(make_frame(100))
        res = me.compare_models(svc, es, ["svm", "lgbm"], 0.5)
        self.assertEqual(res["models"], ["svm", "lgbm"])
        self.assertEqual(set(res["scores"]), {"svm", "lgbm"})

    def test_there_is_no_bootstrap_code_left(self):
        self.assertFalse(hasattr(me, "paired_gap"))
        self.assertFalse(hasattr(me, "BOOTSTRAP"))


class ServiceMethods(unittest.TestCase):
    def test_predict_models_without_a_fast_path_calls_each_model(self):
        svc = service()
        got = svc.predict_models(["review số 1 nhãn:10000", "review số 2 nhãn:01000"], ["lr", "auto"], 0.5)
        self.assertEqual(list(got), ["lr", "svm"])
        self.assertEqual([r["labels"] for r in got["lr"]], [["giao_hang"], ["chat_luong"]])
        self.assertEqual([c[0] for c in svc.predictor.calls], ["lr", "svm"])

    def test_predict_models_uses_the_fast_path_when_the_predictor_has_one(self):
        class Fast(FakePredictor):
            def predict_models(self, texts, models=None, threshold=0.5):
                self.fast = (list(models), threshold)
                return {k: self.predict(texts, k, threshold) for k in models}
        svc = PredictionService(Fast(), False)
        svc.predict_models(["review số 1 nhãn:10000"], ["lr", "svm"], 0.5)
        self.assertEqual(svc.predictor.fast, (["lr", "svm"], 0.5))

    def test_predict_models_checks_row_counts_and_model_names(self):
        class Short(FakePredictor):
            def predict_models(self, texts, models=None, threshold=0.5):
                return {k: [] for k in models}
        with self.assertRaises(Exception):
            PredictionService(Short(), False).predict_models(["review số 1 nhãn:10000"], ["lr"], 0.5)
        with self.assertRaises(Exception):
            service().predict_models(["review số 1 nhãn:10000"], ["khong_co"], 0.5)

    def test_seen_texts(self):
        seen, clean = service(seen=frozenset({"a"})).seen_texts()
        self.assertEqual(seen, frozenset({"a"}))
        self.assertEqual(clean([" A "]), ["a"])
        self.assertEqual(service(seen=None).seen_texts(), (None, None))
        self.assertEqual(PredictionService(object(), False).seen_texts(), (None, None))


class LiveView(unittest.TestCase):
    """Thẻ 'Trên file bạn vừa nạp' theo từng tình huống."""

    def state(self, df, file="du_lieu.csv"):
        return {"out": df, "meta": {"file": file}}

    def test_one_model_only(self):
        v = mc.live_view(service(models=["svm"]), self.state(make_frame()), None, 0.5)
        self.assertIn("chỉ nạp một mô hình", v.html)
        self.assertFalse(v.can_run)

    def test_no_data(self):
        v = mc.live_view(service(), None, None, 0.5)
        self.assertIn("Chưa có dữ liệu", v.html)
        self.assertIn('data-page="import"', v.html)
        self.assertFalse(v.can_run)

    def test_unlabelled_file_only_says_f1_cannot_be_computed(self):
        df = make_frame(80).drop(columns=list(LABELS))
        v = mc.live_view(service(), self.state(df), None, 0.5)
        self.assertIn("chưa có nhãn chủ đề thật", v.html)
        self.assertIn("giao_hang", v.html)
        self.assertFalse(v.can_run)
        self.assertNotIn("<table", v.html)
        for gone in ("SVM", "Khuyến nghị", "khuyến nghị", "mặc định", "Mặc định", "0,802"):
            self.assertNotIn(gone, v.html)

    def test_labelled_file_waits_for_a_run_then_shows_the_result_without_any_recommendation(self):
        df = make_frame(300, seed=2)
        svc, st = service(), self.state(df)
        pending = mc.live_view(svc, st, None, 0.5)
        self.assertTrue(pending.can_run)
        self.assertNotIn("<table", pending.html)
        store = mc.run_compare(svc, st, 0.5)
        self.assertIn("result", store)
        done = mc.live_view(svc, st, store, 0.5)
        self.assertFalse(done.can_run)
        self.assertEqual(done.html.count("<tbody>"), 2)          # bảng chỉ số và bảng F1 từng chủ đề
        self.assertIn("Logistic Regression", done.html)
        self.assertIn('data-page="import"', done.html)            # nút chuyển sang Nhập dữ liệu để người dùng tự chọn mô hình
        for gone in ("Khuyến nghị", "khuyến nghị", "khoảng tin cậy", "bootstrap", "Mặc định", "lk-cmp-verdict", "cao nhất là"):
            self.assertNotIn(gone, done.html)

    def test_result_is_kept_when_only_the_model_changes_but_not_when_data_or_threshold_change(self):
        df = make_frame(300, seed=2)
        svc, st = service(), self.state(df)
        store = mc.run_compare(svc, st, 0.5)
        self.assertEqual(mc.live_view(svc, st, store, 0.5).html.count("<tbody>"), 2)
        other_threshold = mc.live_view(svc, st, store, 0.6)
        self.assertTrue(other_threshold.can_run)
        self.assertNotIn("<tbody>", other_threshold.html)
        other_data = mc.live_view(svc, self.state(make_frame(300, seed=9)), store, 0.5)
        self.assertTrue(other_data.can_run)

    def test_data_key_changes_with_content_and_threshold(self):
        a = make_frame(50)
        self.assertEqual(mc.data_key(a, 0.5), mc.data_key(a.copy(), 0.5))
        self.assertNotEqual(mc.data_key(a, 0.5), mc.data_key(a, 0.55))
        b = a.copy()
        b.loc[3, "text"] += " thêm"
        self.assertNotEqual(mc.data_key(a, 0.5), mc.data_key(b, 0.5))

    def test_labelled_file_with_too_few_rows_shows_the_reason_and_can_retry(self):
        svc, st = service(), self.state(make_frame(12))
        store = mc.run_compare(svc, st, 0.5)
        self.assertIn("error", store)
        v = mc.live_view(svc, st, store, 0.5)
        self.assertIn("cần ít nhất 30", v.html)
        self.assertTrue(v.can_run)
        self.assertEqual(svc.predictor.calls, [])         # không chạy mô hình khi không đủ dòng

    def test_a_model_error_becomes_a_message_not_a_crash(self):
        class Boom(FakePredictor):
            def predict(self, texts, model="auto", threshold=0.5):
                raise RuntimeError("hết bộ nhớ")
        store = mc.run_compare(PredictionService(Boom(), False), self.state(make_frame(100)), 0.5)
        self.assertIn("hết bộ nhớ", store["error"])

    def test_training_data_in_the_file_is_not_used_for_ranking(self):
        df = make_frame(300, seed=2)
        seen = frozenset(t.lower() for t in df["text"].iloc[:250])
        svc = PredictionService(FakePredictor(seen=seen), False)
        store = mc.run_compare(svc, self.state(df), 0.5)
        self.assertEqual(store["result"]["n"], 50)
        self.assertEqual(store["result"]["info"]["n_seen"], 250)
        html = mc.live_view(svc, self.state(df), store, 0.5).html
        self.assertIn("Đã tách 50 review test từ 300 dòng của file", html)
        self.assertIn("đã loại 250 review trùng với tập train/val", html)
        self.assertIn("Tập test chỉ có 50 review", html)

    def test_warning_when_training_data_cannot_be_checked(self):
        df = make_frame(300, seed=2)
        svc = service()
        html = mc.live_view(svc, self.state(df), mc.run_compare(svc, self.state(df), 0.5), 0.5).html
        self.assertIn("Không kiểm tra được review nào mô hình đã học", html)

    def test_file_name_and_messages_are_escaped(self):
        df = make_frame(300, seed=2)
        svc = service()
        st = self.state(df, file="<img src=x onerror=alert(1)>.csv")
        html = mc.live_view(svc, st, mc.run_compare(svc, st, 0.5), 0.5).html
        self.assertNotIn("<img", html)
        self.assertIn("&lt;img", html)
        html = mc.live_view(svc, self.state(df.drop(columns=list(LABELS)), file="<b>x</b>.csv"), None, 0.5).html
        self.assertNotIn("<b>x</b>", html)

    def test_running_card_names_the_number_of_models(self):
        self.assertIn("4 mô hình", mc.live_running("a.csv", 4))


if __name__ == "__main__":
    unittest.main()
