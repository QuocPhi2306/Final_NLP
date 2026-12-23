"""Kiểm thử cờ "cần xem lại", ánh xạ chủ đề → bộ phận, bộ lọc và xuất file theo bộ phận.

Chạy từ thư mục gốc:  py -m unittest discover -s tests -v
"""
import tempfile
import unittest
from pathlib import Path

import pandas as pd

from app import analytics, review_flags as rf, review_list as rl
from app.components import overview, review_table
from app.constants import DEPARTMENTS, LABELS, REVIEW_NEAR_MARGIN, REVIEW_SHORT_WORDS
from app.csv_handler import export_csv, predict_frame
from app.prediction import PredictionService, decide

# Điểm theo thứ tự giao_hang, chat_luong, gia_ca, dong_goi, cskh. Chữ của mỗi review được chọn để có đúng 4 từ trở lên
# (trừ những dòng cố ý ngắn) nên lý do "short" chỉ xuất hiện khi muốn.
TABLE = {
    "mot review rat ro rang khong mo ho": [.90, .10, .10, .10, .10],        # không cờ
    "diem sat duoi nguong bon muoi sau": [.90, .46, .10, .10, .10],         # 0,46: lệch 0,04 → near
    "diem sat tren nguong nam muoi tu": [.90, .54, .10, .10, .10],          # 0,54: lệch 0,04 → near
    "diem dung bien duoi bon muoi lam": [.90, .45, .10, .10, .10],          # 0,45: lệch đúng 0,05 → KHÔNG cờ
    "diem dung bien tren nam muoi lam": [.90, .55, .10, .10, .10],          # 0,55: lệch đúng 0,05 → KHÔNG cờ
    "khong chu de nao dat nguong ca": [.20, .20, .20, .20, .30],            # fallback, các điểm đều xa ngưỡng
    "fallback va sat nguong cung luc": [.10, .10, .10, .10, .48],           # fallback + near
    "ngan": [.90, .10, .10, .10, .10],                                       # chỉ short
    "ba tu thoi": [.90, .10, .10, .10, .10],                                 # đúng 3 từ → short
    "bon tu thoi nhe": [.90, .10, .10, .10, .10],                            # 4 từ → không short
    "hai chu de giao hang chat luong": [.90, .90, .10, .10, .10],            # giao_hang + chat_luong
    "diem bay muoi vua du nguong bay": [.90, .70, .10, .10, .10],            # 0,70 chỉ sát khi ngưỡng = 0,7
}


class Scripted:
    def default_model(self):
        return "lr"

    def available_models(self):
        return ["lr"]

    def predict(self, texts, model="auto", threshold=.5):
        out = []
        for text in texts:
            scores = dict(zip(LABELS, TABLE[text]))
            labels, fallback = decide(scores, threshold)
            out.append({"probs": scores, "labels": labels, "fallback": fallback, "clean": text, "seg": text})
        return out


def frame(texts, threshold=.5, **extra):
    rows = [{"text": t, "source": "shopee", "category": "A", **extra} for t in texts]
    return predict_frame(pd.DataFrame(rows), PredictionService(Scripted()), "auto", threshold)


def reasons(out, text):
    row = rf.reason_flags(out).loc[out["text"] == text].iloc[0]
    return [k for k in rf.REASON_ORDER if row[k]]


