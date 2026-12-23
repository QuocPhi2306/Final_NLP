"""Kiểm thử trang So sánh mô hình: số liệu đúng bảng đã kiểm chứng, kiểm tra cấu trúc file, câu nhận xét tính từ dữ liệu.

Chạy từ thư mục ui-v3:  py -m unittest tests.test_model_compare -v
"""
import copy
import json
import tempfile
import unittest
from pathlib import Path

from app import model_compare as mc
from app.components import PAGES
from app.constants import LABELS

# Số liệu tập test (n = 438, seed 42, ngưỡng 0,5, quy tắc 6.4) tính lại từ xác suất đã lưu của nhóm
# và đã khớp model_card.json (test_macro_f1) đến 5 chữ số.
EXPECTED = {
    "lr": dict(macro_f1=.81204, micro_f1=.8615, macro_precision=.793, macro_recall=.834, hamming_loss=.0918, subset_accuracy=.671),
    "svm": dict(macro_f1=.81144, micro_f1=.8603, macro_precision=.784, macro_recall=.845, hamming_loss=.0932, subset_accuracy=.674),
    "lgbm": dict(macro_f1=.80369, micro_f1=.8671, macro_precision=.826, macro_recall=.787, hamming_loss=.0868, subset_accuracy=.689),
    "phobert": dict(macro_f1=.80209, micro_f1=.8527, macro_precision=.745, macro_recall=.871, hamming_loss=.1032, subset_accuracy=.632),
}


def make_data():
    labels = list(LABELS)
    base = {"macro_f1": .8, "micro_f1": .8, "macro_precision": .8, "macro_recall": .8, "hamming_loss": .1,
            "subset_accuracy": .6, "val_macro_f1": .8, "f1": {lab: .7 for lab in labels}}
    models = {k: dict(copy.deepcopy(base), display=mc.SHORT[k]) for k in mc.MODEL_ORDER}
    return {"meta": {"n_test": 100, "n_val": 100, "threshold": .5, "seed": 42, "support": {lab: 30 for lab in labels},
                     "best_by_val": "svm", "model_card_best": "svm", "generated": "2026-01-01"}, "models": models}


class SnapshotFile(unittest.TestCase):
    """File app/assets/test_metrics.json đang đi kèm gói."""

    @classmethod
    def setUpClass(cls):
        cls.data = mc.load_metrics()

    def test_meta(self):
        meta = self.data["meta"]
        self.assertEqual((meta["n_test"], meta["threshold"], meta["seed"]), (438, 0.5, 42))
        self.assertEqual(meta["support"], {"giao_hang": 125, "chat_luong": 374, "gia_ca": 72, "dong_goi": 82, "cskh": 67})
        self.assertEqual(meta["best_by_val"], "svm")
        self.assertEqual(meta["model_card_best"], "svm")

    def test_values_match_verified_table(self):
        for key, want in EXPECTED.items():
            for metric, value in want.items():
                self.assertAlmostEqual(self.data["models"][key][metric], value, places=3 if metric != "macro_f1" else 4,
                                       msg=f"{key}.{metric}")

    def test_val_macro_f1_matches_model_card(self):
        for key, value in {"lr": .81767, "svm": .81953, "lgbm": .81279, "phobert": .81887}.items():
            self.assertAlmostEqual(self.data["models"][key]["val_macro_f1"], value, places=4)

    def test_per_label_f1_samples(self):
        f1 = {k: self.data["models"][k]["f1"] for k in mc.MODEL_ORDER}
        self.assertAlmostEqual(f1["lgbm"]["chat_luong"], .945, places=3)
        self.assertAlmostEqual(f1["phobert"]["gia_ca"], .727, places=3)
        self.assertAlmostEqual(f1["svm"]["cskh"], .776, places=3)


