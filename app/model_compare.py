"""Trang "So sánh mô hình": kết quả 4 mô hình trên tập TEST của nhóm (không phải kết quả của chế độ mock).

Trang chỉ ĐỌC file app/assets/test_metrics.json do scripts/make_test_metrics.py tạo ra từ xác suất đã lưu của nhóm
(models/embeddings/probs_*_test.npy), dùng đúng hàm compute_metrics / decide của src/evaluate.py (ngưỡng 0,5, quy tắc 6.4).
Ứng dụng không tính lại gì khi mở, nên trang hiện ngay và không phụ thuộc mô hình đang nạp.
Trang chỉ hiện số do thuật toán tính ra, không có đoạn nhận xét, kết luận hay khuyến nghị do người viết code soạn.

Phía trên có thẻ "Trên file bạn vừa nạp" (hàm live_view): file có đủ 5 cột nhãn thật thì app lấy các review mô hình chưa
từng học làm tập test và tính chỉ số của 4 mô hình (app/model_eval.py); file chưa có nhãn thì chỉ báo là không tính được.
Người dùng tự chọn mô hình ở trang Nhập dữ liệu.
"""
import hashlib
import json
import logging
import math
from dataclasses import dataclass
from pathlib import Path

from app.components import _card, e, empty_state, icon, num, page_head, percent
from app.constants import COLORS, LABELS, MODEL_NAMES
from app import model_eval

METRIC_FILE = Path(__file__).resolve().parent / "assets" / "test_metrics.json"
LOG = logging.getLogger("locknlock")
MODEL_ORDER = ("lr", "svm", "lgbm", "phobert")
SHORT = {"lr": "Logistic Regression", "svm": "SVM", "lgbm": "LightGBM", "phobert": "PhoBERT"}
# (khoá trong JSON, tiêu đề cột, càng cao càng tốt, giải thích hiện khi rê chuột)
COLUMNS = (
    ("macro_f1", "Macro-F1", True, "Trung bình F1 của 5 chủ đề, mỗi chủ đề có trọng số bằng nhau."),
    ("micro_f1", "Micro-F1", True, "F1 tính gộp mọi ô (review × chủ đề), chủ đề nhiều review có ảnh hưởng lớn hơn."),
    ("macro_precision", "Macro-P", True, "Trung bình precision 5 chủ đề: trong các nhãn mô hình gán, bao nhiêu phần là đúng."),
    ("macro_recall", "Macro-R", True, "Trung bình recall 5 chủ đề: trong các nhãn thật, mô hình tìm được bao nhiêu phần."),
    ("hamming_loss", "Hamming loss ↓", False, "Tỉ lệ ô (review × chủ đề) bị dự đoán sai. Càng thấp càng tốt."),
    ("subset_accuracy", "Subset acc.", True, "Tỉ lệ review mà cả 5 nhãn đều đúng (khớp hoàn toàn)."),
    ("val_macro_f1", "Val Macro-F1", True, "Macro-F1 trên tập validation."),
)
_META_KEYS = ("n_test", "threshold", "seed", "support", "best_by_val", "generated")
_SCORE_KEYS = tuple(c[0] for c in COLUMNS)


class MetricsError(ValueError):
    """File số liệu thiếu hoặc sai cấu trúc; thông điệp đọc được cho người dùng."""