class FlagRuleTests(unittest.TestCase):
    def test_margin_is_exclusive_and_not_fooled_by_float_error(self):
        out = frame(TABLE)
        self.assertEqual(REVIEW_NEAR_MARGIN, .05)          # các biên bên dưới viết cho mốc 0,05
        self.assertEqual(reasons(out, "mot review rat ro rang khong mo ho"), [])
        self.assertEqual(reasons(out, "diem sat duoi nguong bon muoi sau"), ["near"])
        self.assertEqual(reasons(out, "diem sat tren nguong nam muoi tu"), ["near"])
        self.assertEqual(reasons(out, "diem dung bien duoi bon muoi lam"), [])
        self.assertEqual(reasons(out, "diem dung bien tren nam muoi lam"), [])

    def test_fallback_and_combinations(self):
        out = frame(TABLE)
        self.assertEqual(reasons(out, "khong chu de nao dat nguong ca"), ["fallback"])
        self.assertEqual(reasons(out, "fallback va sat nguong cung luc"), ["fallback", "near"])

    def test_short_review(self):
        out = frame(TABLE)
        self.assertEqual(REVIEW_SHORT_WORDS, 3)
        self.assertEqual(reasons(out, "ngan"), ["short"])
        self.assertEqual(reasons(out, "ba tu thoi"), ["short"])
        self.assertEqual(reasons(out, "bon tu thoi nhe"), [])

    def test_uses_the_threshold_that_was_applied(self):
        text = "diem bay muoi vua du nguong bay"
        self.assertEqual(reasons(frame([text], threshold=.5), text), [])
        self.assertEqual(reasons(frame([text], threshold=.7), text), ["near"])

    def test_single_review_rule_matches_the_table_rule(self):
        out = frame(TABLE)
        for _, row in out.iterrows():
            probs = {k: row["prob_" + k] for k in LABELS}
            expected = reasons(out, row["text"])
            self.assertEqual(rf.reasons_for(probs, bool(row["fallback"]), row["text"], row["threshold"]), expected, row["text"])

    def test_single_review_without_text_skips_the_short_rule(self):
        probs = dict(zip(LABELS, TABLE["ngan"]))
        self.assertEqual(rf.reasons_for(probs, False, None), [])
        self.assertEqual(rf.reasons_for(probs, False, "ngan"), ["short"])

    def test_flag_never_changes_the_chosen_labels(self):
        out = frame(TABLE)
        for _, row in out.iterrows():
            labels, fallback = decide({k: row["prob_" + k] for k in LABELS}, .5)
            self.assertEqual([k for k in LABELS if row["pred_" + k]], labels)
            self.assertEqual(bool(row["fallback"]), fallback)

    def test_empty_frame_does_not_crash(self):
        empty = frame(TABLE).iloc[0:0]
        self.assertEqual(len(rf.add_columns(empty)), 0)
        self.assertEqual(analytics.review_summary(empty)["n"], 0)
        self.assertEqual(sum(d["n"] for d in analytics.departments(empty)), 0)


class ExportColumnTests(unittest.TestCase):
    def test_new_columns_are_in_the_result_and_readable(self):
        out = frame(TABLE)
        for column in ("bo_phan_lien_quan", "can_xem_lai", "ly_do_xem_lai"):
            self.assertIn(column, out.columns)
        row = out.loc[out["text"] == "fallback va sat nguong cung luc"].iloc[0]
        self.assertEqual(row["can_xem_lai"], 1)
        self.assertEqual(row["ly_do_xem_lai"], "Không chủ đề nào đạt ngưỡng | Có chủ đề sát ngưỡng")
        self.assertEqual(row["bo_phan_lien_quan"], "Chăm sóc khách hàng")
        clean = out.loc[out["text"] == "mot review rat ro rang khong mo ho"].iloc[0]
        self.assertEqual((clean["can_xem_lai"], clean["ly_do_xem_lai"]), (0, ""))
        multi = out.loc[out["text"] == "hai chu de giao hang chat luong"].iloc[0]
        self.assertEqual(multi["bo_phan_lien_quan"], "Vận chuyển | Sản phẩm & QC")

    def test_every_topic_has_a_department(self):
        self.assertEqual(set(DEPARTMENTS), set(LABELS))
        self.assertTrue(all(isinstance(v, str) and v for v in DEPARTMENTS.values()))

    def test_export_into_a_given_directory_overwrites_the_same_file(self):
        out = frame(TABLE)
        with tempfile.TemporaryDirectory() as tmp:
            first = Path(export_csv(out, tmp, "loc.csv"))
            second = Path(export_csv(out.iloc[:3], tmp, "loc.csv"))
            self.assertEqual(first, second)
            self.assertEqual(first.parent, Path(tmp))
            self.assertEqual(len(pd.read_csv(second)), 3)
            self.assertTrue(second.read_bytes().startswith(b"\xef\xbb\xbf"))


