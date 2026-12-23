"""Kiểm thử v3.2: giao diện không còn nội dung "chế độ mock", chỗ gắn logo, và bảng màu trắng đen.

Chạy từ thư mục gốc:  py -m unittest discover -s tests -v
"""
import tempfile
import unittest
from pathlib import Path

import pandas as pd

from app import analytics, components as ui
from app.components import PAGES, brand_logo_uri, import_summary, overview, overview_empty, sidebar
from app.constants import COLORS, LABELS, ORDINAL, SEQ_RAMP
from app.csv_handler import ImportStats, predict_frame
from app.prediction import PredictionService, decide

ROOT = Path(__file__).resolve().parents[1]
MOCK_WORDS = ("MOCK", "Mock", "chế độ mock", "Chế độ mock", "phát triển giao diện", "KHÔNG PHẢI KẾT QUẢ")


class Scripted:
    def default_model(self):
        return "lr"

    def available_models(self):
        return ["lr"]

    def predict(self, texts, model="auto", threshold=.5):
        out = []
        for text in texts:
            scores = dict(zip(LABELS, [.9, .6, .1, .1, .1]))
            labels, fallback = decide(scores, threshold)
            out.append({"probs": scores, "labels": labels, "fallback": fallback, "clean": text, "seg": None})
        return out


def _l(hex_color):
    """Độ sáng OKLab của #rrggbb."""
    def lin(c):
        c /= 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(int(hex_color[i:i + 2], 16)) for i in (1, 3, 5))
    l = (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b) ** (1 / 3)
    m = (0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b) ** (1 / 3)
    s = (0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b) ** (1 / 3)
    return 0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s


class NoMockContentTests(unittest.TestCase):
    def setUp(self):
        self.mock = PredictionService(Scripted(), True)
        self.real = PredictionService(Scripted(), False)
        rows = [{"text": f"review so {i} co du bon tu", "source": "shopee", "category": "A"} for i in range(4)]
        self.out = predict_frame(pd.DataFrame(rows), self.mock, "auto", .5)
        self.meta = {"file": "f.csv", "model": "TF-IDF + LR (mock)", "threshold": .5, "is_mock": True, "when": "now"}
        self.stats = ImportStats(4, 0, 0, 4, "n")

    def assertNoMockNotice(self, html):
        for word in MOCK_WORDS:
            self.assertNotIn(word, html)

    def test_banner_function_is_gone(self):
        self.assertFalse(hasattr(ui, "mock_banner"))

    def test_sidebar_has_no_mock_block(self):
        html = sidebar(self.mock, "TF-IDF + LR (mock)", .5)
        self.assertNoMockNotice(html)
        self.assertNotIn("lk-mode", html)

    def test_real_mode_sidebar_still_names_the_model(self):
        html = sidebar(self.real, "PhoBERT", .5)
        self.assertIn("Mô hình nghiên cứu", html)
        self.assertIn("PhoBERT", html)

    def test_sidebar_lists_four_pages_without_single_review(self):
        html = sidebar(self.real, "PhoBERT", .5)
        self.assertEqual(html.count('data-page="'), 4)
        self.assertNotIn("Phân tích một review", html)
        order = [html.index(f'data-page="{key}"') for key in ("import", "compare", "overview", "reviews")]
        self.assertEqual(order, sorted(order))      # thứ tự thật trong HTML thanh bên, không chỉ trong hằng số PAGES

    def test_overview_and_import_summary_have_no_mock_notice(self):
        html = overview(self.stats, analytics.summarize(self.out), {**self.meta, "model": "TF-IDF + LR"})
        self.assertNoMockNotice(html)
        self.assertIn("TÓM TẮT DỮ LIỆU", html)
        self.assertNoMockNotice(import_summary(self.stats, {**self.meta, "model": "TF-IDF + LR"}))

    def test_data_trail_still_marks_mock_rows(self):
        # nhãn trên màn hình đã bỏ, nhưng file CSV vẫn ghi rõ dòng nào do mô hình mock tạo ra
        self.assertTrue((self.out["prediction_mode"] == "mock").all())
        real = predict_frame(pd.DataFrame([{"text": "mot hai ba bon nam", "source": "shopee", "category": "A"}]), self.real, "auto", .5)
        self.assertTrue((real["prediction_mode"] == "research").all())

    def test_mock_model_keeps_its_own_name(self):
        # UI chỉ bỏ các thông báo; tên mô hình mock vẫn do MODEL_NAMES quyết định và còn chữ (mock)
        from app.constants import MODEL_NAMES
        self.assertEqual(MODEL_NAMES["mock"], "TF-IDF + LR (mock)")
        self.assertEqual(self.mock.display("auto"), MODEL_NAMES["lr"])   # tên hiển thị tra từ MODEL_NAMES, không thêm bớt chữ


