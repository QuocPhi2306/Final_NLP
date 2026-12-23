"""Entry point: python app/app.py --mock --data path/to/du_lieu_gan_nhan.csv."""
import argparse
import inspect
import logging
import tempfile
from datetime import datetime
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.constants import MODEL_NAMES, THRESHOLD, BATCH_SIZE
from app.prediction import load_service
from app.csv_handler import prepare_import, predict_frame, export_csv, record_imports
from app.importer import SUPPORTED
from app.analytics import summarize
from app import components as ui
from app import review_list as rl
from app import model_compare

LOG = logging.getLogger("locknlock")
SAMPLE_TEMPLATE = ROOT / "fixtures" / "sample_reviews.csv"
SAMPLE_DEMO = ROOT / "fixtures" / "demo_reviews.csv"
ALL_SOURCES = "Tất cả"

# Chuyển trang hoàn toàn ở trình duyệt: JS đặt data-page lên <body>, CSS hiện đúng trang.
# Cũng ép giao diện sáng (không theo chế độ tối của hệ điều hành) để màu chủ đề luôn đúng.
NAV_JS = """() => {
  document.body.classList.remove('dark'); document.documentElement.classList.remove('dark');
  if (window.__lkReady) return;
  window.__lkReady = true;
  const PAGES = ['import', 'compare', 'overview', 'reviews'];
  const mark = () => {
    const current = document.body.getAttribute('data-page');
    document.querySelectorAll('.lk-nav-item').forEach((b) => {
      if (b.dataset.page === current) b.setAttribute('aria-current', 'page'); else b.removeAttribute('aria-current');
    });
  };
  const go = (page) => {
    if (!PAGES.includes(page)) return;
    document.body.setAttribute('data-page', page);
    mark();
    window.scrollTo({ top: 0 });
    try { history.replaceState(null, '', '#' + page); } catch (err) { /* bỏ qua */ }
    if (page === 'compare') {   // file có nhãn và chưa so sánh: nút chạy đang hiện, tự bấm để nhân viên không phải bấm
      setTimeout(() => {
        const run = document.querySelector('#lk-cmp-run');
        if (run && run.offsetParent !== null && !run.disabled) run.click();
      }, 350);
    }
  };
  window.lkGo = go;
  document.addEventListener('click', (ev) => {
    const nav = ev.target.closest('button[data-page]');
    if (nav) { go(nav.dataset.page); return; }
    if (ev.target.closest('[data-action="collapse"]')) { document.body.toggleAttribute('data-collapsed'); return; }
    const clamp = ev.target.closest('.lk-clamp');
    if (clamp) clamp.classList.toggle('open');
  });
  document.addEventListener('keydown', (ev) => {
    const t = ev.target;
    if ((ev.key === 'Enter' || ev.key === ' ') && t.classList && t.classList.contains('lk-clamp')) {
      ev.preventDefault(); t.classList.toggle('open');
    }
  });
  const first = location.hash.slice(1);
  go(PAGES.includes(first) ? first : 'overview');
  [300, 1200, 3000].forEach((ms) => setTimeout(mark, ms));
}"""
GO_OVERVIEW_JS = "(flag) => { if (flag === 'ok' && window.lkGo) window.lkGo('overview'); }"
GO_REVIEWS_JS = "() => { if (window.lkGo) window.lkGo('reviews'); }"


