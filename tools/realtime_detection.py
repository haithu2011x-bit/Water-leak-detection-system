"""Read-only real-time detection until all explicit physical/model gates pass.

NEVER starts model training and NEVER uses fake_sensor.py. By default this
program only reports readiness. Alert writes require --watch, a currently valid
operator arming file and independently approved REAL model artifacts.
"""
from __future__ import annotations

import argparse
import json
import math
import sqlite3
import sys
import time
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.detection_guard import (DEVICE_ID, approval_reasons, arming_reasons,
                                   model_meta_reasons, sample_reasons)

DB = ROOT / "data" / "water.db"
MODEL = ROOT / "ai" / "iforest.joblib"
META = ROOT / "ai" / "iforest_meta.json"
APPROVAL = ROOT / "config" / "model_approval.json"
ARMING = ROOT / "config" / "runtime_arming.json"

ROWS_SQL = """SELECT id,ts_server,ts_ms,flow_main,flow_z1,flow_z2,
              COALESCE(label,'') AS label, COALESCE(scenario_id,'') AS scenario_id,
              device_id,boot_id,seq
              FROM telemetry ORDER BY id DESC LIMIT 60"""


def read_latest(db=DB):
    """Read-only: missing tables and old schema become explicit NOT READY."""
    if not Path(db).is_file():
        return [], ["Chua co water.db tren may."]
    try:
        path = Path(db).resolve()
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=3)) as con:
            con.row_factory = sqlite3.Row
            columns = {r[1] for r in con.execute("PRAGMA table_info(telemetry)")}
            required = {"id","ts_server","ts_ms","flow_main","flow_z1","flow_z2",
                        "label","scenario_id","device_id","boot_id","seq"}
            if required - columns:
                return [], ["Telemetry chua du cot MQTT v2: " + ",".join(sorted(required-columns))]
            return list(reversed([dict(x) for x in con.execute(ROWS_SQL)])), []
    except sqlite3.Error as exc:
        return [], ["Khong the doc telemetry: " + str(exc)]


def artifacts_ready(approval=APPROVAL, model=MODEL, meta_file=META, arming=ARMING, now=None):
    reasons = approval_reasons(approval, model, meta_file)
    reasons.extend(arming_reasons(arming, now=now))
    meta = None
    if not reasons:
        try:
            meta = json.loads(Path(meta_file).read_text(encoding="utf-8"))
            from ai.features import FEATURES
            reasons.extend(model_meta_reasons(meta, FEATURES))
        except (OSError, ValueError, TypeError) as exc:
            reasons.append("Khong doc duoc metadata: " + str(exc))
    return reasons, meta


def candidate_zone(feature_row, meta):
    """Dinh vi vung nghi ngo cho mo hinh van ro dat TRUOC S1 (trai) va S2 (phai)."""
    baseline = meta.get("baseline", {})
    try:
        res_b = baseline["residual"]
        z1_b, z2_b = baseline["z1"], baseline["z2"]

        res_diff = float(feature_row["balance_residual"]) - float(res_b["median"])
        t_res = max(0.15, 4.0 * float(res_b["std"]))

        # Luu luong sut giam (duong = giam so voi baseline binh thuong)
        drop_z1 = float(z1_b["median"]) - float(feature_row["z1_mean_10"])
        drop_z2 = float(z2_b["median"]) - float(feature_row["z2_mean_10"])
        t_z1 = max(0.10, 3.0 * float(z1_b["std"]))
        t_z2 = max(0.10, 3.0 * float(z2_b["std"]))

        rel_drop_z1 = drop_z1 / max(float(z1_b["median"]), 0.1)
        rel_drop_z2 = drop_z2 / max(float(z2_b["median"]), 0.1)
        margin = 0.03  # nhanh ro phai sut sau hon nhanh con lai it nhat 3%

        if res_diff > t_res:
            if drop_z1 > t_z1 and (rel_drop_z1 - rel_drop_z2) > margin:
                return "zone1", (
                    f"Mat can bang +{res_diff:.2f} L/min; nhanh trai S1 sut "
                    f"{drop_z1:.2f} L/min ({rel_drop_z1 * 100:.0f}%) manh hon S2"
                )
            if drop_z2 > t_z2 and (rel_drop_z2 - rel_drop_z1) > margin:
                return "zone2", (
                    f"Mat can bang +{res_diff:.2f} L/min; nhanh phai S2 sut "
                    f"{drop_z2:.2f} L/min ({rel_drop_z2 * 100:.0f}%) manh hon S1"
                )
            return "main", (
                f"Mat can bang +{res_diff:.2f} L/min, khong tach ro nhanh trai/phai "
                "(nghi ro dong thoi 2 nhanh hoac truoc diem chia nhanh)"
            )
    except (KeyError, TypeError, ValueError, OverflowError):
        pass
    return "unknown", "Luu luong bat thuong nhung chua du co so dinh vi zone"