class LogoSlotTests(unittest.TestCase):
    def setUp(self):
        self.service = PredictionService(Scripted(), False)

    def test_no_logo_uses_the_generic_mark_and_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIsNone(brand_logo_uri(tmp))
            html = sidebar(self.service, "m", .5, assets_dir=tmp)
        self.assertNotIn("lk-brand-img", html)
        self.assertIn("Lock&amp;Lock", html)

    def test_svg_and_png_logos_are_embedded(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "logo.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"/>', encoding="utf-8")
            self.assertTrue(brand_logo_uri(tmp).startswith("data:image/svg+xml;base64,"))
            html = sidebar(self.service, "m", .5, assets_dir=tmp)
            self.assertIn('class="lk-brand-img"', html)
            self.assertIn('alt="Lock&amp;Lock"', html)
            self.assertIn("lk-brand-mark", html)          # biểu tượng dự phòng khi thanh bên thu gọn
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "logo.png").write_bytes(b"\x89PNG\r\n\x1a\n" + b"0" * 20)
            self.assertTrue(brand_logo_uri(tmp).startswith("data:image/png;base64,"))

    def test_oversized_or_unknown_files_are_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "logo.png").write_bytes(b"0" * (512 * 1024 + 1))
            Path(tmp, "logo.gif").write_bytes(b"GIF89a")
            Path(tmp, "logo.svg.txt").write_text("<svg/>", encoding="utf-8")
            self.assertIsNone(brand_logo_uri(tmp))

    def test_logo_supplied_by_the_team_is_embedded_in_the_real_sidebar(self):
        # app/assets/logo.png là file logo chính thức do nhóm cung cấp (không do mã tự vẽ); sidebar mặc định phải nhúng nó
        import base64
        uri = brand_logo_uri()
        self.assertIsNotNone(uri)
        self.assertTrue(uri.startswith("data:image/png;base64,"))
        raw = base64.b64decode(uri.split(",", 1)[1])
        self.assertEqual(raw[:8], b"\x89PNG\r\n\x1a\n")
        html = sidebar(self.service, "m", .5)
        self.assertIn('class="lk-brand-img"', html)
        self.assertIn(uri, html)


class PaletteTests(unittest.TestCase):
    def test_no_orange_or_warm_ink_left_in_css_or_code(self):
        # theme Gradio (app.py) cũng phải đổi: màu chữ cũ #1c1b19 từng làm biểu tượng và chữ trong ô đen mất hút
        files = {name: (ROOT / "app" / name).read_text(encoding="utf-8").lower() for name in ("styles.css", "components.py", "app.py")}
        for name, text in files.items():
            for color in ("#d9843c", "#b85a0b", "#a14a0a", "#fdf1e5", "#fde7d0", "#ecc397", "#1c1b19", "#f6f5f3", "lock_orange"):
                self.assertNotIn(color, text, f"{color} còn trong {name}")
        self.assertNotIn("lk-banner", files["styles.css"])

    def test_topic_colours_are_untouched(self):
        self.assertEqual(COLORS, {"giao_hang": "#257de0", "chat_luong": "#00b894", "gia_ca": "#f2a600",
                                  "dong_goi": "#6a4ce2", "cskh": "#ee7fac"})

    def test_heatmap_ramp_gets_darker_at_every_step(self):
        lightness = [_l(c) for c in SEQ_RAMP]
        self.assertEqual(len(SEQ_RAMP), 8)
        self.assertTrue(all(a - b >= 0.04 for a, b in zip(lightness, lightness[1:])), lightness)

    def test_structure_scale_is_ordinal_and_visible_on_white(self):
        lightness = [_l(c) for c in ORDINAL]
        self.assertTrue(all(a - b >= 0.06 for a, b in zip(lightness, lightness[1:])), lightness)
        white = 1.0
        r, g, b = (int(ORDINAL[0][i:i + 2], 16) / 255 for i in (1, 3, 5))
        lin = lambda c: c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
        y = 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)
        self.assertGreaterEqual((white + 0.05) / (y + 0.05), 2.0)


class ClassNameTests(unittest.TestCase):
    def test_rating_chart_wrapper_class_is_not_styled_by_another_component(self):
        # v3.1 từng đặt trùng tên lớp .lk-dots (chấm màu của thẻ bộ phận) với khung biểu đồ số sao, làm biểu đồ này bị xếp ngang và cắt chữ
        css = (ROOT / "app" / "styles.css").read_text(encoding="utf-8")
        code = (ROOT / "app" / "components.py").read_text(encoding="utf-8")
        self.assertNotIn(".lk-dots{", css.replace(" ", ""))
        self.assertEqual(code.count('class="lk-dots"'), 1)          # chỉ khung biểu đồ số sao
        self.assertIn('class="lk-dept-dots"', code)
        self.assertIn(".lk-dept-dots{", css.replace(" ", ""))