class DepartmentStatsTests(unittest.TestCase):
    def test_counts_reviews_not_labels(self):
        out = frame(["hai chu de giao hang chat luong", "mot review rat ro rang khong mo ho"])
        by_name = {d["name"]: d for d in analytics.departments(out)}
        self.assertEqual(by_name["Vận chuyển"]["n"], 2)        # cả hai review đều có giao_hang
        self.assertEqual(by_name["Sản phẩm & QC"]["n"], 1)
        self.assertEqual(by_name["Kinh doanh"]["n"], 0)
        self.assertAlmostEqual(by_name["Vận chuyển"]["pct"], 100)

    def test_many_topics_to_one_department_counts_each_review_once(self):
        out = frame(["hai chu de giao hang chat luong", "mot review rat ro rang khong mo ho"])
        mapping = dict(DEPARTMENTS, giao_hang="Vận hành", chat_luong="Vận hành")
        rows = analytics.departments(out, mapping)
        merged = next(d for d in rows if d["name"] == "Vận hành")
        self.assertEqual(merged["n"], 2)                        # không phải 3 (1+2) vì mỗi review chỉ tính một lần
        self.assertEqual(merged["topics"], ["Giao hàng", "Chất lượng"])
        self.assertEqual(len(rows), 4)

    def test_review_summary(self):
        out = frame(TABLE)
        s = analytics.review_summary(out)
        flags = rf.reason_flags(out)
        self.assertEqual(s["n"], int(flags.any(axis=1).sum()))
        self.assertEqual(s["reasons"], {k: int(flags[k].sum()) for k in rf.REASON_ORDER})
        self.assertAlmostEqual(s["pct"], s["n"] / len(out) * 100)
        self.assertEqual(analytics.summarize(out)["review"], s)


class FilterTests(unittest.TestCase):
    def setUp(self):
        self.view = rl.prepare(frame(TABLE))

    def test_helper_columns_are_prefixed_and_not_exported(self):
        out = frame(TABLE)
        self.assertFalse(any(c.startswith("_") for c in out.columns))
        for column in ("_flagged", "_nreasons", "_gap", "_flag_near"):
            self.assertIn(column, self.view.columns)

    def test_filter_needs_review(self):
        rows = rl.apply_filters(self.view, topic="review")
        flagged = set(rows["text"])
        self.assertIn("ngan", flagged)
        self.assertIn("diem sat duoi nguong bon muoi sau", flagged)
        self.assertNotIn("mot review rat ro rang khong mo ho", flagged)
        self.assertNotIn("diem dung bien duoi bon muoi lam", flagged)
        self.assertEqual(len(rows), int(self.view["_flagged"].sum()))

    def test_filter_department(self):
        rows = rl.apply_filters(self.view, dept="Chăm sóc khách hàng")
        self.assertTrue(all(rows["pred_cskh"].astype(bool)))
        self.assertEqual(len(rows), int(self.view["pred_cskh"].sum()))
        both = rl.apply_filters(self.view, topic="review", dept="Chăm sóc khách hàng")
        self.assertTrue(all(both["_flagged"]) and all(both["pred_cskh"].astype(bool)))
        self.assertEqual(len(rl.apply_filters(self.view, dept=rl.ALL)), len(self.view))
        with self.assertRaises(ValueError):
            rl.apply_filters(self.view, dept="Phòng không tồn tại")

    def test_review_first_sort_puts_most_doubtful_first(self):
        rows = rl.apply_filters(self.view, sort="review_first")
        flagged = list(rows["_flagged"])
        self.assertEqual(flagged, sorted(flagged, reverse=True))          # đã cờ lên trước, chưa cờ xuống sau
        self.assertEqual(rows.iloc[0]["text"], "fallback va sat nguong cung luc")  # 2 lý do, gần ngưỡng nhất
        flagged_rows = rows[rows["_flagged"]]
        keys = list(zip(-flagged_rows["_nreasons"], flagged_rows["_gap"]))
        self.assertEqual(keys, sorted(keys))
        self.assertEqual(len(rows), len(self.view))

    def test_new_options_exist(self):
        self.assertIn(("Cần xem lại", "review"), rl.TOPIC_OPTIONS)
        # 'Cần xem lại trước' không còn trên giao diện (lọc bằng ô Chủ đề / trạng thái) nhưng hàm lọc vẫn hỗ trợ
        self.assertNotIn("review_first", [v for _, v in rl.SORT_OPTIONS])
        self.assertEqual([v for _, v in rl.DEPT_OPTIONS][1:], rf.department_names())