def build(service, allow_threshold=False, batch_size=BATCH_SIZE):
    import gradio as gr

    selected = service.display("auto")
    choices = [("Tự động · " + selected, "auto")] + [
        (MODEL_NAMES.get(m, m), m) for m in service.available()
    ]

    # ------------------------------------------------------------ hiển thị
    def render_overview(state, source):
        if not state:
            return ui.overview_empty()
        out = state["out"]
        if source and source != ALL_SOURCES:
            part = out[out["source"] == source]
            summary = summarize(part) if len(part) else {"n": 0}
            return ui.overview(state["stats"], summary, state["meta"], source, len(out))
        return ui.overview(state["stats"], state["summary"], state["meta"], "", len(out))

    def export_filtered(state, rows):
        """Ghi toàn bộ các dòng đang lọc (không chỉ trang hiện tại) ra một file CSV riêng cho phiên này."""
        if rows.empty:
            return gr.update(value=None, interactive=False)
        clean = rows.loc[:, ~rows.columns.str.startswith("_")]
        return gr.update(value=export_csv(clean, state["tmp"], "locknlock_danh_sach_loc.csv"), interactive=True)

    def render_list(state, query, topic, source, category, dept, sort, size, page):
        off = gr.update(value=None, interactive=False)
        if not state:
            return (ui.reviews_empty(), ui.count_pill(0, 0, 0), ui.page_label(1, 1), 1,
                    gr.update(interactive=False), gr.update(interactive=False), off)
        try:
            rows = rl.apply_filters(state["view"], query, topic, source, category, sort, dept)
            total = len(rows)
            page, pages, start, end = rl.page_bounds(total, page, size or rl.PAGE_SIZES[0])
            table = ui.review_table(rows.iloc[start:end])
            export = export_filtered(state, rows)
        except Exception as exc:  # bộ lọc hỏng không được làm sập cả trang
            LOG.exception("Review list failed")
            return (ui.empty_state(f"Không thể hiển thị danh sách: {exc}", "error"), ui.count_pill(0, 0, 0),
                    ui.page_label(1, 1), 1, gr.update(interactive=False), gr.update(interactive=False), off)
        return (table, ui.count_pill(start, end, total), ui.page_label(page, pages), page,
                gr.update(interactive=page > 1), gr.update(interactive=page < pages), export)

    def on_filter(state, query, topic, source, category, dept, sort, size, _page):
        return render_list(state, query, topic, source, category, dept, sort, size, 1)

    def on_prev(state, query, topic, source, category, dept, sort, size, page):
        return render_list(state, query, topic, source, category, dept, sort, size, int(page) - 1)

    def on_next(state, query, topic, source, category, dept, sort, size, page):
        return render_list(state, query, topic, source, category, dept, sort, size, int(page) + 1)

    def on_flagged(state, source, size):
        """Từ Tổng quan nhảy sang danh sách đã lọc 'Cần xem lại' (giữ nguồn đang chọn), điểm đánh giá thấp lên trước."""
        pick = source if source and source != ALL_SOURCES else rl.ALL
        listing = render_list(state, "", "review", pick, rl.ALL, rl.ALL, rl.DEFAULT_SORT, size, 1)
        return (gr.update(value="review"), gr.update(value=pick), gr.update(value=rl.ALL), gr.update(value=rl.ALL),
                gr.update(value=rl.DEFAULT_SORT), gr.update(value=""), *listing)

    def on_source(state, source):
        return render_overview(state, source)

    # ------------------------------------------------------------ phân tích CSV
    keep = gr.update

    def analyze(path, label, model, threshold, old_state, old_page, old_history, size, progress, infer_source=False, pick=""):
        try:
            if not path:
                raise ValueError("Vui lòng chọn file review hoặc dùng dữ liệu mẫu.")
            imported = prepare_import(path, default_source=pick or "", infer_source=infer_source)
            df, stats = imported.df, imported.stats
            progress(0.05, desc="Đã kiểm tra dữ liệu")

            def report(done, total):
                progress(0.05 + .82 * done / total, desc=f"Phân loại {done:,}/{total:,} review")

            out = predict_frame(df, service, model, threshold, batch_size, report)
            progress(.92, desc="Tổng hợp kết quả")
            meta = {"file": label or Path(getattr(path, "name", path)).name,
                    "model": service.display(model), "choice": model, "threshold": float(threshold),
                    "is_mock": service.is_mock, "when": datetime.now().strftime("%H:%M %d/%m/%Y")}
            state = {"out": out, "view": rl.prepare(out), "stats": stats, "meta": meta,
                     "summary": summarize(out), "export": export_csv(out),
                     "tmp": tempfile.mkdtemp(prefix="locknlock_view_")}
            sources = rl.options(state["view"], "source")
            categories = rl.options(state["view"], "category")
            listing = render_list(state, "", rl.ALL, rl.ALL, rl.ALL, rl.ALL, rl.DEFAULT_SORT, size, 1)
            progress(1, desc="Hoàn tất")
            history = record_imports(old_history, imported.df, datetime.now().strftime("%H:%M %d/%m"))
            return (state, gr.update(value=ui.import_summary(stats, meta, imported), visible=True), render_overview(state, ALL_SOURCES),
                    gr.update(choices=[ALL_SOURCES] + sources, value=ALL_SOURCES, visible=len(sources) > 1),
                    gr.update(value=state["export"], interactive=True),
                    gr.update(interactive=state["summary"]["review"]["n"] > 0),
                    *listing,
                    gr.update(choices=[("Tất cả nguồn", rl.ALL)] + [(s, s) for s in sources], value=rl.ALL),
                    gr.update(choices=[("Tất cả nhóm", rl.ALL)] + [(c, c) for c in categories], value=rl.ALL),
                    gr.update(value=rl.ALL), gr.update(value=rl.ALL), gr.update(value=rl.DEFAULT_SORT),
                    gr.update(value=""), "ok", gr.update(choices=ui.platform_choices(history)), history)
        except Exception as exc:
            LOG.exception("CSV prediction failed")
            # 22 đầu ra: giữ nguyên mọi thứ trừ thẻ trạng thái; trang hiện tại (old_page) là đầu ra thứ 10, lịch sử nhập là đầu ra cuối
            return (old_state, gr.update(value=ui.import_error(str(exc)), visible=True), *[keep() for _ in range(4)],
                    keep(), keep(), keep(), old_page, keep(), keep(), keep(),
                    *[keep() for _ in range(6)], "", keep(), old_history)

    def run_sample(model, threshold, old_state, old_page, old_history, size, progress=gr.Progress()):
        return analyze(str(SAMPLE_DEMO), "Dữ liệu mẫu (demo_reviews.csv)", model, threshold,
                       old_state, old_page, old_history, size, progress)

    def noop(old_state, old_page, old_history, keep_flag=False):
        """Giữ nguyên toàn bộ kết quả hiện có (22 đầu ra của analysis_out; đầu ra thứ 10 là trang hiện tại, đầu ra cuối là lịch sử nhập).
        keep_flag=True giữ cả cờ chuyển trang: dùng khi bỏ qua một lần chạy lặp mà lần chạy thật vừa đặt cờ "ok"."""
        out = [keep() for _ in range(22)]
        out[0], out[9], out[21] = old_state, old_page, old_history
        if not keep_flag:
            out[19] = ""
        return tuple(out)

    def run_upload(path, model, threshold, old_state, old_page, old_history, size, pick, progress=gr.Progress()):
        """Tải file lên là chạy: tự nhận cột, chuẩn hóa, phân tích. Thiếu cột nguồn thì dùng sàn đã chọn, không có thì đoán sàn từ tên file."""
        if not path:
            return noop(old_state, old_page, old_history)
        return analyze(path, None, model, threshold, old_state, old_page, old_history, size, progress,
                       infer_source=True, pick=pick or "")

    def rerun(path, model, threshold, old_state, old_page, old_history, size, pick, progress=gr.Progress()):
        """Đổi mô hình hoặc ngưỡng: chạy lại đúng dữ liệu đang xem (dữ liệu mẫu hoặc file đã tải lên)."""
        meta = (old_state or {}).get("meta") or {}
        # Ô chọn của Gradio có thể phát sự kiện hai lần cho một lần chọn. Kết quả đang hiển thị đã đúng mô hình và ngưỡng này
        # thì không chạy lại (tránh tính hai lần, nhất là với PhoBERT, và tránh kéo người dùng về Tổng quan lần nữa).
        # So theo giá trị người dùng chọn ("auto" hay khóa mô hình), nên chọn lại một mục khác vẫn chạy lại như trước.
        # Giữ nguyên cờ chuyển trang: lượt bỏ qua này không được ghi đè cờ "ok" mà lượt chạy thật vừa đặt.
        if meta and meta.get("choice") == model and abs(float(meta.get("threshold", -1.0)) - float(threshold)) < 1e-9:
            return noop(old_state, old_page, old_history, keep_flag=True)
        shown = str(meta.get("file", ""))
        if shown.startswith("Dữ liệu mẫu"):
            return run_sample(model, threshold, old_state, old_page, old_history, size, progress)
        if path and old_state:
            return run_upload(path, model, threshold, old_state, old_page, old_history, size, pick, progress)
        return noop(old_state, old_page, old_history)

    # ------------------------------------------------------------ so sánh mô hình trên file đã nạp
    def compare_out(view):
        return view.html, gr.update(visible=view.can_run)

    def refresh_compare(state, store, threshold):
        return compare_out(model_compare.live_view(service, state, store, threshold))

    def run_compare(state, store, threshold, progress=gr.Progress()):
        """Chạy 4 mô hình trên tập test lấy từ file có nhãn. Nút chạy ẩn ngay khi bắt đầu để không chạy hai lần."""
        if not state:
            yield (*refresh_compare(state, store, threshold), store)
            return
        yield (model_compare.live_running(str(state["meta"].get("file", "")), len(service.available())), gr.update(visible=False), store)

        def report(done, total):
            progress(done / max(total, 1), desc=f"Chạy các mô hình {done:,}/{total:,} review")
        store = model_compare.run_compare(service, state, threshold, report)
        yield (*refresh_compare(state, store, threshold), store)

    # ------------------------------------------------------------ giao diện
    mono = gr.themes.Color(c50="#fafafa", c100="#f3f3f3", c200="#e5e5e5", c300="#d4d4d4", c400="#a3a3a3",
                           c500="#666666", c600="#404040", c700="#262626", c800="#171717", c900="#0a0a0a",
                           c950="#000000", name="lock_mono")
    theme = gr.themes.Base(
        primary_hue=mono, secondary_hue=mono, neutral_hue=gr.themes.colors.gray,
        font=[gr.themes.GoogleFont("Inter"), "Segoe UI", "system-ui", "sans-serif"],
        radius_size=gr.themes.sizes.radius_md,
    ).set(
        body_background_fill="#f6f6f6", body_text_color="#0a0a0a", body_text_color_subdued="#666666", block_info_text_color="#666666",
        block_background_fill="#ffffff", block_border_width="0px", block_shadow="none",
        block_label_background_fill="transparent", block_label_border_width="0px",
        block_label_text_color="#666666", block_label_text_weight="600", block_label_text_size="12px",
        block_title_text_color="#666666", block_title_text_weight="600", block_title_text_size="12px",
        input_background_fill="#ffffff", input_border_color="#e0e0e0", input_border_width="1px",
        input_border_color_focus="#0a0a0a", input_shadow="none", input_shadow_focus="none",
        button_primary_background_fill="#0a0a0a", button_primary_background_fill_hover="#333333",
        button_primary_text_color="#ffffff", button_primary_border_color="#0a0a0a",
        button_secondary_background_fill="#ffffff", button_secondary_text_color="#0a0a0a",
        button_secondary_border_color="#e0e0e0",
    )
    css = (ROOT / "app" / "styles.css").read_text(encoding="utf-8") + "\n" + ui.platform_logo_css()
    blocks_params = inspect.signature(gr.Blocks).parameters
    # Gradio 5 nhận theme/css/js ở Blocks; Gradio 6 chuyển các tham số này sang launch().
    styling = {"theme": theme, "css": css, "js": NAV_JS}
    blocks_style = {k: v for k, v in styling.items() if k in blocks_params}
    launch_style = {k: v for k, v in styling.items() if k not in blocks_style}
    favicon = next((p for ext in (".ico", ".png", ".svg") if (p := ROOT / "app" / "assets" / f"favicon{ext}").is_file()), None)
    if favicon is not None:   # biểu tượng tab trình duyệt: chỉ dùng khi nhóm đặt favicon.(ico|png|svg) vào app/assets
        launch_style["favicon_path"] = str(favicon)

    with gr.Blocks(title="Lock&Lock · Review Topic Explorer", **blocks_style) as demo:
        state = gr.State(None)
        page_no = gr.State(1)
        history = gr.State({})          # 'lần nhập gần nhất' của từng sàn trong phiên này
        cmp_store = gr.State(None)      # kết quả so sánh 4 mô hình trên file đã nạp (theo dữ liệu + ngưỡng)
        gr.HTML(ui.sidebar(service, selected, THRESHOLD), elem_classes=["lk-side-block"])
        with gr.Column(elem_id="lk-main"):
            # ---------------- Trang 1 · Tổng quan
            with gr.Column(elem_id="lk-p-overview", elem_classes=["lk-page"]):
                with gr.Row(elem_classes=["lk-head-row"]):
                    gr.HTML(ui.page_head("Tổng quan", "Tỉ lệ chủ đề trong bộ review đã phân tích."))
                    with gr.Row(elem_classes=["lk-head-actions"]):
                        source_radio = gr.Radio(choices=[ALL_SOURCES], value=ALL_SOURCES, show_label=False,
                                                container=False, visible=False, elem_classes=["lk-seg"])
                        flagged_btn = gr.Button("Xem review cần xem lại", interactive=False, size="sm",
                                                elem_classes=["lk-btn-outline"])
                        download = gr.DownloadButton("Tải CSV kết quả", value=None, interactive=False,
                                                     size="sm", elem_classes=["lk-btn-outline"])
                overview_html = gr.HTML(ui.overview_empty())

            # ---------------- Trang 2 · Danh sách review
            with gr.Column(elem_id="lk-p-reviews", elem_classes=["lk-page"]):
                with gr.Row(elem_classes=["lk-head-row"]):
                    gr.HTML(ui.page_head("Danh sách review", "Tìm kiếm, lọc và xem chủ đề dự đoán của từng review."))
                    with gr.Row(elem_classes=["lk-head-actions"]):
                        count_html = gr.HTML(ui.count_pill(0, 0, 0))
                        list_download = gr.DownloadButton("Tải danh sách đang lọc", value=None, interactive=False,
                                                          size="sm", elem_classes=["lk-btn-outline"])
                with gr.Column(elem_classes=["lk-filter-card"]):
                    # Thứ tự ô lọc theo mức quan trọng với từng bộ phận: Bộ phận và Sắp xếp trước, tìm kiếm chữ ở hàng dưới
                    with gr.Row(elem_classes=["lk-filters"]):
                        f_dept = gr.Dropdown(choices=rl.DEPT_OPTIONS, value=rl.ALL, label="Bộ phận", filterable=False,
                                             elem_classes=["lk-dept-filter"])
                        f_sort = gr.Dropdown(choices=rl.SORT_OPTIONS, value=rl.DEFAULT_SORT, label="Sắp xếp theo", filterable=False)
                        f_topic = gr.Dropdown(choices=rl.TOPIC_OPTIONS, value=rl.ALL, label="Chủ đề / trạng thái", filterable=False)
                        f_source = gr.Dropdown(choices=[("Tất cả nguồn", rl.ALL)], value=rl.ALL, label="Nguồn", filterable=False)
                        f_cat = gr.Dropdown(choices=[("Tất cả nhóm", rl.ALL)], value=rl.ALL,
                                            label="Nhóm sản phẩm", filterable=False)
                        q = gr.Textbox(label="Tìm kiếm", placeholder="Tìm theo nội dung review",
                                       lines=1, max_lines=1, elem_classes=["lk-search"])
                list_html = gr.HTML(ui.reviews_empty())
                with gr.Row(elem_classes=["lk-pager"]):
                    prev_btn = gr.Button("‹ Trước", interactive=False, size="sm", elem_classes=["lk-btn-outline"])
                    page_html = gr.HTML(ui.page_label(1, 1))
                    next_btn = gr.Button("Sau ›", interactive=False, size="sm", elem_classes=["lk-btn-outline"])
                    f_size = gr.Dropdown(choices=[(f"{n} dòng / trang", n) for n in rl.PAGE_SIZES], value=rl.PAGE_SIZES[0],
                                         show_label=False, container=False, filterable=False, elem_classes=["lk-size"])

            # ---------------- Trang 3 · Nhập dữ liệu
            with gr.Column(elem_id="lk-p-import", elem_classes=["lk-page"]):
                gr.HTML(ui.page_head("Nhập dữ liệu", "Tải file xuất từ sàn lên, app tự chuẩn hóa và phân tích rồi mở trang Tổng quan."))
                status = gr.HTML("", visible=False)       # thẻ kết quả (xanh) chỉ hiện sau khi đã nạp xong hoặc khi có lỗi
                with gr.Row(elem_classes=["lk-plat-row"]):
                    gr.HTML(ui.platform_head())
                    clear_pick = gr.Button("Bỏ chọn sàn", size="sm", visible=False, elem_classes=["lk-btn-outline", "lk-plat-clear"])
                platform = gr.Radio(choices=ui.platform_choices(), value=None, show_label=False, container=False,
                                    elem_classes=["lk-platforms"])
                with gr.Row(equal_height=False, elem_classes=["lk-import-grid"]):
                    with gr.Column(scale=7, min_width=320, elem_classes=["lk-panel"]):
                        upload = gr.File(label="File review", show_label=False, file_types=list(SUPPORTED), type="filepath",
                                         elem_classes=["lk-drop"])
                        with gr.Row(elem_classes=["lk-settings"]):
                            csv_model = gr.Dropdown(choices=choices, value="auto", label="Mô hình", filterable=False,
                                                    info="Tự động là mô hình tốt nhất.")
                            csv_threshold = gr.Slider(0.0, 1.0, value=THRESHOLD, step=.05, interactive=allow_threshold,
                                                      elem_classes=[] if allow_threshold else ["lk-locked"],
                                                      label="Ngưỡng quyết định",
                                                      info="Ngưỡng 0,50 là cấu hình nghiên cứu." if not allow_threshold
                                                      else "Chế độ thử nghiệm ngưỡng đang bật. Thả thanh trượt để chạy lại.")
                        with gr.Row(elem_classes=["lk-sample-row"]):
                            sample_btn = gr.Button("Dùng dữ liệu mẫu", size="sm", elem_classes=["lk-btn-outline"])
                            gr.DownloadButton("Tải CSV mẫu", value=str(SAMPLE_TEMPLATE), size="sm",
                                              elem_classes=["lk-btn-outline"])
                    with gr.Column(scale=5, min_width=300, elem_classes=["lk-help-col"]):
                        gr.HTML(ui.import_help(), elem_classes=["lk-help-block"])

            # ---------------- Trang 4 · So sánh mô hình
            # Thẻ "Trên file bạn vừa nạp" đổi theo dữ liệu; phần kết quả chính thức của nhóm là số liệu tĩnh, dựng một lần.
            with gr.Column(elem_id="lk-p-compare", elem_classes=["lk-page"]):
                gr.HTML(model_compare.compare_head())
                cmp_live = gr.HTML(model_compare.live_view(service, None, None, THRESHOLD).html)
                with gr.Row(elem_classes=["lk-cmp-actions"]):
                    cmp_run = gr.Button("So sánh các mô hình trên file này", visible=False, elem_id="lk-cmp-run",
                                        elem_classes=["lk-cta"])
                gr.HTML(model_compare.compare_static())

            gr.HTML('<div class="lk-foot">Ứng dụng minh họa đồ án Xử lý ngôn ngữ tự nhiên · '
                    'Phân loại <b>chủ đề</b> đa nhãn, không phân tích cảm xúc.</div>', elem_classes=["lk-foot-block"])

        # cờ ẩn: chỉ khi phân tích thành công mới chuyển sang trang Tổng quan
        flag = gr.Textbox(visible=False)

        # ---------------- Nối sự kiện
        list_in = [state, q, f_topic, f_source, f_cat, f_dept, f_sort, f_size, page_no]
        list_out = [list_html, count_html, page_html, page_no, prev_btn, next_btn, list_download]
        analysis_out = [state, status, overview_html, source_radio, download, flagged_btn, *list_out,
                        f_source, f_cat, f_dept, f_topic, f_sort, q, flag, platform, history]
        run_in = [upload, csv_model, csv_threshold, state, page_no, history, f_size, platform]
        cmp_refresh_in = [state, cmp_store, csv_threshold]
        cmp_refresh_out = [cmp_live, cmp_run]
        def then_overview_and_compare(event):
            """Sau một lượt phân tích: chuyển sang Tổng quan và làm mới thẻ ở trang So sánh mô hình. Hai bước cùng nối vào lượt phân tích
            (không nối bước này vào bước kia): Gradio 5 không chạy tiếp bước sau một bước chỉ có JavaScript."""
            event.then(None, [flag], None, js=GO_OVERVIEW_JS)
            event.then(refresh_compare, cmp_refresh_in, cmp_refresh_out, show_progress="hidden")

        then_overview_and_compare(upload.upload(run_upload, run_in, analysis_out, show_progress_on=[upload]))
        for control in ((csv_model.input, csv_threshold.release) if allow_threshold else (csv_model.input,)):
            then_overview_and_compare(control(rerun, run_in, analysis_out, show_progress_on=[upload]))
        platform.input(lambda: gr.update(visible=True), None, clear_pick, show_progress="hidden")
        clear_pick.click(lambda: (gr.update(value=None), gr.update(visible=False)), None, [platform, clear_pick], show_progress="hidden")
        then_overview_and_compare(sample_btn.click(run_sample, [csv_model, csv_threshold, state, page_no, history, f_size], analysis_out,
                                                   show_progress_on=[upload]))
        cmp_run.click(run_compare, cmp_refresh_in, [*cmp_refresh_out, cmp_store], show_progress_on=[cmp_live])
        source_radio.input(on_source, [state, source_radio], overview_html, show_progress="hidden")
        flagged_btn.click(on_flagged, [state, source_radio, f_size], [f_topic, f_source, f_cat, f_dept, f_sort, q, *list_out],
                          show_progress="hidden").then(None, None, None, js=GO_REVIEWS_JS)
        # Textbox.input của Gradio chỉ phát khi gõ phím ký tự (sự kiện keypress): xóa, cắt, dán không kích hoạt.
        # Dùng change để mọi thay đổi ô tìm kiếm đều cập nhật danh sách.
        q.change(on_filter, list_in, list_out, show_progress="hidden", trigger_mode="always_last")
        for control in (f_topic, f_source, f_cat, f_dept, f_sort, f_size):
            control.input(on_filter, list_in, list_out, show_progress="hidden")
        prev_btn.click(on_prev, list_in, list_out, show_progress="hidden")
        next_btn.click(on_next, list_in, list_out, show_progress="hidden")
    return demo, launch_style


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mock", action="store_true", help="Explicit UI development mode")
    parser.add_argument("--data", type=Path, help="Labeled CSV for mock training")
    parser.add_argument("--share", action="store_true", help="Create a public Gradio link")
    parser.add_argument("--port", type=int, default=7860)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--batch-size", type=int, default=BATCH_SIZE)
    parser.add_argument("--allow-threshold", action="store_true")
    args = parser.parse_args()
    if args.batch_size < 1:
        parser.error("--batch-size must be positive")
    logging.basicConfig(level=logging.INFO)
    candidates = [ROOT / "data" / "raw" / "du_lieu_gan_nhan.csv",
                  ROOT / "data" / "du_lieu_gan_nhan.csv",
                  ROOT / "du_lieu_gan_nhan.csv"]
    default_data = next((p for p in candidates if p.is_file()), candidates[0])
    try:
        service = load_service(mock=args.mock, data_path=args.data or default_data)
    except Exception as exc:
        parser.exit(1, f"LỖI KHỞI ĐỘNG: {exc}\n")
    demo, style = build(service, args.allow_threshold, args.batch_size)
    if args.share:
        LOG.warning("Public share link: do not upload confidential or personal data.")
    demo.queue(default_concurrency_limit=1).launch(
        share=args.share, server_name=args.host, server_port=args.port, **style)


if __name__ == "__main__":
    main()