class Validation(unittest.TestCase):
    def test_ok(self):
        self.assertIs(mc.validate(make_data())["meta"]["n_test"], 100)

    def test_rejects_bad_structure(self):
        cases = []
        d = make_data(); del d["models"]["phobert"]; cases.append(d)
        d = make_data(); d["models"]["lr"]["macro_f1"] = 1.2; cases.append(d)
        d = make_data(); d["models"]["lr"]["macro_f1"] = float("nan"); cases.append(d)
        d = make_data(); d["models"]["lr"]["macro_f1"] = True; cases.append(d)
        d = make_data(); d["models"]["svm"]["f1"].pop("cskh"); cases.append(d)
        d = make_data(); d["meta"]["n_test"] = 0; cases.append(d)
        d = make_data(); d["meta"]["support"]["gia_ca"] = 101; cases.append(d)
        d = make_data(); d["meta"]["best_by_val"] = "knn"; cases.append(d)
        d = make_data(); del d["meta"]["seed"]; cases.append(d)
        for i, bad in enumerate(cases):
            with self.subTest(case=i):
                with self.assertRaises(mc.MetricsError):
                    mc.validate(bad)

    def test_load_errors_are_friendly(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "none.json"
            with self.assertRaises(mc.MetricsError) as ctx:
                mc.load_metrics(missing)
            self.assertIn("make_test_metrics.py", str(ctx.exception))
            broken = Path(tmp) / "broken.json"
            broken.write_text("{không phải json", encoding="utf-8")
            with self.assertRaises(mc.MetricsError):
                mc.load_metrics(broken)

    def test_page_shows_error_instead_of_crashing(self):
        with tempfile.TemporaryDirectory() as tmp:
            html = mc.compare_page(Path(tmp) / "none.json")
        self.assertIn("So sánh mô hình", html)
        self.assertIn("Chưa có số liệu để so sánh", html)
        self.assertNotIn("lk-cmp-table", html)


class Page(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = mc.compare_page()

    def test_table_numbers_use_vietnamese_decimal_comma(self):
        for text in ("0,812", "0,820", "0,871", "0,826", "0,087", "0,689"):
            self.assertIn(f">{text}<", self.html)
        self.assertNotIn(">0.812<", self.html)

    def test_best_per_column(self):
        data = mc.load_metrics()
        cols = {k: mc.best_keys(data["models"], k, higher) for k, _, higher, _ in mc.COLUMNS}
        self.assertEqual(cols["macro_f1"], ["lr"])
        self.assertEqual(cols["micro_f1"], ["lgbm"])
        self.assertEqual(cols["macro_precision"], ["lgbm"])
        self.assertEqual(cols["macro_recall"], ["phobert"])
        self.assertEqual(cols["hamming_loss"], ["lgbm"])       # thấp nhất mới là tốt nhất
        self.assertEqual(cols["subset_accuracy"], ["lgbm"])
        self.assertEqual(cols["val_macro_f1"], ["svm"])
        self.assertEqual(self.html.count('class="best"'), 7)

    def test_no_default_model_is_marked_and_no_ai_written_commentary(self):
        self.assertNotIn("Mặc định", self.html)
        for gone in ("Điều rút ra", "Cách đọc", "khuyến nghị", "Khuyến nghị", "chưa có kiểm định", "lk-cmp-notes", "lk-cmp-defs"):
            self.assertNotIn(gone, self.html)

    def test_source_line_names_the_file_and_the_date(self):
        self.assertIn("Tham chiếu từ báo cáo", self.html)
        self.assertIn("app/assets/test_metrics.json, tạo ngày 2026-12-22", self.html)
        self.assertIn("scripts/make_test_metrics.py", self.html)

    def test_two_cards_only_and_both_full_width(self):
        self.assertEqual(self.html.count("<section "), 2)
        self.assertEqual(self.html.count("span-12"), 2)

    def test_twenty_bars_and_five_winners(self):
        self.assertEqual(self.html.count("lk-cmp-row"), 20)
        self.assertEqual(self.html.count("lk-cmp-row win"), 5)
        data = mc.load_metrics()
        self.assertEqual(mc.best_per_topic(data["models"]),
                         {"giao_hang": ["lgbm"], "chat_luong": ["lgbm"], "gia_ca": ["phobert"], "dong_goi": ["lgbm"], "cskh": ["svm"]})

    def test_support_shown_with_each_topic(self):
        for text in ("125 review có nhãn · 28,5%", "374 review có nhãn · 85,4%", "72 review có nhãn · 16,4%",
                     "82 review có nhãn · 18,7%", "67 review có nhãn · 15,3%"):
            self.assertIn(text, self.html)

    def test_bar_width_is_the_value_itself(self):
        self.assertIn("--w:94.46%", self.html)    # LightGBM · Chất lượng 0,9446; trục bắt đầu từ 0, nên độ dài thanh = giá trị

    def test_not_labelled_as_mock(self):
        self.assertNotIn("mock", self.html.lower())

    def test_navigation_and_layout_hooks(self):
        self.assertIn(("compare", "So sánh mô hình", "chart"), PAGES)
        root = Path(mc.__file__).resolve().parents[1] / "app"
        css = (root / "styles.css").read_text(encoding="utf-8")
        app_js = (root / "app.py").read_text(encoding="utf-8")
        self.assertIn('body[data-page="compare"] #lk-p-compare', css)
        self.assertIn('body[data-page="compare"] .lk-nav-item[data-page="compare"]', css)
        self.assertIn("'compare'", app_js)
        self.assertIn('elem_id="lk-p-compare"', app_js)


class Escaping(unittest.TestCase):
    def test_text_is_escaped_in_page(self):
        d = make_data()
        d["models"]["lr"]["display"] = "<b>x</b>"
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "m.json"
            path.write_text(json.dumps(d), encoding="utf-8")
            html = mc.compare_page(path)
        self.assertNotIn("<b>x</b>", html)
        self.assertIn("&lt;b&gt;x&lt;/b&gt;", html)


if __name__ == "__main__":
    unittest.main()
