"""CSV reader tests only; do not train a production model or generate training data."""
import csv
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from ai.train_real import load_verified_session, prepare_distinct_sessions, train


class RealTrainingInputTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base=Path(self.temp.name)

    def write(self, name, experiment_id=1, source="real_operator_confirmed",
              label="normal", count=30, flow_main=1.0, flow_z1=0.6,
              flow_z2=0.4, scenario_id="N1"):
        path=self.base/name
        start=datetime(2026,10,17,8,0,0,tzinfo=timezone.utc)
        with path.open("w",newline="",encoding="utf-8") as file:
            writer=csv.DictWriter(file,fieldnames=["id","ts_server","flow_main",
                "flow_z1","flow_z2","source","label","scenario_id","experiment_id"])
            writer.writeheader()
            for i in range(count):
                writer.writerow(dict(id=i+1,ts_server=(start+timedelta(seconds=i)).isoformat(),
                    flow_main=flow_main,flow_z1=flow_z1,flow_z2=flow_z2,
                    source=source,label=label,scenario_id=scenario_id,
                    experiment_id=experiment_id))
        return path

    def test_valid_operator_confirmed_csv(self):
        path=self.write("a.csv")
        data,features,session=load_verified_session(path)
        self.assertEqual(session,"1")
        self.assertEqual(len(data),30)
        self.assertGreaterEqual(len(features),20)

    def test_refuse_fake_source(self):
        path=self.write("fake.csv",source="simulation")
        with self.assertRaises(ValueError):
            load_verified_session(path)

    def test_refuse_leak_in_normal_training(self):
        path=self.write("leak.csv",label="leak")
        with self.assertRaises(ValueError):
            load_verified_session(path)

    def test_no_leakage_by_experiment_id(self):
        a=self.write("train.csv",experiment_id=5)
        b=self.write("valid.csv",experiment_id=5)
        with self.assertRaises(ValueError):
            prepare_distinct_sessions([a],[b])

    def test_disjoint_sessions_allowed(self):
        a=self.write("train.csv",experiment_id=5)
        b=self.write("valid.csv",experiment_id=6)
        tr,va,_,ids=prepare_distinct_sessions([a],[b])
        self.assertEqual(len(ids),2)
        self.assertEqual(len(tr),len(va))

    def test_low_range_allowed_and_out_of_bounds_rejected(self):
        low_path=self.write("low.csv")
        lines=low_path.read_text().splitlines()
        row=lines[2].split(",")
        row[4]="0.2"
        lines[2]=",".join(row)
        low_path.write_text("\n".join(lines)+"\n")
        load_verified_session(low_path)

        for name, value in (("negative.csv", "-0.1"), ("high.csv", "6.5")):
            path=self.write(name)
            lines=path.read_text().splitlines()
            row=lines[2].split(",")
            row[4]=value
            lines[2]=",".join(row)
            path.write_text("\n".join(lines)+"\n")
            with self.assertRaises(ValueError):
                load_verified_session(path)

    def test_train_baseline_uses_active_flow_and_ignores_pump_off_rows(self):
        # Synthetic rows are isolated unit-test fixtures. The model implementation
        # and artifact writer are stubbed, so this test does not train a real model.
        n0 = self.write("N0.csv", experiment_id=10, count=120,
                        flow_main=0.0, flow_z1=0.0, flow_z2=0.0,
                        scenario_id="N0")
        n1 = self.write("N1.csv", experiment_id=11, count=120,
                        flow_main=2.0, flow_z1=1.0, flow_z2=1.0,
                        scenario_id="N1")
        validation = self.write("N1_validation.csv", experiment_id=12, count=60,
                                flow_main=2.0, flow_z1=1.0, flow_z2=1.0,
                                scenario_id="N1")

        class StubIsolationForest:
            def __init__(self, **kwargs):
                pass

            def fit(self, values):
                return self

            def score_samples(self, values):
                return values.index.to_numpy(dtype=float) * 0.0

        model_path = self.base / "candidate.joblib"
        meta_path = self.base / "candidate_meta.json"
        with patch("ai.train_real.IsolationForest", StubIsolationForest), \
             patch("ai.train_real.joblib.dump"):
            metadata = train([n0, n1], [validation], model_path, meta_path)

        z1_baseline = metadata["baseline"]["z1"]
        self.assertAlmostEqual(z1_baseline["median"], 1.0)
        self.assertAlmostEqual(z1_baseline["std"], 0.0)
        self.assertEqual(metadata["active_flow_rows"], 120)
        self.assertAlmostEqual(metadata["baseline"]["z2"]["median"], 1.0)
        self.assertAlmostEqual(metadata["baseline"]["residual"]["median"], 0.0)


if __name__=="__main__":
    unittest.main()