class LayoutRuleTests(unittest.TestCase):
    def setUp(self):
        self.css = (ROOT / "app" / "styles.css").read_text(encoding="utf-8").replace(" ", "")

    def test_app_has_four_pages_in_workflow_order_and_no_single_review_page(self):
        """Thanh bên theo luồng: Nhập dữ liệu, So sánh mô hình, Tổng quan, Danh sách review. Trang Phân tích một review đã gỡ."""
        self.assertEqual([key for key, _, _ in PAGES], ["import", "compare", "overview", "reviews"])
        self.assertNotIn("Thử một review", overview_empty())
        self.assertNotIn("single", self.css)
        app_py = (ROOT / "app" / "app.py").read_text(encoding="utf-8")
        self.assertNotIn("'single'", app_py)
        self.assertNotIn("lk-p-single", app_py)
        self.assertIn("['import', 'compare', 'overview', 'reviews']", app_py)

    def test_footer_text_is_centered(self):
        rule = self.css.split(".lk-foot{", 1)[1].split("}", 1)[0]
        self.assertIn("text-align:center", rule)

    def test_import_cards_are_stretched_to_equal_height(self):
        rule = self.css.split(".lk-import-grid{", 1)[1].split("}", 1)[0]
        self.assertIn("align-items:stretch", rule)
        self.assertNotIn("align-items:flex-start", rule)
        self.assertIn(".lk-help-col.lk-help{flex:1", self.css)       # khung Định dạng file lấp đầy cột phải
        # không đặt flex lên chính cột phải: sẽ ghi đè flex-basis của Gradio, hàng bị xuống dòng và hai khung xếp chồng
        self.assertNotIn(".lk-help-col{flex", self.css)
        self.assertNotIn(".lk-help-col,", self.css)
        # đã chọn file: vùng thả giữ khung nét đứt thay vì để khoảng trắng
        self.assertIn(".lk-drop:not(:has(>button)){", self.css)
        # dòng file đã chọn xếp giữa theo cột, có biểu tượng và cắt tên dài bằng dấu ba chấm
        self.assertIn(".lk-drop.file-preview-holder::before{", self.css)
        self.assertIn("td.filename.stem{", self.css)
        rule = self.css.split("td.filename.stem{", 1)[1].split("}", 1)[0]
        self.assertIn("text-overflow:ellipsis", rule)
        app_py = (ROOT / "app" / "app.py").read_text(encoding="utf-8")
        self.assertIn('elem_classes=["lk-help-col"]', app_py)
        self.assertIn('elem_classes=["lk-help-block"]', app_py)


class FilterOrderTests(unittest.TestCase):
    """Bộ phận là ô quan trọng nhất với người dùng từng phòng ban nên phải đứng đầu hàng lọc."""

    def test_department_filter_comes_first_then_sort_then_search_last(self):
        src = (ROOT / "app" / "app.py").read_text(encoding="utf-8")
        block = src.split('elem_classes=["lk-filters"]', 1)[1].split("list_html = gr.HTML", 1)[0]
        order = [block.index(name + " = gr.") for name in ("f_dept", "f_sort", "f_topic", "f_source", "f_cat", "q")]
        self.assertEqual(order, sorted(order), "thứ tự ô lọc phải là Bộ phận, Sắp xếp, Chủ đề, Nguồn, Nhóm, Tìm kiếm")

    def test_sort_control_is_labelled_and_defaults_to_lowest_rating_first(self):
        src = (ROOT / "app" / "app.py").read_text(encoding="utf-8")
        self.assertIn('label="Sắp xếp theo"', src)
        self.assertIn("value=rl.DEFAULT_SORT", src)
        self.assertNotIn('"review_first"', src)       # nút "Xem review cần xem lại" dùng sắp xếp mặc định mới
        css = (ROOT / "app" / "styles.css").read_text(encoding="utf-8").replace(" ", "")
        self.assertIn("grid-template-columns:minmax(0,1fr)minmax(0,1.3fr)minmax(0,1fr)", css)   # ô Sắp xếp theo (thứ 2) rộng hơn

    def test_search_spans_full_row_and_department_is_emphasised(self):
        css = (ROOT / "app" / "styles.css").read_text(encoding="utf-8").replace(" ", "")
        self.assertIn(".lk-filters>.form>.lk-search{grid-column:1/-1}", css)
        self.assertIn(".lk-dept-filter.wrap{border-color:var(--ink)", css)
        # ô đầu tiên (nay là Bộ phận) chỉ chiếm cả hàng ở màn hình hẹp: quy tắc phải nằm trong @media (dòng thụt lề)
        raw = (ROOT / "app" / "styles.css").read_text(encoding="utf-8").splitlines()
        hits = [ln for ln in raw if ".lk-filters > .form > :first-child{grid-column" in ln]
        self.assertTrue(hits)
        self.assertTrue(all(ln.startswith("  ") for ln in hits), "quy tắc :first-child không được nằm ở mức cơ bản")
        # điện thoại: Sắp xếp (ô 2) và Nhóm sản phẩm (ô 5) chiếm cả hàng để không bị cắt chữ và không để ô lẻ
        self.assertIn(".lk-filters>.form>:nth-child(2),.lk-filters>.form>:nth-child(5){grid-column:1/-1}", css)


if __name__ == "__main__":
    unittest.main()
