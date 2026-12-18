from __future__ import annotations

import json
import sys
from pathlib import Path

import joblib
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ai.features import FEATURES, make_features
from tools.realtime_detection import candidate_zone

HOLDOUT_DIR = ROOT / "data" / "real_sessions" / "holdout"
MODEL_PATH = ROOT / "ai" / "iforest.joblib"
META_PATH = ROOT / "ai" / "iforest_meta.json"
OUT_JSON = ROOT / "data" / "real_sessions" / "benchmark_holdout_report.json"
OUT_MD = ROOT / "Docs" / "BANG_SO_SANH_THUC_NGHIEM.md"

ZONE_MAP = {"z1": "zone1", "z2": "zone2", "zone1": "zone1", "zone2": "zone2", "main": "main"}


def zone_with_margin(row: pd.Series, meta: dict, margin: float) -> str:
    b = meta["baseline"]
    res_diff = float(row["balance_residual"]) - float(b["residual"]["median"])
    t_res = max(0.15, 4.0 * float(b["residual"]["std"]))
    if res_diff <= t_res:
        return "unknown"
    drop_z1 = float(b["z1"]["median"]) - float(row["z1_mean_10"])
    drop_z2 = float(b["z2"]["median"]) - float(row["z2_mean_10"])
    t_z1 = max(0.10, 3.0 * float(b["z1"]["std"]))
    t_z2 = max(0.10, 3.0 * float(b["z2"]["std"]))
    rel_z1 = drop_z1 / max(float(b["z1"]["median"]), 0.1)
    rel_z2 = drop_z2 / max(float(b["z2"]["median"]), 0.1)
    if drop_z1 > t_z1 and (rel_z1 - rel_z2) > margin:
        return "zone1"
    if drop_z2 > t_z2 and (rel_z2 - rel_z1) > margin:
        return "zone2"
    return "main"


def apply_streak(flags: list[bool], k: int = 3) -> list[bool]:
    out, streak = [], 0
    for f in flags:
        streak = streak + 1 if f else 0
        out.append(streak >= k)
    return out


def metrics(y_true: list[bool], y_pred: list[bool]) -> dict:
    tp = sum(t and p for t, p in zip(y_true, y_pred))
    tn = sum((not t) and (not p) for t, p in zip(y_true, y_pred))
    fp = sum((not t) and p for t, p in zip(y_true, y_pred))
    fn = sum(t and (not p) for t, p in zip(y_true, y_pred))
    prec = tp / (tp + fp) if (tp + fp) else 0.0
    rec = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0
    fpr = fp / (fp + tn) if (fp + tn) else 0.0
    return {
        "tp": tp, "tn": tn, "fp": fp, "fn": fn,
        "precision": round(prec, 4), "recall": round(rec, 4),
        "f1": round(f1, 4), "fpr": round(fpr, 4),
    }


