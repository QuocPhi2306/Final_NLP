"""Bước chuẩn hóa dữ liệu nhập: đọc nhiều định dạng, nhận cột, chuẩn hóa giá trị, xem trước."""
import json
import tempfile
import unittest
from pathlib import Path

import pandas as pd

from app import components as ui
from app.constants import MAX_ROWS, UNKNOWN
from app.csv_handler import load_csv, prepare_import
from app.importer import (ALIASES, FIELDS, detect_mapping, normalize_category, normalize_frame, normalize_name,
                          normalize_source, parse_rating, read_table, source_from_name)

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "fixtures" / "import_samples"
LONG = "Giao hàng nhanh và đóng gói cẩn thận sản phẩm dùng rất tốt"


def write(tmp, name, text=None, data=None, encoding="utf-8"):
    path = Path(tmp) / name
    if data is not None:
        path.write_bytes(data)
    else:
        path.write_text(text, encoding=encoding)
    return path


class NameTests(unittest.TestCase):
    def test_normalize_name_ignores_accents_case_and_separators(self):
        for variant in ("Mã đánh giá", "ma_danh_gia", "MaDanhGia", "MÃ-ĐÁNH GIÁ", " ma danh gia "):
            self.assertEqual(normalize_name(variant), "ma_danh_gia", variant)
        self.assertEqual(normalize_name("reviewContent"), "review_content")
        self.assertEqual(normalize_name("Nội dung đánh giá"), "noi_dung_danh_gia")

    def test_every_alias_is_already_normalized_and_unique_across_fields(self):
        seen = {}
        for field, names in ALIASES.items():
            for name in names:
                self.assertEqual(normalize_name(name), name, name)
                self.assertNotIn(name, seen, f"{name} xuất hiện ở {seen.get(name)} và {field}")
                seen[name] = field
        self.assertEqual(set(ALIASES), set(FIELDS))


class ValueTests(unittest.TestCase):
    def test_parse_rating_accepts_common_spellings(self):
        for raw, want in (("5", 5.0), ("5.0", 5.0), ("4,5", 4.5), ("5 sao", 5.0), ("4/5", 4.0), ("3 stars", 3.0),
                          ("★★★★☆", 4.0), (" 2 ", 2.0), ("0", 0.0)):
            self.assertEqual(parse_rating(raw), want, raw)
        for bad in ("", "abc", "6", "-1", "10/10", "năm sao", "★★★★★★"):
            self.assertIsNone(parse_rating(bad), bad)

    def test_normalize_source_maps_marketplace_spellings(self):
        for raw in ("shopee", "Shopee VN", "SHOPEE", "shopee_vn", "Shopee.vn"):
            self.assertEqual(normalize_source(raw), "Shopee", raw)
        self.assertEqual(normalize_source("lazada.vn"), "Lazada")
        self.assertEqual(normalize_source("TIKI"), "Tiki")
        for raw in ("TikTok", "tiktok_shop", "TikTok Shop VN", "tiktokshop.vn"):
            self.assertEqual(normalize_source(raw), "TikTok Shop", raw)
        self.assertEqual(normalize_source("GrabMart"), "grabmart")      # sàn ngoài danh sách giữ như bản trước

    def test_normalize_category_is_accent_insensitive_for_project_groups(self):
        self.assertEqual(normalize_category("binh giu nhiet"), "Bình giữ nhiệt")
        self.assertEqual(normalize_category("  Air fryer "), "Air Fryer")
        self.assertEqual(normalize_category("Shopee - Nồi lẩu đa năng"), "Shopee - Nồi lẩu đa năng")


