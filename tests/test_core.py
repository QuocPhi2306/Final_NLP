"""Kiểm thử phần lõi của giao diện (không cần mở trình duyệt, không cần mô hình thật).

Chạy từ thư mục ui-v3:  py -m unittest discover -s tests -v
"""
import re
import tempfile
import unittest
from pathlib import Path

import pandas as pd

from app import analytics, review_list as rl
from app.analytics import group_prevalence, rating_by_topic, structure, summarize
from app.components import (count_pill, heatmap, import_help, num, overview, page_label, percent,
                            review_table, score)
from app.constants import LABELS, MIN_GROUP_N, UNKNOWN
from app.csv_handler import ImportStats, export_csv, load_csv, predict_frame
from app.prediction import PredictionError, PredictionService, decide, load_service, normalize_result


class FakePredictor:
    """Bộ dự đoán giả, kết quả xác định: chữ 'multi' → nhiều chủ đề, các chữ khác → không đạt ngưỡng."""

    def default_model(self):
        return "lr"

    def available_models(self):
        return ["lr"]

    def predict(self, texts, model="auto", threshold=.5):
        out = []
        for text in texts:
            if "multi" in text:
                scores = dict(zip(LABELS, [.82, .64, .15, .44, .11]))
            elif "gia" in text:
                scores = dict(zip(LABELS, [.05, .10, .91, .05, .05]))
            else:
                scores = dict(zip(LABELS, [.12, .32, .1, .09, .2]))
            labels, fallback = decide(scores, threshold)
            out.append({"probs": scores, "labels": labels, "fallback": fallback, "clean": text, "seg": text})
        return out


def sample_frame(service, rows):
    """Dựng khung dữ liệu như sau load_csv: luôn có hai cột source và category."""
    frame = pd.DataFrame(rows)
    for column in ("source", "category"):
        if column not in frame:
            frame[column] = UNKNOWN
    return predict_frame(frame, service, "auto", .5)