def decide(model, meta, rows, model_version, consecutive_anomalies=0, now=None):
    """Return (decision or None, new streak). Pure except local ML scoring."""
    from ai.features import FEATURES, make_features
    from tools.alert_service import AlertDecision

    problems = sample_reasons(rows[-10:], now=now)
    if problems:
        raise ValueError("Nguon du lieu khong du dieu kien: " + " | ".join(problems))
    if model_meta_reasons(meta, FEATURES):
        raise ValueError("Metadata/model chua duoc phe duyet day du.")
    import pandas as pd
    data = make_features(pd.DataFrame(rows))
    if data.empty or int(data.iloc[-1]["id"]) != int(rows[-1]["id"]):
        raise ValueError("Chua co 10 mau lien tuc de tinh feature.")
    row = data.iloc[-1]
    score = -float(model.score_samples(row[FEATURES].to_frame().T)[0])
    if not math.isfinite(score):
        raise ValueError("AI tra ve diem khong huu han.")
    abnormal = score > float(meta["threshold"])
    if abnormal and meta.get("hybrid_residual_gate"):
        res_b = meta.get("baseline", {}).get("residual", {})
        t_res = max(0.15, 4.0 * float(res_b.get("std", 0.0)))
        abnormal = (float(row["balance_residual"]) - float(res_b.get("median", 0.0))) > t_res
    streak = consecutive_anomalies + 1 if abnormal else 0
    if streak < 3:
        return None, streak
    zone, reason = candidate_zone(row, meta)
    newest = rows[-1]
    return AlertDecision(
        event_id=f"{newest['device_id']}:{newest['boot_id']}:{newest['seq']}:{model_version}",
        device_id=DEVICE_ID, source="ai", category="leak_suspected",
        zone=zone, severity="warning",
        reasons=(f"3+ mau AI bat thuong lien tiep; score={score:.5f}; threshold={float(meta['threshold']):.5f}",
                 f"Vi tri NGHI NGO: {reason}. Can kiem tra thuc dia."),
        score=score, provenance="operator_confirmed",
    ), streak


def status(db=DB, model=MODEL, meta_file=META, approval=APPROVAL, arming=ARMING, now=None):
    now = now or datetime.now(timezone.utc)
    issues, meta = artifacts_ready(approval, model, meta_file, arming, now)
    rows, errors = read_latest(db)
    issues.extend(errors)
    if not errors:
        issues.extend(sample_reasons(rows[-10:], now=now))
    return list(dict.fromkeys(issues)), meta, rows


def watch(args):
    from tools.alert_service import publish
    import joblib
    model = None
    last_id = None
    streak = 0
    last_boot = None
    last_seq = None
    print("Runtime safety mode: all gates checked on each poll; Ctrl+C to stop.")
    try:
        while True:
            problems, meta, rows = status(now=datetime.now(timezone.utc))
            if problems:
                model, streak, last_boot, last_seq = None, 0, None, None
                print("NOT READY: " + " | ".join(problems[:3]))
            elif rows:
                current = rows[-1]
                if last_id is None:
                    last_id = current["id"]  # never replay historic values on startup
                    last_seq = current["seq"]
                    last_boot = current["boot_id"]
                    print("LIVE window armed; waiting for a NEW sample.")
                elif current["id"] != last_id:
                    last_id = current["id"]
                    if (last_boot != current["boot_id"] or last_seq is None
                            or current["seq"] != (last_seq + 1) % (2**32)):
                        streak = 0  # skipped/reordered samples cannot count as consecutive anomalies
                    last_boot = current["boot_id"]
                    last_seq = current["seq"]
                    try:
                        if model is None:
                            model = joblib.load(MODEL)  # approval hash already checked
                        decision, streak = decide(model, meta, rows, json.loads(
                            APPROVAL.read_text(encoding="utf-8"))["model_version"], streak)
                        if decision is not None:
                            result = publish(decision, db=DB)
                            print("ALERT:", result, decision.zone)
                        else:
                            print("Validated sample:", current["id"], "anomaly streak:", streak)
                    except (ValueError, TypeError, KeyError, OSError) as exc:
                        streak = 0
                        print("SAFE SKIP:", exc)
            time.sleep(args.interval)
    except KeyboardInterrupt:
        print("\nStopped monitoring.")


def main():
    parser = argparse.ArgumentParser(description="Fail-closed Project II AI detector")
    parser.add_argument("--mode", choices=("check","watch"), default="check")
    parser.add_argument("--interval", type=float, default=0.5)
    args = parser.parse_args()
    if not 0.5 <= args.interval <= 60:
        parser.error("interval must be 0.5..60s")
    if args.mode == "check":
        reasons, _, _ = status()
        if reasons:
            print("NOT READY (expected before physical experiments):")
            for issue in reasons:
                print(" -", issue)
        else:
            print("Gates PASS; model is operator-approved, but this is not hardware authentication.")
        return
    watch(args)


if __name__ == "__main__":
    main()