class ReadTests(unittest.TestCase):
    def test_csv_semicolon_and_bom_and_vietnamese_headers(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = write(tmp, "a.csv", f"Mã đánh giá;Nội dung đánh giá;Số sao\nA1;{LONG};5 sao\nA2;{LONG} 2;4,5\n", encoding="utf-8-sig")
            result = prepare_import(p)
        self.assertEqual(result.mapping, {"text": "Nội dung đánh giá", "rating": "Số sao", "review_id": "Mã đánh giá"})
        self.assertEqual(list(result.df["rating"]), ["5", "4.5"])
        self.assertIn("review_id", result.df.columns)
        self.assertTrue(any("chấm phẩy" in n for n in result.stats.notes))

    def test_json_wrapper_keys_and_label_studio(self):
        with tempfile.TemporaryDirectory() as tmp:
            wrapped = write(tmp, "w.json", json.dumps({"reviews": [{"content": LONG, "stars": 5}, {"content": LONG + "!", "stars": 1}]}))
            r = prepare_import(wrapped)
            self.assertEqual(r.mapping["text"], "content")
            self.assertEqual(r.mapping["rating"], "stars")
            self.assertTrue(any('"reviews"' in n for n in r.stats.notes))
            tasks = [{"id": i, "annotations": [], "data": {"id": f"r{i}", "text": LONG + str(i), "rating": 3, "product": "P"}} for i in range(1, 4)]
            ls = prepare_import(write(tmp, "ls.json", json.dumps(tasks)))
            self.assertEqual(ls.mapping["review_id"], "id")
            self.assertEqual(list(ls.df["review_id"]), ["r1", "r2", "r3"])         # lấy id của review, không phải id của task
            self.assertEqual(ls.mapping["product"], "product")
            self.assertTrue(any("Label Studio" in n for n in ls.stats.notes))

    def test_jsonl_skips_blank_lines_and_flattens_nested_and_lists(self):
        with tempfile.TemporaryDirectory() as tmp:
            lines = [json.dumps({"review": {"body": LONG}, "topics": ["a", "b"], "rating": 4}), "", json.dumps({"review": {"body": LONG + "2"}, "rating": 2})]
            r = prepare_import(write(tmp, "x.jsonl", "\n".join(lines)))
            self.assertEqual(r.table.kind, "JSONL")
            self.assertEqual(r.stats.total, 2)
            self.assertEqual(r.mapping["text"], "review.body")
            self.assertEqual(r.df["topics"].iloc[0], "a | b")

    def test_bad_inputs_have_clear_vietnamese_errors(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, "Chỉ hỗ trợ"):
                read_table(write(tmp, "a.txt", "x"))
            with self.assertRaisesRegex(ValueError, "Dòng 2"):
                read_table(write(tmp, "b.jsonl", '{"text": "a"}\nkhông phải json\n'))
            with self.assertRaisesRegex(ValueError, "JSON không hợp lệ"):
                read_table(write(tmp, "c.json", "{oops"))
            with self.assertRaisesRegex(ValueError, "danh sách review"):
                read_table(write(tmp, "d.json", json.dumps({"foo": 1})))
            with self.assertRaisesRegex(ValueError, "UTF-8"):
                read_table(write(tmp, "e.csv", data="text\nxin ch\xe0o\n".encode("cp1252")))
            with self.assertRaisesRegex(ValueError, "không có review"):
                read_table(write(tmp, "f.json", "[]"))
            with self.assertRaisesRegex(ValueError, "Không tìm thấy file"):
                read_table(Path(tmp) / "missing.csv")
            big = pd.DataFrame({"text": [f"review số {i} " + LONG for i in range(MAX_ROWS + 1)]})
            big_path = Path(tmp) / "big.csv"
            big.to_csv(big_path, index=False)
            with self.assertRaisesRegex(ValueError, "tối đa 5,000|tối đa 5.000"):
                read_table(big_path)

    def test_xlsx_uses_first_sheet_with_data_and_keeps_vietnamese_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "a.xlsx"
            with pd.ExcelWriter(p) as writer:
                pd.DataFrame().to_excel(writer, sheet_name="Trống", index=False)
                pd.DataFrame({"Nội dung": [LONG, LONG + "2"], "Điểm": [5, 3.5], "Nhóm sản phẩm": ["Nồi chảo", "binh giu nhiet"]}).to_excel(
                    writer, sheet_name="Dữ liệu", index=False)
            r = prepare_import(p)
        self.assertEqual(r.mapping, {"text": "Nội dung", "rating": "Điểm", "category": "Nhóm sản phẩm"})
        self.assertEqual(list(r.df["category"]), ["Nồi chảo", "Bình giữ nhiệt"])
        self.assertEqual(list(r.df["rating"]), ["5", "3.5"])
        self.assertTrue(any('"Dữ liệu"' in n for n in r.stats.notes))

    def test_sample_files_all_normalize(self):
        expect = {"tiki_label_studio.json": ("Tiki", True), "shopee_tieu_de_tieng_viet.csv": ("Shopee", True),
                  "lazada_xlsx_khong_co_nguon.xlsx": (UNKNOWN, True), "shopee_crawl.jsonl": ("Shopee", True), "ten_cot_la.csv": (UNKNOWN, True)}
        for name, (source, has_rating) in expect.items():
            r = prepare_import(SAMPLES / name)
            self.assertGreater(r.stats.kept, 10, name)
            self.assertEqual(set(r.df["source"]), {source}, name)
            self.assertEqual("rating" in r.df and r.df["rating"].ne("").any(), has_rating, name)


class DetectTests(unittest.TestCase):
    def table(self, columns, rows):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "t.csv"
            pd.DataFrame(rows, columns=columns).to_csv(p, index=False, encoding="utf-8-sig")
            return read_table(p)

    def test_unusual_header_guesses_text_by_content_and_flags_it(self):
        t = self.table(["stt", "phan_hoi_khach_hang", "diem"], [[i, LONG + str(i), 5] for i in range(6)])
        d = detect_mapping(t)
        self.assertEqual(d.mapping["text"], "phan_hoi_khach_hang")
        self.assertEqual(d.how["text"], "content")
        self.assertEqual(d.mapping["rating"], "diem")

    def test_short_values_are_not_guessed_as_review_text(self):
        t = self.table(["a", "b"], [["x", "y"], ["z", "w"]])
        self.assertNotIn("text", detect_mapping(t).mapping)

    def test_one_column_is_never_used_for_two_fields(self):
        t = self.table(["id", "review_id", "text"], [["1", "r1", LONG]])
        m = detect_mapping(t).mapping
        self.assertEqual(m["review_id"], "review_id")          # tên chính xác hơn được ưu tiên
        self.assertEqual(len(set(m.values())), len(m))


class NormalizeFrameTests(unittest.TestCase):
    def raw(self, **cols):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "t.csv"
            pd.DataFrame(cols).to_csv(p, index=False, encoding="utf-8-sig")
            return read_table(p)

    def test_default_source_fills_only_blank_cells(self):
        t = self.raw(text=[LONG, LONG + "2", LONG + "3"], source=["", "tiki", ""])
        df, report = normalize_frame(t, {"text": "text", "source": "source"}, "Lazada")
        self.assertEqual(list(df["source"]), ["Lazada", "Tiki", "Lazada"])
        self.assertEqual(report["source_filled"], 2)
        df2, _ = normalize_frame(t, {"text": "text", "source": "source"}, "")
        self.assertEqual(list(df2["source"]), [UNKNOWN, "Tiki", UNKNOWN])

    def test_missing_source_column_uses_default_for_every_row(self):
        t = self.raw(text=[LONG, LONG + "2"])
        df, report = normalize_frame(t, {"text": "text"}, "Shopee")
        self.assertEqual(list(df["source"]), ["Shopee", "Shopee"])
        self.assertIn("source", report["missing"])

    def test_unmapped_column_with_a_field_name_is_kept_with_suffix(self):
        t = self.raw(content=[LONG], text=["ghi chú khác"])
        df, _ = normalize_frame(t, {"text": "content"})
        self.assertEqual(df["text"].iloc[0], LONG)
        self.assertEqual(df["text_goc"].iloc[0], "ghi chú khác")

    def test_same_column_cannot_feed_two_fields(self):
        t = self.raw(text=[LONG])
        with self.assertRaisesRegex(ValueError, "một trường"):
            normalize_frame(t, {"text": "text", "review_id": "text"})

    def test_missing_text_mapping_message_mentions_text_column(self):
        t = self.raw(a=["x"])
        with self.assertRaisesRegex(ValueError, "cột text"):
            normalize_frame(t, {})

    def test_bad_ratings_are_counted_and_blanked(self):
        t = self.raw(text=[LONG, LONG + "2", LONG + "3"], rating=["5 sao", "tốt", "9"])
        df, report = normalize_frame(t, {"text": "text", "rating": "rating"})
        self.assertEqual(list(df["rating"]), ["5", "", ""])
        self.assertEqual(report["rating_bad"], 2)


class PrepareImportTests(unittest.TestCase):
    def test_manual_mapping_overrides_detection_and_is_marked_manual(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = write(tmp, "a.csv", f"text,noi_dung_khac,star\nngắn,{LONG},5\nngắn 2,{LONG}2,4\n")
            auto = prepare_import(p)
            self.assertEqual(auto.mapping["text"], "text")
            manual = prepare_import(p, {"text": "noi_dung_khac", "rating": "star"})
            self.assertEqual(manual.how["text"], "manual")
            self.assertTrue(manual.df["text"].iloc[0].startswith("Giao hàng"))
            self.assertEqual(manual.df["text_goc"].iloc[0], "ngắn")

    def test_dedupe_uses_review_id_with_source_and_reports_notes(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = write(tmp, "a.csv", f"id,text,platform,rating\n1,{LONG},shopee,5\n1,{LONG},Shopee VN,5\n1,{LONG},lazada,x\n2,   ,tiki,4\n")
            r = prepare_import(p)
        self.assertEqual((r.stats.total, r.stats.empty, r.stats.duplicate, r.stats.kept), (4, 1, 1, 2))
        self.assertTrue(any("số sao không đọc được" in n for n in r.stats.notes))

    def test_default_source_note_and_backward_compatible_load_csv(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = write(tmp, "a.csv", f"text\n{LONG}\n{LONG}2\n")
            df, stats = load_csv(p, default_source="Lazada")
            self.assertEqual(set(df["source"]), {"Lazada"})
            self.assertTrue(any("không có nguồn, đã điền" in n and "Lazada" in n for n in stats.notes), stats.notes)
            df2, stats2 = load_csv(p)
            self.assertEqual(set(df2["source"]), {UNKNOWN})
            self.assertEqual(stats2.notes, ())


class NoteWordingTests(unittest.TestCase):
    """Dấu phẩy trong câu ghi chú phải còn nguyên; chỉ dấu phẩy ngăn nghìn của con số mới đổi thành dấu chấm."""

    def test_notes_keep_commas_and_use_vietnamese_thousands_separator(self):
        with tempfile.TemporaryDirectory() as tmp:
            rows = "\n".join(f"{LONG} số {i},{'x' if i % 2 else 5}" for i in range(1, 1301))
            p = write(tmp, "a.csv", "text,rating\n" + rows)
            r = prepare_import(p, default_source="Shopee")
        notes = " | ".join(r.stats.notes)
        self.assertIn("1.300 dòng không có nguồn, đã điền", notes)
        self.assertIn("650 dòng có số sao không đọc được (cần số từ 0 đến 5), phần số sao", notes)
        self.assertNotIn("nguồn. đã", notes)
        self.assertNotIn("5). phần", notes)


class SourceFromNameTests(unittest.TestCase):
    def test_source_is_read_from_file_name_only_when_unambiguous(self):
        for name, want in (("lazada_800_labelstudio.json", "Lazada"), ("Shopee Reviews 2025.csv", "Shopee"),
                           ("/tmp/gradio/ab12/TIKI_du_lieu.xlsx", "Tiki"), ("tiktok_shop_export.csv", "TikTok Shop"), ("shopee.lazada.csv", ""),
                           ("reviews.csv", ""), ("", ""), (None, "")):
            self.assertEqual(source_from_name(name), want, name)

    def test_file_name_fills_missing_source_but_never_overrides_a_source_column(self):
        with tempfile.TemporaryDirectory() as tmp:
            no_col = write(tmp, "lazada_export.csv", f"text\n{LONG}\n{LONG}2\n")
            r = prepare_import(no_col, infer_source=True)
            self.assertEqual(set(r.df["source"]), {"Lazada"})
            self.assertTrue(any('đã điền "Lazada" theo tên file' in n for n in r.stats.notes), r.stats.notes)
            self.assertEqual(set(prepare_import(no_col).df["source"]), {UNKNOWN})        # không bật thì không đoán
            with_col = write(tmp, "lazada_mixed.csv", f"text,source\n{LONG},tiki\n{LONG}2,\n")
            r2 = prepare_import(with_col, infer_source=True)
            self.assertEqual(list(r2.df["source"]), ["Tiki", "Lazada"])             # cột nguồn thắng; chỉ ô trống mới điền
            self.assertEqual(set(prepare_import(write(tmp, "x.csv", f"text\n{LONG}\n"), infer_source=True).df["source"]), {UNKNOWN})

    def test_missing_text_error_lists_the_columns_found(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, r"cột text\). Các cột trong file: a, b\. .*tải lại"):
                prepare_import(write(tmp, "a.csv", "a,b\nx,y\nz,w\n"))


class PlatformTilesTests(unittest.TestCase):
    def test_four_tiles_in_fixed_order_with_never_imported_status(self):
        choices = ui.platform_choices()
        self.assertEqual([value for _, value in choices], ["Shopee", "TikTok Shop", "Lazada", "Tiki"])
        for label, value in choices:
            self.assertEqual(label, f"{value}\nLần nhập gần nhất: Chưa có")

    def test_tile_status_shows_last_import_time_and_review_count(self):
        history = {"Tiki": {"n": 1234, "when": "15:31 21/12"}}
        labels = dict((value, label) for label, value in ui.platform_choices(history))
        self.assertEqual(labels["Tiki"], "Tiki\nLần nhập gần nhất: 15:31 21/12 · 1.234 review")
        self.assertIn("Chưa có", labels["Shopee"])

    def test_record_imports_counts_known_platforms_and_keeps_older_history(self):
        from app.csv_handler import record_imports
        df = pd.DataFrame({"source": ["Tiki", "Tiki", "Shopee", UNKNOWN, "grabmart"]})
        old = {"Lazada": {"n": 9, "when": "10:00 20/12"}}
        new = record_imports(old, df, "16:00 21/12")
        self.assertEqual(new["Tiki"], {"n": 2, "when": "16:00 21/12"})
        self.assertEqual(new["Shopee"], {"n": 1, "when": "16:00 21/12"})
        self.assertEqual(new["Lazada"], old["Lazada"])                # lần nhập cũ của sàn khác không bị mất
        self.assertNotIn("TikTok Shop", new)
        self.assertNotIn(UNKNOWN, new)
        self.assertEqual(old, {"Lazada": {"n": 9, "when": "10:00 20/12"}})   # không sửa history cũ

    def test_logo_css_only_for_platforms_with_a_logo_file_and_never_draws_one(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(ui.platform_logo_css(tmp), "")                              # chưa có file: không có CSS logo
            folder = Path(tmp) / "platforms"
            folder.mkdir()
            (folder / "lazada.png").write_bytes(b"\x89PNG\r\n\x1a\n" + b"0" * 20)
            (folder / "tiki.svg").write_text("<svg xmlns='http://www.w3.org/2000/svg'/>", encoding="utf-8")
            (folder / "shopee.png").write_bytes(b"0" * (300 * 1024))                     # quá 256 KB: bỏ qua
            (folder / "tiktok.webp").write_bytes(b"RIFF" + b"0" * 20)
            css = ui.platform_logo_css(tmp)
        self.assertIn("label:nth-of-type(3)::before", css)                               # Lazada là ô thứ 3
        self.assertIn("label:nth-of-type(4)::before", css)                               # Tiki là ô thứ 4
        self.assertIn("label:nth-of-type(2)::before", css)                               # TikTok Shop là ô thứ 2
        self.assertNotIn("nth-of-type(1)", css)                                          # Shopee: file quá lớn nên bỏ qua
        self.assertIn("data:image/png;base64,", css)
        self.assertIn("data:image/svg+xml;base64,", css)
        self.assertIn("data:image/webp;base64,", css)
        for i in (2, 3, 4):                                                              # ô nào có logo thì không in lại tên sàn
            self.assertIn(f"nth-of-type({i}) > span::first-line", css)
        self.assertNotIn("nth-of-type(1) > span::first-line", css)                       # Shopee không có file: vẫn hiện tên dạng chữ

    def imported(self, rows, name="a.csv", **kw):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / name
            pd.DataFrame(rows).to_csv(p, index=False, encoding="utf-8-sig")
            return prepare_import(p, **kw)

    def summary(self, imported):
        meta = {"file": "<b>f</b>.csv", "model": "TF-IDF + LR", "threshold": .5, "when": "15:00 21/12/2026"}
        return ui.import_summary(imported.stats, meta, imported)

    def test_summary_shows_matched_columns_and_escapes_html(self):
        r = self.imported([{"noi_dung": "<script>alert(1)</script> " + LONG, "so_sao": 5, "san": "shopee"}])
        html = self.summary(r)
        for bad in ("<script>", "<b>f</b>"):
            self.assertNotIn(bad, html)
        self.assertIn("App đã tự nhận cột", html)
        for label, column in (("Nội dung review", "noi_dung"), ("Số sao", "so_sao"), ("Nguồn (sàn)", "san")):
            self.assertIn(f'<span class="lk-chip">{label}<i>←</i><code>{column}</code></span>', html)
        self.assertIn("Xem tổng quan", html)

    def test_summary_warns_for_missing_optional_columns(self):
        html = self.summary(self.imported([{"text": LONG}]))
        self.assertIn("Không có nhóm sản phẩm", html)
        self.assertIn("Không có nguồn (sàn)", html)
        self.assertIn("Không có số sao", html)
        self.assertIn("sub warn", html)
        self.assertNotIn("Không có nguồn (sàn)", self.summary(self.imported([{"text": LONG}], "lazada_x.csv", infer_source=True)))

    def test_summary_notes_non_project_category_values(self):
        r = self.imported([{"text": LONG, "category": "Shopee - Ấm đun nước siêu tốc"}, {"text": LONG + "2", "category": "Bình giữ nhiệt"}])
        html = self.summary(r)
        self.assertIn("không thuộc 10 nhóm chuẩn", html)
        self.assertIn("Ấm đun nước siêu tốc", html)

    def test_summary_without_import_details_still_renders_and_error_is_escaped(self):
        from app.csv_handler import ImportStats
        html = ui.import_summary(ImportStats(4, 0, 0, 4, "n", ("ghi chú",)), {"file": "a", "model": "m", "threshold": .5, "when": "t"})
        self.assertIn("ghi chú", html)
        self.assertNotIn("lk-matched", html)
        self.assertNotIn("<x>", ui.import_error("Lỗi <x>"))
        self.assertFalse(hasattr(ui, "import_idle"))           # trước khi nạp không có thẻ "Chưa có dữ liệu"; thẻ xanh chỉ hiện sau khi nạp


if __name__ == "__main__":
    unittest.main()