class CoreTests(unittest.TestCase):
    def setUp(self):
        self.service = PredictionService(FakePredictor())

    # ------------------------------------------------------------ dự đoán (quy tắc 6.4)
    def test_fallback_and_boundary(self):
        p = dict.fromkeys(LABELS, .1)
        p["gia_ca"] = .49
        self.assertEqual(decide(p), (["gia_ca"], True))
        p["giao_hang"] = .5
        self.assertEqual(decide(p), (["giao_hang"], False))

    def test_adapter_and_results(self):
        first, second = self.service.predict(["multi", "vague"])
        self.assertEqual(first["labels"], ["giao_hang", "chat_luong"])
        self.assertTrue(second["fallback"])
        self.assertEqual(second["labels"], ["chat_luong"])
        with self.assertRaises(PredictionError):
            normalize_result({"probs": {"giao_hang": .1}}, .5)
        with self.assertRaises(PredictionError):
            normalize_result({"probs": dict.fromkeys(LABELS, 3.0)}, .5)
        with self.assertRaises(PredictionError):
            self.service.resolve("phobert")

    def test_mock_not_implicit(self):
        with self.assertRaises(PredictionError):
            load_service(mock=True, data_path=None)

    # ------------------------------------------------------------ CSV
    def test_csv(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "reviews.csv"
            pd.DataFrame([
                {"id": "1", "text": "multi", "source": "shopee", "category": "Bình giữ nhiệt"},
                {"id": "1", "text": "multi", "source": "Shopee", "category": "Bình giữ nhiệt"},
                {"id": "1", "text": "multi", "source": "lazada", "category": "Nồi chảo"},
                {"id": "", "text": "vague", "source": "", "category": ""},
                {"id": "", "text": "vague", "source": "", "category": ""},
                {"id": "3", "text": " ", "source": "tiki", "category": ""},
            ]).to_csv(p, index=False, encoding="utf-8-sig")
            df, stats = load_csv(p)
            self.assertEqual((stats.total, stats.empty, stats.duplicate, stats.kept), (6, 1, 1, 4))
            out = predict_frame(df, self.service, "auto", .5, batch_size=1)
            self.assertEqual(len(out), 4)
            s = summarize(out)
            self.assertEqual(s["fallback_rate"], 50)
            self.assertEqual(s["multi_label_rate"], 50)
            self.assertEqual(s["topics"]["chat_luong"], 100)
            self.assertEqual(s["topics"]["giao_hang"], 50)
            self.assertEqual(sum(row["n"] for row in s["category"]), 4)
            exported = Path(export_csv(out))
            try:
                self.assertTrue(exported.read_bytes().startswith(b"\xef\xbb\xbf"))
                self.assertEqual(len(pd.read_csv(exported)), 4)
            finally:
                exported.unlink()
                exported.parent.rmdir()

    def test_csv_missing_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "bad.csv"
            p.write_text("invalid\nhello\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "cột text"):
                load_csv(p)

    def test_export_has_no_helper_columns(self):
        out = sample_frame(self.service, [{"text": "multi", "source": "shopee", "category": "A"}])
        view = rl.prepare(out)
        self.assertTrue(any(c.startswith("_") for c in view.columns))
        self.assertFalse(any(c.startswith("_") for c in out.columns))
        exported = Path(export_csv(out))
        try:
            self.assertFalse(any(c.startswith("_") for c in pd.read_csv(exported).columns))
        finally:
            exported.unlink()
            exported.parent.rmdir()

    # ------------------------------------------------------------ định dạng số
    def test_number_format_vietnamese(self):
        self.assertEqual(num(2937), "2.937")
        self.assertEqual(num(1234567), "1.234.567")
        self.assertEqual(num(0.5, 2), "0,50")
        self.assertEqual(percent(81.26), "81,3%")
        self.assertEqual(percent(0), "0,0%")
        self.assertEqual(score(0.8766), "0,877")

    # ------------------------------------------------------------ tìm kiếm, lọc, sắp xếp, phân trang
    def test_fold_removes_diacritics(self):
        self.assertEqual(rl.fold("Giao HÀNG  nhanh"), "giao hang nhanh")
        self.assertEqual(rl.fold("Đóng gói đẹp"), "dong goi dep")
        self.assertEqual(rl.fold("đ"), "d")
        self.assertEqual(rl.fold(None), "none")

    def _view(self):
        out = sample_frame(self.service, [
            {"text": "Giao hàng multi rất nhanh", "source": "shopee", "category": "Nồi chảo", "product": "Nồi A", "rating": 5},
            {"text": "Sản phẩm bình thường", "source": "tiki", "category": "Bình giữ nhiệt", "product": "Bình B", "rating": 3},
            {"text": "giá rẻ so với chất lượng gia", "source": "shopee", "category": "Nồi chảo", "product": "Chảo C", "rating": 4},
            {"text": "Đóng gói cẩn thận, hàng đến sớm", "source": "lazada", "category": "Bình giữ nhiệt", "product": "Bình B", "rating": 2},
        ])
        return rl.prepare(out)

    def test_search_requires_every_term_anywhere(self):
        view = self._view()
        self.assertEqual(len(rl.apply_filters(view, "giao hang")), 1)
        self.assertEqual(len(rl.apply_filters(view, "GIAO HANG")), 1)
        self.assertEqual(len(rl.apply_filters(view, "hang giao")), 1)          # đảo thứ tự vẫn khớp
        self.assertEqual(len(rl.apply_filters(view, "binh")), 2)               # tìm cả trong tên sản phẩm
        self.assertEqual(len(rl.apply_filters(view, "binh dong goi")), 1)
        self.assertEqual(len(rl.apply_filters(view, "zzzkhongco")), 0)
        self.assertEqual(len(rl.apply_filters(view, "   ")), 4)
        self.assertEqual(len(rl.apply_filters(view, None)), 4)

    def test_search_is_literal_not_regex(self):
        view = rl.prepare(sample_frame(self.service, [{"text": "giá 100.000đ (rẻ)", "source": "x", "category": "y"},
                                                     {"text": "giá 100x000đ", "source": "x", "category": "y"}]))
        self.assertEqual(len(rl.apply_filters(view, "100.000")), 1)
        self.assertEqual(len(rl.apply_filters(view, "(re)")), 1)
        self.assertEqual(len(rl.apply_filters(view, ".*")), 0)

    def test_topic_source_category_filters(self):
        view = self._view()
        self.assertEqual(len(rl.apply_filters(view, topic="giao_hang")), 1)
        self.assertEqual(len(rl.apply_filters(view, topic="gia_ca")), 1)
        self.assertEqual(len(rl.apply_filters(view, topic="multi")), 1)
        self.assertEqual(len(rl.apply_filters(view, topic="fallback")), 2)
        self.assertEqual(len(rl.apply_filters(view, source="shopee")), 2)
        self.assertEqual(len(rl.apply_filters(view, category="Bình giữ nhiệt")), 2)
        both = rl.apply_filters(view, source="tiki", category="Bình giữ nhiệt")
        self.assertEqual(list(both["product"]), ["Bình B"])
        with self.assertRaises(ValueError):
            rl.apply_filters(view, topic="khong_ton_tai")

    def test_sort_modes(self):
        view = self._view()
        default = rl.apply_filters(view)
        self.assertEqual(list(default["_order"]), [0, 1, 2, 3])
        desc = rl.apply_filters(view, sort="score_desc")["_score"].tolist()
        asc = rl.apply_filters(view, sort="score_asc")["_score"].tolist()
        self.assertEqual(desc, sorted(desc, reverse=True))
        self.assertEqual(asc, sorted(asc))
        self.assertEqual(rl.apply_filters(view, sort="topics_desc").iloc[0]["_order"], 0)   # review đa chủ đề lên đầu
        lengths = rl.apply_filters(view, sort="length_desc")["_len"].tolist()
        self.assertEqual(lengths, sorted(lengths, reverse=True))

    def test_rating_asc_puts_lowest_stars_first_and_missing_last(self):
        rows = [{"text": "multi", "rating": 5}, {"text": "gia", "rating": 1}, {"text": "vague", "rating": ""},
                {"text": "multi hai", "rating": 2}, {"text": "gia hai", "rating": 1}, {"text": "khác", "rating": 9},
                {"text": "khác nữa", "rating": "abc"}]
        view = rl.prepare(sample_frame(self.service, rows))
        out = rl.apply_filters(view, sort="rating_asc")
        self.assertEqual(out["_rating"].dropna().tolist(), [1.0, 1.0, 2.0, 5.0])
        self.assertEqual(list(out["_order"])[:2], [1, 4])                   # cùng 1 sao: giữ thứ tự trong file
        self.assertTrue(out["_rating"].iloc[4:].isna().all())              # trống, ngoài 1 đến 5 hoặc không phải số: xuống cuối
        self.assertEqual(list(out["_order"])[4:], [2, 5, 6])

    def test_rating_desc_puts_highest_stars_first_and_missing_last(self):
        rows = [{"text": "multi", "rating": 5}, {"text": "gia", "rating": 1}, {"text": "vague", "rating": ""},
                {"text": "multi hai", "rating": 5}, {"text": "gia hai", "rating": 3}, {"text": "khác", "rating": 0}]
        view = rl.prepare(sample_frame(self.service, rows))
        out = rl.apply_filters(view, sort="rating_desc")
        self.assertEqual(out["_rating"].dropna().tolist(), [5.0, 5.0, 3.0, 1.0])
        self.assertEqual(list(out["_order"])[:2], [0, 3])                   # cùng 5 sao: giữ thứ tự trong file
        self.assertEqual(list(out["_order"])[4:], [2, 5])                   # trống hoặc 0 sao (ngoài 1 đến 5): xuống cuối

    def test_rating_asc_without_rating_column_keeps_file_order(self):
        view = rl.prepare(sample_frame(self.service, [{"text": f"khác {i}"} for i in range(4)]).drop(columns=["rating"], errors="ignore"))
        self.assertTrue(view["_rating"].isna().all())
        self.assertEqual(list(rl.apply_filters(view, sort="rating_asc")["_order"]), [0, 1, 2, 3])

    def test_rating_sort_is_offered_and_combines_with_department_filter(self):
        # giao diện chỉ có 2 kiểu sắp xếp theo điểm đánh giá, mặc định đánh giá thấp lên trước
        self.assertEqual(rl.SORT_OPTIONS, [("Điểm từ thấp đến cao", "rating_asc"), ("Điểm từ cao đến thấp", "rating_desc")])
        self.assertEqual(rl.DEFAULT_SORT, "rating_asc")
        rows = [{"text": "giao hàng nhanh multi", "rating": 4}, {"text": "giao hàng gia", "rating": 1},
                {"text": "giao hàng multi hai", "rating": 2}]
        view = rl.prepare(sample_frame(self.service, rows))
        dept = rl.department_names()[0]
        out = rl.apply_filters(view, dept=dept, sort="rating_asc")
        self.assertGreaterEqual(len(out), 2, "phải còn ít nhất 2 review để phép so sánh có nghĩa")
        self.assertEqual(out["_rating"].dropna().tolist(), sorted(out["_rating"].dropna().tolist()))
        self.assertEqual(out["_rating"].iloc[0], out["_rating"].min())

    def test_equal_scores_keep_file_order(self):
        view = rl.prepare(sample_frame(self.service, [{"text": f"khác {i}", "source": "s", "category": "c"} for i in range(6)]))
        self.assertEqual(list(rl.apply_filters(view, sort="score_desc")["_order"]), list(range(6)))
        self.assertEqual(list(rl.apply_filters(view, sort="score_asc")["_order"]), list(range(6)))

    def test_options_most_frequent_first(self):
        view = self._view()
        self.assertEqual(rl.options(view, "source"), ["shopee", "lazada", "tiki"])
        self.assertEqual(rl.options(view, "category"), ["Bình giữ nhiệt", "Nồi chảo"])

    def test_page_bounds(self):
        self.assertEqual(rl.page_bounds(586, 1, 25), (1, 24, 0, 25))
        self.assertEqual(rl.page_bounds(586, 24, 25), (24, 24, 575, 586))
        self.assertEqual(rl.page_bounds(586, 99, 25), (24, 24, 575, 586))     # trang vượt quá → kẹp lại
        self.assertEqual(rl.page_bounds(586, 0, 25), (1, 24, 0, 25))
        self.assertEqual(rl.page_bounds(0, 1, 25), (1, 1, 0, 0))
        self.assertEqual(rl.page_bounds(25, 1, 25), (1, 1, 0, 25))
        self.assertEqual(rl.page_bounds(26, 2, 25), (2, 2, 25, 26))
        self.assertEqual(rl.page_bounds(10, None, 0), (1, 10, 0, 1))          # cỡ trang không hợp lệ → 1

    # ------------------------------------------------------------ phân tích số liệu
    def test_structure_counts(self):
        out = sample_frame(self.service, [{"text": "multi"}, {"text": "multi"}, {"text": "gia"}, {"text": "vague"}])
        s = structure(out)
        self.assertEqual(s["n"], 4)
        self.assertEqual([p["n"] for p in s["parts"]], [2, 2, 0])       # multi = 2 chủ đề, gia/vague = 1
        self.assertAlmostEqual(sum(p["pct"] for p in s["parts"]), 100)
        self.assertAlmostEqual(s["mean"], 1.5)
        empty = structure(out.iloc[0:0])
        self.assertEqual((empty["n"], empty["mean"]), (0, 0.0))
        self.assertEqual([p["pct"] for p in empty["parts"]], [0.0, 0.0, 0.0])

    def test_rating_by_topic(self):
        out = sample_frame(self.service, [{"text": "multi", "rating": 5}, {"text": "multi", "rating": 3},
                                          {"text": "gia", "rating": 1}, {"text": "vague", "rating": 4}])
        r = rating_by_topic(out)
        self.assertAlmostEqual(r["overall"], 3.25)
        self.assertEqual(r["n"], 4)
        self.assertAlmostEqual(r["topics"]["giao_hang"]["mean"], 4.0)
        self.assertEqual(r["topics"]["giao_hang"]["n"], 2)
        self.assertAlmostEqual(r["topics"]["gia_ca"]["mean"], 1.0)

    def test_rating_by_topic_unusable(self):
        no_col = sample_frame(self.service, [{"text": "multi"}])
        self.assertIsNone(rating_by_topic(no_col))
        garbage = sample_frame(self.service, [{"text": "multi", "rating": "abc"}, {"text": "gia", "rating": 9}])
        self.assertIsNone(rating_by_topic(garbage))
        sparse = sample_frame(self.service, [{"text": "multi", "rating": 5}, {"text": "gia", "rating": ""},
                                             {"text": "vague", "rating": ""}])
        self.assertIsNone(rating_by_topic(sparse))                      # chỉ 1/3 dòng có sao → bỏ qua
        self.assertIsNone(rating_by_topic(no_col.iloc[0:0]))

    def test_small_groups_are_flagged(self):
        rows = [{"text": "multi", "category": "Lớn"} for _ in range(MIN_GROUP_N)] + [{"text": "gia", "category": "Nhỏ"}]
        groups = {g["name"]: g for g in group_prevalence(sample_frame(self.service, rows), "category")}
        self.assertFalse(groups["Lớn"]["small"])
        self.assertTrue(groups["Nhỏ"]["small"])

    # ------------------------------------------------------------ HTML: nội dung và chống chèn mã
    def test_escape(self):
        out = sample_frame(self.service, [{"text": "<script>", "category": "<img>", "source": "test",
                                           "product": "<b>sp</b>", "review_id": "<i>1</i>"}])
        table = review_table(rl.prepare(out))
        for bad in ("<script>", "<img>", "<b>sp</b>", "<i>1</i>"):
            self.assertNotIn(bad, table)
        self.assertNotIn("<img>", heatmap(group_prevalence(out, "category"), "x", "y"))
        self.assertNotIn("<img>", heatmap(group_prevalence(out, "category"), "<img>", "<img>", "<img>"))

    def test_review_table_content(self):
        view = self._view()
        html = review_table(rl.apply_filters(view, topic="multi"))
        self.assertIn("Giao hàng multi rất nhanh", html)
        self.assertIn("Giao hàng</span>", html)           # nhãn chủ đề
        self.assertIn("Shopee".lower(), html.lower())
        self.assertEqual(html.count("<tr>"), 2)            # 1 hàng tiêu đề + 1 review
        fallback = review_table(rl.apply_filters(view, topic="fallback"))
        self.assertIn("Fallback", fallback)
        self.assertNotIn("Fallback", review_table(rl.apply_filters(view, topic="multi")))

    def test_review_table_shows_product_group_only(self):
        rows = [{"text": "multi", "source": "shopee", "category": "Hộp cơm văn phòng", "product": "Hộp cơm thủy tinh LocknLock XYZ"},
                {"text": "gia", "source": "tiki", "category": "Hộp đựng thực phẩm", "product": ""}]
        html = review_table(rl.prepare(sample_frame(self.service, rows)))
        self.assertIn("<th>Nhóm sản phẩm</th>", html)
        self.assertNotIn("<th>Sản phẩm</th>", html)
        cells = re.findall(r'<td data-label="Nhóm sản phẩm">(.*?)</td>', html)
        self.assertEqual(cells, ['<span class="lk-group">Hộp cơm văn phòng</span>', '<span class="lk-group">Hộp đựng thực phẩm</span>'])
        self.assertNotIn("LocknLock XYZ", html)        # tên sản phẩm không còn hiện trong bảng
        # tìm kiếm vẫn khớp tên sản phẩm nếu file có cột này
        found = rl.apply_filters(rl.prepare(sample_frame(self.service, rows)), query="thủy tinh")
        self.assertEqual(len(found), 1)

    def test_review_table_has_rating_and_model_score_columns(self):
        rows = [{"text": "multi", "source": "shopee", "category": "A", "rating": 1},
                {"text": "gia", "source": "tiki", "category": "A", "rating": ""}]
        html = review_table(rl.prepare(sample_frame(self.service, rows)))
        heads = re.findall(r"<th>(.*?)</th>", html)
        self.assertEqual(heads, ["Review", "Chủ đề dự đoán", "Nhóm sản phẩm", "Nguồn", "Điểm đánh giá", "Điểm mô hình"])
        self.assertNotIn("Điểm cao nhất", html)
        cells = re.findall(r'<td class="lk-c-rate" data-label="Điểm đánh giá">(.*?)</td>', html)
        self.assertEqual(len(cells), 2)
        self.assertIn("lk-stars", cells[0])                                  # 1 sao hiện sao và số
        self.assertTrue(cells[0].rstrip().endswith("1</span>"))
        self.assertNotIn("lk-stars", cells[1])                               # thiếu số sao: dấu gạch, không có sao
        self.assertIn("—", cells[1])
        self.assertNotIn("lk-stars", re.search(r'<td data-label="Nguồn">(.*?)</td>', html).group(1))  # sao không còn nằm trong ô Nguồn

    def test_review_table_empty_and_long_text(self):
        view = self._view()
        self.assertIn("Không tìm thấy review", review_table(rl.apply_filters(view, "zzzkhongco")))
        long_out = sample_frame(self.service, [{"text": "x" * 4000}])
        html = review_table(rl.prepare(long_out))
        self.assertIn("…", html)
        self.assertLess(html.count("x"), 1600)

    def test_pager_labels(self):
        self.assertIn("1–25 / 586 review", count_pill(0, 25, 586))
        self.assertIn("0 review", count_pill(0, 0, 0))
        self.assertIn("Trang <b>2</b> / 24", page_label(2, 24))

    def test_import_help_is_one_compact_box_without_technical_column_names(self):
        html = import_help()
        for label in ("Nội dung review", "Nhóm sản phẩm", "Nguồn (sàn)", "Số sao", "Tên sản phẩm", "Mã review"):
            self.assertIn(f"<strong>{label}</strong>", html)
        self.assertEqual(html.count("Bắt buộc"), 1)
        self.assertEqual(html.count('class="lk-help"'), 1)
        self.assertNotIn("<code>", html)                        # không liệt kê tên cột kỹ thuật
        self.assertNotIn("<table", html)
        self.assertIn("tự chuẩn hóa", html)
        for kind in ("CSV", "XLSX", "JSON", "JSONL", "Label Studio", "5.000", "25 MB"):
            self.assertIn(kind, html)
        self.assertLess(len(html), 2600)                        # gọn: một box, không phải hướng dẫn dài

    def test_overview_layout_depends_on_available_columns(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "a.csv"
            rows = ([{"id": f"a{i}", "text": "multi", "source": s, "category": c, "rating": 5}
                     for i, (s, c) in enumerate([("shopee", "A"), ("tiki", "B")] * 8)]
                    + [{"id": "z", "text": "gia", "source": "shopee", "category": "A", "rating": 1}])
            pd.DataFrame(rows).to_csv(p, index=False, encoding="utf-8-sig")
            df, stats = load_csv(p)
        out = predict_frame(df, self.service, "auto", .5)
        meta = {"file": "a.csv", "model": "Giả lập", "threshold": .5, "is_mock": True, "when": "now"}
        full = overview(stats, summarize(out), meta)
        self.assertIn("Chủ đề theo nhóm sản phẩm", full)
        self.assertIn("Chủ đề theo nguồn", full)
        self.assertIn("Số sao theo chủ đề", full)
        self.assertIn("span-7", full)                    # heatmap nguồn + biểu đồ sao nằm cạnh nhau
        self.assertIn("span-5", full)
        self.assertNotIn("MOCK", full)                   # v3.2: không còn nhãn mock trên thẻ tóm tắt
        self.assertIn("TÓM TẮT DỮ LIỆU", full)
        one_source = overview(stats, summarize(out[out["source"] == "Shopee"]), meta, "Shopee", len(out))
        self.assertNotIn("Chủ đề theo nguồn", one_source)   # đã chọn một nguồn thì không so sánh giữa các sàn
        self.assertIn("Nguồn: Shopee", one_source)
        no_rating = out.drop(columns=["rating"])
        self.assertNotIn("Số sao theo chủ đề", overview(stats, summarize(no_rating), meta))
        self.assertIn("Không có review nào", overview(stats, {"n": 0}, meta))

    def test_hero_reports_the_leading_topic(self):
        meta = {"file": "f.csv", "model": "m", "threshold": .5, "is_mock": False, "when": "now"}
        # hòa: Giao hàng và Chất lượng cùng 2/3 review → xếp theo thứ tự nhãn và nói "ngang"
        tie = sample_frame(self.service, [{"text": "multi"}, {"text": "multi"}, {"text": "gia"}])
        html = overview(ImportStats(3, 0, 0, 3, "n"), summarize(tie), meta)
        self.assertIn("Giao hàng là chủ đề được nhắc nhiều nhất", html)
        self.assertIn("ngang Chất lượng", html)
        self.assertIn("TÓM TẮT DỮ LIỆU", html)
        self.assertNotIn("MOCK", html)
        # rõ ràng: Chất lượng 4/4 (3 review fallback + 1 review đạt ngưỡng), Giao hàng 1/4
        clear = sample_frame(self.service, [{"text": "multi"}, {"text": "vague"}, {"text": "vague"}, {"text": "vague"}])
        html = overview(ImportStats(4, 0, 0, 4, "n"), summarize(clear), meta)
        self.assertIn("Chất lượng là chủ đề được nhắc nhiều nhất", html)
        self.assertIn("cao hơn Giao hàng 75,0 điểm phần trăm", html)


class TopicDonutTests(unittest.TestCase):
    """Biểu đồ tròn chủ đề phải chia đúng 100% tổng lượt nhắc, không dùng % review (vì vượt 100%)."""

    def setUp(self):
        self.service = PredictionService(FakePredictor())

    @staticmethod
    def _summary(counts, n=586):
        return {"n": n, "counts": counts, "topics": {k: v / n * 100 for k, v in counts.items()}}

    def _counts(self, **over):
        base = {"giao_hang": 160, "chat_luong": 475, "gia_ca": 95, "dong_goi": 120, "cskh": 108}
        base.update(over)
        return base

    def test_slices_cover_exactly_one_hundred_percent_of_mentions(self):
        from app.components import _topic_chart
        html = _topic_chart(self._summary(self._counts()))
        self.assertEqual(len(re.findall(r'<path d="[^"]+" fill="#[0-9a-f]{6}">', html)), 5)   # 5 lát (không tính mũi tên của nút)
        shares = [float(m.replace(",", ".")) for m in re.findall(r"<td><b>([\d,]+)%</b></td>", html)]
        self.assertEqual(len(shares), 5)
        self.assertAlmostEqual(sum(shares), 100.0, delta=0.3)
        reviews = [float(m.replace(",", ".")) for m in re.findall(r"<td>([\d,]+)%</td>", html)]
        self.assertGreater(sum(reviews), 100.0)                    # % review cộng lại vượt 100%: đúng lý do không dùng cho biểu đồ tròn
        self.assertIn("<strong>958</strong>", html)                # 160 + 475 + 95 + 120 + 108 lượt nhắc

    def test_largest_slice_first_starts_at_twelve_oclock_and_table_is_ranked(self):
        from app.components import _topic_chart
        html = _topic_chart(self._summary(self._counts()))
        first_path = re.search(r'<path d="([^"]+)" fill="#', html).group(1)
        self.assertTrue(first_path.startswith("M100.00 8.00"), first_path)   # 12 giờ, bán kính ngoài 92
        names = re.findall(r'<span class="lk-keyname"><i[^>]*></i>([^<]+)</span>', html)
        self.assertEqual(names, ["Chất lượng", "Giao hàng", "Đóng gói", "CSKH", "Giá cả"])

    def test_single_topic_is_a_full_ring_and_empty_data_is_safe(self):
        from app.components import _topic_chart
        one = _topic_chart(self._summary(self._counts(giao_hang=0, chat_luong=0, gia_ca=0, dong_goi=0, cskh=10)))
        self.assertIn("<circle", one)
        self.assertEqual(len(re.findall(r'<path d="[^"]+" fill="#', one)), 0)
        self.assertIn("100,0%", one)
        none = _topic_chart(self._summary(self._counts(giao_hang=0, chat_luong=0, gia_ca=0, dong_goi=0, cskh=0)))
        self.assertIn("Chưa có lượt nhắc", none)
        self.assertIn("<strong>0</strong>", none)
        self.assertEqual(len(re.findall(r'<path d="[^"]+" fill="#', none)), 0)

    def test_overview_uses_the_donut_not_bars(self):
        out = sample_frame(self.service, [{"text": "multi"}, {"text": "gia"}, {"text": "vague"}, {"text": "multi hai"}])
        html = overview(ImportStats(4, 0, 0, 4, "n"), summarize(out), {"file": "x.csv", "model": "m", "threshold": 0.5,
                        "is_mock": True, "when": "now"})
        self.assertIn("lk-donut", html)
        self.assertNotIn("lk-bar-row", html)


if __name__ == "__main__":
    unittest.main()