def main() -> None:
    model = joblib.load(MODEL_PATH)
    meta = json.loads(META_PATH.read_text(encoding="utf-8"))
    features = meta.get("features", FEATURES)
    threshold = float(meta["threshold"])
    res_med = float(meta["baseline"]["residual"]["median"])
    t_res = max(0.15, 4.0 * float(meta["baseline"]["residual"]["std"]))

    all_y: list[bool] = []
    win_preds = {"rule": [], "iforest": [], "hybrid": []}
    rt_preds = {"rule": [], "iforest": [], "hybrid": []}
    per_session = []
    zone_eval = {"old_015": {"ok": 0, "main_fallback": 0, "wrong_branch": 0, "total": 0},
                 "cur_code": {"ok": 0, "main_fallback": 0, "wrong_branch": 0, "total": 0}}

    for csv_path in sorted(HOLDOUT_DIR.glob("*.csv")):
        df = pd.read_csv(csv_path)
        feat = make_features(df)
        if feat.empty:
            continue

        scores = -model.score_samples(feat[features])
        y_true = [str(v).lower() == "leak" for v in feat["label"]]
        p_rule = [(float(v) - res_med) > t_res for v in feat["balance_residual"]]
        p_if = [float(s) > threshold for s in scores]
        p_hyb = [a and b for a, b in zip(p_if, p_rule)]

        s_rule = apply_streak(p_rule, 3)
        s_if = apply_streak(p_if, 3)
        s_hyb = apply_streak(p_hyb, 3)

        all_y.extend(y_true)
        for name, wp, rp in (("rule", p_rule, s_rule), ("iforest", p_if, s_if), ("hybrid", p_hyb, s_hyb)):
            win_preds[name].extend(wp)
            rt_preds[name].extend(rp)

        scen = str(feat["scenario_id"].iloc[0])
        lbl = str(feat["label"].iloc[0])
        exp_id = str(feat["experiment_id"].iloc[0])
        exp_zone = ZONE_MAP.get(str(feat["zone"].iloc[0]).lower(), "none")

        det_time_hyb = (next((i + 1 for i, v in enumerate(s_hyb) if v), None) if lbl == "leak" else None)
        z_old_ok = z_cur_ok = 0
        if lbl == "leak":
            for _, row in feat.iterrows():
                z_old = zone_with_margin(row, meta, 0.15)
                z_cur, _ = candidate_zone(row, meta)
                for key, pred_z in (("old_015", z_old), ("cur_code", z_cur)):
                    zone_eval[key]["total"] += 1
                    if pred_z == exp_zone:
                        zone_eval[key]["ok"] += 1
                    elif exp_zone in ("zone1", "zone2") and pred_z == "main":
                        zone_eval[key]["main_fallback"] += 1
                    elif {pred_z, exp_zone} == {"zone1", "zone2"}:
                        zone_eval[key]["wrong_branch"] += 1
                z_old_ok += int(z_old == exp_zone)
                z_cur_ok += int(z_cur == exp_zone)

        per_session.append({
            "file": csv_path.name,
            "exp_id": exp_id,
            "scenario": scen,
            "label": lbl,
            "expected_zone": exp_zone,
            "windows": len(feat),
            "iforest_win_pos": sum(p_if),
            "rule_win_pos": sum(p_rule),
            "hybrid_win_pos": sum(p_hyb),
            "hybrid_rt_alerts": sum(s_hyb),
            "hybrid_detect_sec": det_time_hyb,
            "zone_old_015_ok": z_old_ok if lbl == "leak" else None,
            "zone_cur_ok": z_cur_ok if lbl == "leak" else None,
        })

    summary = {
        "model_version": meta.get("version"),
        "threshold": threshold,
        "residual_threshold": round(t_res, 4),
        "total_windows": len(all_y),
        "window_level": {k: metrics(all_y, v) for k, v in win_preds.items()},
        "realtime_streak3": {k: metrics(all_y, v) for k, v in rt_preds.items()},
        "zone_localization": zone_eval,
        "per_session": per_session,
    }

    OUT_JSON.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")

    lines = [
        "# Bảng So Sánh Định Lượng Trên Tập Holdout Độc Lập",
        "",
        f"- **Model version:** `{summary['model_version']}` | **IForest threshold:** `{threshold:.6f}` | **Rule residual threshold:** `+{t_res:.4f} L/min`",
        f"- **Tổng số cửa sổ holdout:** `{len(all_y)}` (từ `{len(per_session)}` phiên độc lập)",
        "",
        "## 1. So sánh phát hiện rò rỉ (mức từng cửa sổ - Window-level)",
        "",
        "| Phương pháp | TP | TN | FP | FN | Precision | Recall | F1-score | FPR |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    labels_map = {
        "rule": "Rule Baseline (cân bằng lưu lượng)",
        "iforest": "Isolation Forest thuần",
        "hybrid": "Hybrid (IForest ∧ Rule)",
    }
    for key in ("rule", "iforest", "hybrid"):
        m = summary["window_level"][key]
        lines.append(
            f"| {labels_map[key]} | {m['tp']} | {m['tn']} | {m['fp']} | {m['fn']} | "
            f"{m['precision']*100:.1f}% | {m['recall']*100:.1f}% | **{m['f1']*100:.1f}%** | {m['fpr']*100:.1f}% |"
        )

    lines += [
        "",
        "## 2. So sánh ở chế độ vận hành Realtime (`streak >= 3` giây liên tiếp)",
        "",
        "| Phương pháp | TP | TN | FP | FN | Precision | Recall | F1-score | FPR |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    for key in ("rule", "iforest", "hybrid"):
        m = summary["realtime_streak3"][key]
        lines.append(
            f"| {labels_map[key]} | {m['tp']} | {m['tn']} | {m['fp']} | {m['fn']} | "
            f"{m['precision']*100:.1f}% | {m['recall']*100:.1f}% | **{m['f1']*100:.1f}%** | {m['fpr']*100:.1f}% |"
        )

    lines += [
        "",
        "## 3. Chi tiết theo từng phiên Holdout & Định vị Zone",
        "",
        "| exp_id | Kịch bản | Nhãn / Zone | Cửa sổ | IForest | Rule | Hybrid | Cảnh báo RT | Trễ phát hiện | Zone `margin=0.15` | Zone hiện tại (`0.03`) |",
        "| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    for s in per_session:
        det = f"{s['hybrid_detect_sec']}s" if s["hybrid_detect_sec"] is not None else "—"
        z_old = f"{s['zone_old_015_ok']}/{s['windows']}" if s["zone_old_015_ok"] is not None else "—"
        z_cur = f"{s['zone_cur_ok']}/{s['windows']}" if s["zone_cur_ok"] is not None else "—"
        lines.append(
            f"| #{s['exp_id']} | {s['scenario']} | {s['label']} / {s['expected_zone']} | {s['windows']} | "
            f"{s['iforest_win_pos']} | {s['rule_win_pos']} | {s['hybrid_win_pos']} | {s['hybrid_rt_alerts']} | "
            f"{det} | {z_old} | **{z_cur}** |"
        )

    z15, z03 = zone_eval["old_015"], zone_eval["cur_code"]
    lines += [
        "",
        "## 4. Tổng hợp độ chính xác định vị Zone (5 phiên rò L1–L5)",
        "",
        "| Cấu hình định vị | Đúng chính xác | Rơi an toàn về `main` | Nhầm nhánh đối diện |",
        "| :--- | :---: | :---: | :---: |",
        f"| Ngưỡng cũ (`margin = 0.15`) | {z15['ok']}/{z15['total']} ({z15['ok']/z15['total']*100:.1f}%) | {z15['main_fallback']} | {z15['wrong_branch']} |",
        f"| Ngưỡng hiện tại (`margin = 0.03`) | **{z03['ok']}/{z03['total']} ({z03['ok']/z03['total']*100:.1f}%)** | {z03['main_fallback']} | **{z03['wrong_branch']}** |",
    ]

    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    print(f"\nDA XUAT: {OUT_JSON.relative_to(ROOT)} va {OUT_MD.relative_to(ROOT)}")


if __name__ == "__main__":
    main()