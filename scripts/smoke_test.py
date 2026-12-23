import argparse
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.prediction import load_service
from app.csv_handler import load_csv, predict_frame, export_csv
from app.analytics import summarize
from app.constants import DEPARTMENTS

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", required=True, type=Path)
    args = parser.parse_args()
    service = load_service(mock=True, data_path=args.data)
    df, stats = load_csv(args.data)
    result = service.predict(["Giao hàng nhanh, đóng gói cẩn thận."])[0]
    assert len(result["probs"]) == 5 and len(result["labels"]) >= 1
    out = predict_frame(df, service, "auto", .5)
    summary = summarize(out)
    assert len(out) == stats.kept == summary["n"]
    assert sum(x["n"] for x in summary["category"]) == len(out)
    assert sum(x["n"] for x in summary["source"]) == len(out)
    assert all(out["prediction_mode"] == "mock")
    assert {"bo_phan_lien_quan", "can_xem_lai", "ly_do_xem_lai"} <= set(out.columns)
    assert summary["review"]["n"] == int(out["can_xem_lai"].sum())
    assert len(summary["departments"]) == len(set(DEPARTMENTS.values()))
    p = Path(export_csv(out))
    assert p.exists() and p.read_bytes().startswith(b"\xef\xbb\xbf")
    p.unlink()
    p.parent.rmdir()
    print(f"PASS: {stats.total} input, {stats.kept} analyzed, 5 labels, export")
    try:
        import gradio
    except ImportError:
        print("SKIP: Gradio not installed")
    else:
        from app.app import build
        demo, _ = build(service)
        assert demo is not None
        print("PASS: Gradio Blocks constructed (browser not launched)")
if __name__ == "__main__":
    main()