def _is_score(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and 0 <= value <= 1


def validate(data):
    """Kiểm tra cấu trúc và khoảng giá trị; trả về chính data nếu hợp lệ, ngược lại ném MetricsError."""
    if not isinstance(data, dict) or not isinstance(data.get("meta"), dict) or not isinstance(data.get("models"), dict):
        raise MetricsError("File số liệu phải có hai khối meta và models.")
    meta, models = data["meta"], data["models"]
    missing = [k for k in _META_KEYS if k not in meta]
    if missing:
        raise MetricsError(f"Thiếu trường trong meta: {', '.join(missing)}.")
    if not isinstance(meta["n_test"], int) or isinstance(meta["n_test"], bool) or meta["n_test"] <= 0:
        raise MetricsError("meta.n_test phải là số nguyên dương.")
    if not _is_score(meta["threshold"]):
        raise MetricsError("meta.threshold phải nằm trong khoảng 0 đến 1.")
    support = meta["support"]
    if not isinstance(support, dict) or set(support) != set(LABELS) or not all(isinstance(v, int) and v >= 0 for v in support.values()):
        raise MetricsError("meta.support phải có đủ 5 chủ đề với số review nguyên không âm.")
    if any(v > meta["n_test"] for v in support.values()):
        raise MetricsError("meta.support có chủ đề nhiều hơn tổng số review test.")
    absent = [k for k in MODEL_ORDER if k not in models]
    if absent:
        raise MetricsError(f"Thiếu mô hình: {', '.join(absent)}.")
    if meta["best_by_val"] not in MODEL_ORDER:
        raise MetricsError("meta.best_by_val không phải một trong 4 mô hình.")
    for k in MODEL_ORDER:
        row = models[k]
        bad = [s for s in _SCORE_KEYS if not _is_score(row.get(s))]
        if bad:
            raise MetricsError(f"Mô hình {k}: chỉ số không hợp lệ hoặc thiếu ({', '.join(bad)}).")
        f1 = row.get("f1")
        if not isinstance(f1, dict) or set(f1) != set(LABELS) or not all(_is_score(v) for v in f1.values()):
            raise MetricsError(f"Mô hình {k}: cần đủ F1 của 5 chủ đề, mỗi giá trị trong khoảng 0 đến 1.")
    return data


def load_metrics(path=None):
    """Đọc và kiểm tra file số liệu. Ném MetricsError nếu không có hoặc hỏng."""
    path = Path(path) if path else METRIC_FILE
    if not path.is_file():
        raise MetricsError("Chưa có file app/assets/test_metrics.json. Chạy trong repo của nhóm: python scripts/make_test_metrics.py")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise MetricsError(f"Không đọc được {path.name}: {exc}") from exc
    return validate(data)


# ------------------------------------------------------------------ tính toán
def best_keys(models, key, higher=True, digits=3):
    """Các mô hình có giá trị tốt nhất ở một chỉ số; so sánh theo số đã làm tròn đang hiển thị để ô hoà không bị bỏ sót."""
    values = {k: round(models[k][key], digits) for k in MODEL_ORDER}
    target = max(values.values()) if higher else min(values.values())
    return [k for k in MODEL_ORDER if values[k] == target]


def best_per_topic(models, digits=3):
    out = {}
    for lab in LABELS:
        values = {k: round(models[k]["f1"][lab], digits) for k in MODEL_ORDER}
        top = max(values.values())
        out[lab] = [k for k in MODEL_ORDER if values[k] == top]
    return out


# ------------------------------------------------------------------ HTML
def _chips(meta):
    items = [f"{num(meta['n_test'])} review test", f"Seed {meta['seed']}", f"Ngưỡng {num(meta['threshold'], 2)} · quy tắc 6.4", "5 chủ đề · đa nhãn"]
    return '<div class="lk-chips lk-cmp-chips">' + "".join(f'<span class="lk-chip">{e(t)}</span>' for t in items) + "</div>"


def _metric_table(data):
    models, meta = data["models"], data["meta"]
    winners = {key: best_keys(models, key, higher) for key, _, higher, _ in COLUMNS}
    head = "".join(f'<th scope="col" title="{e(tip)}">{e(label)}</th>' for _, label, _, tip in COLUMNS)
    rows = []
    for k in MODEL_ORDER:
        cells = []
        for key, label, _, _ in COLUMNS:
            v = num(models[k][key], 3)
            cells.append(f'<td><span class="best" title="Tốt nhất trong cột {e(label)}">{v}</span></td>' if k in winners[key] else f"<td>{v}</td>")
        rows.append(f'<tr><th scope="row">{e(models[k]["display"])}</th>{"".join(cells)}</tr>')
    table = (f'<div class="lk-cmp-scroll"><table class="lk-cmp-table"><thead><tr><th scope="col">Mô hình</th>{head}</tr></thead>'
             f'<tbody>{"".join(rows)}</tbody></table></div>')
    note = ('<p class="lk-note">Ô nền xám đậm là giá trị tốt nhất trong cột (Hamming loss: thấp nhất). '
            'Rê chuột vào tiêu đề cột để xem ý nghĩa chỉ số.</p>')
    return _card("Chỉ số trên tập test", f"{num(meta['n_test'])} review không dùng để huấn luyện hay chọn tham số", "", table + note, span=12)


def _topic_bars(data):
    models, meta = data["models"], data["meta"]
    n = meta["n_test"]
    winners = best_per_topic(models)
    groups = []
    for lab in LABELS:
        rows = []
        for k in MODEL_ORDER:
            v = models[k]["f1"][lab]
            win = k in winners[lab]
            tip = f"{SHORT[k]} · {LABELS[lab]}: F1 {num(v, 3)} ({num(meta['support'][lab])} review có nhãn này)"
            rows.append(f'<div class="lk-bar-row lk-cmp-row{" win" if win else ""}" tabindex="0" data-tip="{e(tip)}" aria-label="{e(tip)}">'
                        f'<span class="lk-bar-name">{e(SHORT[k])}</span>'
                        f'<span class="lk-bar-track" style="--w:{v * 100:.2f}%"><span class="lk-bar"></span>'
                        f'<b class="lk-bar-val">{num(v, 3)}</b></span></div>')
        groups.append(f'<div class="lk-cmp-group"><div class="lk-cmp-head"><span class="lk-keyname"><i style="background:{COLORS[lab]}"></i>'
                      f'<b>{e(LABELS[lab])}</b></span><span class="lk-tag">{num(meta["support"][lab])} review có nhãn · {percent(meta["support"][lab] / n * 100)}</span></div>'
                      f'{"".join(rows)}</div>')
    ticks = "".join(f'<span style="left:{i * 20}%">{num(i / 5, 1)}</span>' for i in range(6))
    axis = f'<div class="lk-axis"><span></span><div class="lk-axis-ticks">{ticks}</div></div>'
    body = (f'<div class="lk-bars lk-cmp"><div class="lk-cmp-groups">{"".join(groups)}</div>{axis}</div>'
            '<p class="lk-note">Thanh đen là mô hình có F1 cao nhất ở chủ đề đó, thanh xám là các mô hình còn lại. Trục bắt đầu từ 0.</p>')
    return _card("F1 theo từng chủ đề", "Mỗi chủ đề một nhóm, kèm số review có nhãn đó", "", body, span=12, cls="lk-cmp-card")


def compare_head():
    return page_head("So sánh mô hình", "Bốn mô hình chấm trên cùng tập test. Chọn mô hình để chạy toàn bộ file ở trang Nhập dữ liệu.")


def compare_static(path=None):
    """Phần tham chiếu: kết quả của nhóm trên tập test (đọc từ test_metrics.json), hoặc thông báo lỗi dễ hiểu."""
    try:
        data = load_metrics(path)
    except MetricsError as exc:
        return empty_state(str(exc), kind="error", title="Chưa có số liệu để so sánh")
    meta = data["meta"]
    title = ('<div class="lk-cmp-sec"><h2>Tham chiếu từ báo cáo</h2>'
             f'<p>Kết quả đã lưu của nhóm trên tập test cố định {num(meta["n_test"])} review, không đổi theo file bạn nạp. '
             f'Nguồn: app/assets/test_metrics.json, tạo ngày {e(meta["generated"])} bằng scripts/make_test_metrics.py.</p></div>')
    grid = _metric_table(data) + _topic_bars(data)
    return f'<div class="lk-stack">{title}{_chips(meta)}<div class="lk-grid">{grid}</div></div>'


def compare_page(path=None):
    """HTML đầy đủ của trang (tiêu đề và phần tham chiếu của nhóm), không gồm thẻ động theo file vừa nạp."""
    return compare_head() + compare_static(path)


# ------------------------------------------------------------------ thẻ "Trên file bạn vừa nạp"
@dataclass
class View:
    html: str
    can_run: bool = False          # file có nhãn và chưa so sánh: hiện nút chạy (trình duyệt tự bấm khi mở trang)


def data_key(df, threshold):
    """Định danh dữ liệu + ngưỡng: đổi mô hình ở Nhập dữ liệu giữ nguyên key nên không phải so sánh lại."""
    h = hashlib.sha1("\n".join(df["text"].astype(str)).encode("utf-8")).hexdigest()[:16]
    return f"{h}:{len(df)}:{float(threshold):.4f}"


def _name(key):
    return MODEL_NAMES.get(key, key)


def _live_card(body, sub="", right=""):
    return f'<div class="lk-cmp-live">{_card("Trên file bạn vừa nạp", sub, right, body, span=12)}</div>'


def live_empty():
    body = ('<p class="lk-cmp-text">Chưa có dữ liệu. Nạp file ở trang Nhập dữ liệu để chạy 4 mô hình trên chính file đó. '
            'File cần có sẵn nhãn chủ đề thật (5 cột <code>giao_hang</code>, <code>chat_luong</code>, <code>gia_ca</code>, '
            '<code>dong_goi</code>, <code>cskh</code>, giá trị 0 hoặc 1).</p>'
            '<div class="lk-actions"><button type="button" class="lk-btn primary" data-page="import">Nhập dữ liệu</button></div>')
    return _live_card(body)


def live_single_model():
    body = ('<p class="lk-cmp-text">Ứng dụng hiện chỉ nạp một mô hình nên chưa so sánh được trên file của bạn. '
            'Chạy bản có đủ 4 mô hình (thư mục models/ của nhóm) để dùng tính năng này.</p>')
    return _live_card(body)


def live_pending(file, n):
    body = (f'<p class="lk-cmp-text">File có đủ 5 cột nhãn chủ đề thật ({num(n)} dòng). App sẽ lấy các review mô hình chưa từng học '
            'làm tập test rồi chạy 4 mô hình. Nếu trang không tự chạy, bấm nút bên dưới.</p>')
    return _live_card(body, sub=file)


def live_running(file, n_models):
    body = (f'<p class="lk-cmp-text lk-cmp-busy">{icon("chart", 18)}Đang chạy {n_models} mô hình trên tập test lấy từ file. '
            'Thời gian phụ thuộc số review và máy; PhoBERT chạy chậm nhất.</p>')
    return _live_card(body, sub=file)


def live_error(file, message):
    return _live_card(f'<div class="lk-cmp-warn">{icon("alert", 18)}<p>{e(message)}</p></div>', sub=file)


def live_unlabelled(file, n):
    body = (f'<p class="lk-cmp-text">File này có {num(n)} review nhưng chưa có nhãn chủ đề thật (5 cột <code>giao_hang</code>, '
            '<code>chat_luong</code>, <code>gia_ca</code>, <code>dong_goi</code>, <code>cskh</code>), nên không tính được '
            'Precision, Recall hay F1 trên file này.</p>')
    return _live_card(body, sub=file)


COMPACT = (("macro_f1", "Macro-F1", True), ("micro_f1", "Micro-F1", True), ("macro_precision", "Macro-P", True),
           ("macro_recall", "Macro-R", True), ("hamming_loss", "Hamming loss ↓", False), ("subset_accuracy", "Subset acc.", True))


def _best_cols(scores, models, key, higher, digits=3):
    values = {k: round(scores[k][key], digits) for k in models}
    target = max(values.values()) if higher else min(values.values())
    return [k for k in models if values[k] == target]


def _live_tables(res):
    models, scores = res["models"], res["scores"]
    win = {key: _best_cols(scores, models, key, higher) for key, _, higher in COMPACT}
    head = "".join(f'<th scope="col">{e(label)}</th>' for _, label, _ in COMPACT)
    rows = []
    for k in models:
        cells = []
        for key, label, _ in COMPACT:
            v = num(scores[k][key], 3)
            cells.append(f'<td><span class="best" title="Tốt nhất trong cột {e(label)}">{v}</span></td>' if k in win[key] else f"<td>{v}</td>")
        rows.append(f'<tr><th scope="row">{e(_name(k))}</th>{"".join(cells)}</tr>')
    t1 = (f'<div class="lk-cmp-scroll"><table class="lk-cmp-table"><thead><tr><th scope="col">Mô hình</th>{head}</tr></thead>'
          f'<tbody>{"".join(rows)}</tbody></table></div>')
    topic_win = {lab: _best_cols({k: {"f": scores[k][f"f1_{lab}"]} for k in models}, models, "f", True) for lab in LABELS}
    head2 = "".join(
        f'<th scope="col"><span class="lk-keyname"><i style="background:{COLORS[lab]}"></i>{e(LABELS[lab])}</span>'
        f'<small>{num(res["support"][lab])} review{" · mẫu nhỏ" if res["support"][lab] < model_eval.MIN_TOPIC_SUPPORT else ""}</small></th>'
        for lab in LABELS)
    rows2 = []
    for k in models:
        cells = []
        for lab in LABELS:
            v = num(scores[k][f"f1_{lab}"], 3)
            cells.append(f'<td><span class="best">{v}</span></td>' if k in topic_win[lab] else f"<td>{v}</td>")
        rows2.append(f'<tr><th scope="row">{e(_name(k))}</th>{"".join(cells)}</tr>')
    t2 = (f'<div class="lk-cmp-scroll"><table class="lk-cmp-table lk-cmp-topics"><thead><tr><th scope="col">F1 từng chủ đề</th>{head2}</tr></thead>'
          f'<tbody>{"".join(rows2)}</tbody></table></div>')
    return t1, t2


def _info_facts(res):
    i = res["info"]
    if res["n"] < i["n_file"]:
        facts = [f"Đã tách {num(res['n'])} review test từ {num(i['n_file'])} dòng của file"]
    else:
        facts = [f"Dùng cả {num(res['n'])} dòng của file làm tập test"]
    if i["split_column"]:
        facts.append(f"chỉ giữ dòng split = test (bỏ {num(i['n_not_test'])} dòng khác)")
    if i["leak_checked"]:
        facts.append(f"đã loại {num(i['n_seen'])} review trùng với tập train/val (mô hình đã học nên không dùng để chấm điểm)")
    if i["n_no_topic"]:
        facts.append(f"bỏ {num(i['n_no_topic'])} dòng không có chủ đề nào (ví dụ chỉ mang nhãn Khác)")
    if i["n_invalid"]:
        facts.append(f"bỏ {num(i['n_invalid'])} dòng có nhãn không đọc được")
    if i["n_sampled_out"]:
        facts.append(f"lấy ngẫu nhiên {num(res['n'])} dòng (seed 42), bỏ bớt {num(i['n_sampled_out'])} dòng để chạy nhanh hơn")
    chips = "".join(f'<span class="lk-chip">{e(f)}</span>' for f in facts)
    warns = []
    if not i["leak_checked"] and not i["split_column"]:
        warns.append("Không kiểm tra được review nào mô hình đã học khi huấn luyện (không tìm thấy dữ liệu đã xử lý của nhóm "
                     "và file không có cột split). Nếu file có chứa dữ liệu huấn luyện thì điểm bị cao giả.")
    if res["n"] < model_eval.SMALL_SAMPLE:
        warns.append(f"Tập test chỉ có {num(res['n'])} review: kết quả dễ thay đổi theo mẫu, đọc như tham khảo.")
    small = [LABELS[lab] for lab in LABELS if res["support"][lab] < model_eval.MIN_TOPIC_SUPPORT]
    if small:
        warns.append(f"Chủ đề {', '.join(small)} có dưới {model_eval.MIN_TOPIC_SUPPORT} review dương trong tập test, F1 của chủ đề đó không đáng tin.")
    warn_html = "".join(f'<div class="lk-cmp-warn">{icon("alert", 18)}<p>{e(w)}</p></div>' for w in warns)
    return f'<div class="lk-chips lk-cmp-chips">{chips}</div>{warn_html}'


def live_result(file, res):
    t1, t2 = _live_tables(res)
    body = (_info_facts(res) + t1 + t2 +
            f'<p class="lk-cmp-note">Ô nền xám đậm là giá trị tốt nhất trong cột (Hamming loss: thấp nhất). '
            f'Chỉ số tính bằng công thức của nhóm, ngưỡng {num(res["threshold"], 2)}, quy tắc 6.4.</p>'
            '<div class="lk-actions"><button type="button" class="lk-btn primary" data-page="import">Chọn mô hình ở Nhập dữ liệu</button></div>')
    return _live_card(body, sub=file)


def live_view(service, state, store, threshold):
    """Chọn thẻ cần hiển thị theo dữ liệu đã nạp và kết quả so sánh đã có."""
    if len(service.available()) < 2:
        return View(live_single_model())
    if not state:
        return View(live_empty())
    out, file = state["out"], str(state["meta"].get("file", ""))
    if model_eval.truth_columns(out.columns) is None:
        return View(live_unlabelled(file, len(out)))
    key = data_key(out, threshold)
    if store and store.get("key") == key and store.get("result"):
        return View(live_result(file, store["result"]))
    if store and store.get("key") == key and store.get("error"):
        return View(live_error(file, store["error"]), True)
    return View(live_pending(file, len(out)), True)


def run_compare(service, state, threshold, progress=None):
    """Chọn tập test từ file đã nạp rồi chạy mọi mô hình. Trả về {"key", "result"} hoặc {"key", "error"}; không ném lỗi."""
    key = data_key(state["out"], threshold)
    try:
        seen, clean = service.seen_texts()
        eval_set = model_eval.build_eval_set(state["out"], seen, clean)
        if eval_set is None:
            return {"key": key, "error": "File không có đủ 5 cột nhãn chủ đề thật nên không so sánh được."}
        if not eval_set.ok:
            return {"key": key, "error": eval_set.reason}
        result = model_eval.compare_models(service, eval_set, service.available(), threshold, progress=progress)
        return {"key": key, "result": result}
    except Exception as exc:                       # lỗi mô hình hoặc dữ liệu phải hiện thành thông báo, không làm hỏng trang
        LOG.exception("Model comparison failed")
        return {"key": key, "error": f"Không so sánh được: {exc}"}