class HtmlTests(unittest.TestCase):
    def setUp(self):
        self.out = frame(TABLE)
        self.view = rl.prepare(self.out)

    def test_table_marks_only_flagged_rows(self):
        flagged = review_table(rl.apply_filters(self.view, topic="review"))
        self.assertIn("Cần xem lại", flagged)
        self.assertIn("Có chủ đề sát ngưỡng", flagged)
        clean = self.view[self.view["text"] == "mot review rat ro rang khong mo ho"]
        html = review_table(clean)
        self.assertNotIn("Cần xem lại", html)
        self.assertIn('Bộ phận: <span class="lk-nb">Vận chuyển</span>', html)

    def test_wrapping_never_splits_a_reason_or_department_name(self):
        """Mỗi lý do là một khối riêng, mỗi bộ phận là một cụm không xuống dòng; không còn dấu '·' nối giữa các lý do."""
        from app.components import _flag_line
        line = _flag_line(["fallback", "near"])
        self.assertEqual(line.count('class="lk-flag-why"'), 2)
        self.assertNotIn("Cần xem lại</b> ·", line)
        self.assertNotIn("ngưỡng · ", line)
        multi = self.view[self.view["text"].str.contains("multi")]
        html = review_table(multi)
        if 'class="lk-dept"' in html:
            import re as _re
            for block in _re.findall(r'<div class="lk-dept">(.*?)</div>', html):
                spans = _re.findall(r'<span class="lk-nb">(.*?)</span>', block)
                self.assertGreaterEqual(len(spans), 1)
                self.assertTrue(all(not sp.startswith(",") for sp in spans))
                self.assertFalse(spans[-1].endswith(","))       # dấu phẩy chỉ nằm giữa các bộ phận
        css = (Path(__file__).resolve().parents[1] / "app" / "styles.css").read_text(encoding="utf-8").replace(" ", "")
        self.assertIn(".lk-nb{white-space:nowrap;color:inherit!important}", css)
        self.assertIn(".lk-flag-why{display:block;text-wrap:balance;color:inherit!important}", css)
        self.assertIn(".lk-group{display:block;font-weight:600;overflow-wrap:break-word;text-wrap:balance}", css)

    def test_department_names_are_escaped(self):
        html = review_table(self.view[self.view["text"] == "hai chu de giao hang chat luong"])
        self.assertIn("Sản phẩm &amp; QC", html)
        self.assertNotIn("Sản phẩm & QC", html)

    def test_overview_has_the_new_cards_and_kpi(self):
        meta = {"file": "f.csv", "model": "m", "threshold": .5, "is_mock": False, "when": "now"}
        from app.csv_handler import ImportStats
        html = overview(ImportStats(len(self.out), 0, 0, len(self.out), "n"), analytics.summarize(self.out), meta)
        for text in ("Bộ phận cần xử lý", "Review cần xem lại", "Cần xem lại", "Không chủ đề nào đạt ngưỡng",
                     "Có chủ đề sát ngưỡng", "Review rất ngắn", "giả định của nhóm"):
            self.assertIn(text, html)
        self.assertIn("Sản phẩm &amp; QC", html)
        self.assertNotIn("Dùng fallback (quy tắc 6.4)", html)


if __name__ == "__main__":
    unittest.main()
