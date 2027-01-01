"""Automated tests for network_analyzer.py.

Run with:  python -m unittest test_network_analyzer.py -v

All test data is simulated; the tests send no network traffic.
"""

import math
import tempfile
import unittest
from pathlib import Path

import network_analyzer as na

HEADER = (
    "server_name,leaf_switch,spine_switch,latency_ms,"
    "packet_loss_percent,bandwidth_capacity_gbps,throughput_gbps\n"
)


def make_link(latency=0.5, loss=0.0, capacity=400, throughput=200):
    """Build one simulated link dictionary for classification tests."""
    return {
        "server_name": "GPU-Server-Test",
        "leaf_switch": "Leaf-01",
        "spine_switch": "Spine-01",
        "latency_ms": latency,
        "packet_loss_percent": loss,
        "bandwidth_capacity_gbps": capacity,
        "throughput_gbps": throughput,
    }


class TestBandwidthCalculation(unittest.TestCase):
    def test_utilization_calculation(self):
        self.assertEqual(na.calculate_bandwidth_utilization(300, 400), 75.0)
        self.assertEqual(na.calculate_bandwidth_utilization(400, 400), 100.0)
        self.assertEqual(na.calculate_bandwidth_utilization(0, 400), 0.0)

    def test_zero_capacity_is_rejected(self):
        with self.assertRaises(ValueError):
            na.calculate_bandwidth_utilization(100, 0)

    def test_non_finite_bandwidth_values_are_rejected(self):
        with self.assertRaises(ValueError):
            na.calculate_bandwidth_utilization(math.inf, 400)
        with self.assertRaises(ValueError):
            na.calculate_bandwidth_utilization(100, math.nan)

    def test_negative_throughput_is_rejected(self):
        with self.assertRaises(ValueError):
            na.calculate_bandwidth_utilization(-10, 400)


class TestClassification(unittest.TestCase):
    def setUp(self):
        self.thresholds = dict(na.DEFAULT_THRESHOLDS)

    def test_normal_performance_is_healthy(self):
        status, _, _ = na.classify_link(make_link(), self.thresholds)
        self.assertEqual(status, "HEALTHY")

    def test_high_latency_is_warning(self):
        status, findings, _ = na.classify_link(
            make_link(latency=3.0), self.thresholds
        )
        self.assertEqual(status, "WARNING")
        self.assertIn("latency", " ".join(findings).lower())

    def test_critical_latency_is_critical(self):
        status, _, _ = na.classify_link(
            make_link(latency=7.5), self.thresholds
        )
        self.assertEqual(status, "CRITICAL")

    def test_packet_loss_is_warning_then_critical(self):
        status, _, _ = na.classify_link(make_link(loss=0.5), self.thresholds)
        self.assertEqual(status, "WARNING")
        status, _, _ = na.classify_link(make_link(loss=2.0), self.thresholds)
        self.assertEqual(status, "CRITICAL")

    def test_congestion_from_high_utilization(self):
        # 345 / 400 Gbps = 86.25% utilization: warning-level congestion.
        status, findings, _ = na.classify_link(
            make_link(throughput=345), self.thresholds
        )
        self.assertEqual(status, "WARNING")
        self.assertIn("congestion", " ".join(findings).lower())

    def test_saturated_link_is_critical(self):
        # 388 / 400 Gbps = 97% utilization: saturated.
        status, findings, _ = na.classify_link(
            make_link(throughput=388), self.thresholds
        )
        self.assertEqual(status, "CRITICAL")
        self.assertIn("bottleneck", " ".join(findings).lower())

    def test_custom_thresholds_change_classification(self):
        relaxed = dict(self.thresholds, latency_warning_ms=10.0,
                       latency_critical_ms=20.0)
        status, _, _ = na.classify_link(make_link(latency=3.0), relaxed)
        self.assertEqual(status, "HEALTHY")

    def test_threshold_boundaries(self):
        # Latency and packet loss must *exceed* a threshold to trigger;
        # utilization triggers *at* the threshold. Exactly at the
        # warning latency/loss limits is still HEALTHY.
        status, _, _ = na.classify_link(
            make_link(latency=2.0, loss=0.1, throughput=200),
            self.thresholds,
        )
        self.assertEqual(status, "HEALTHY")
        # Exactly at critical latency is WARNING, not CRITICAL.
        status, _, _ = na.classify_link(
            make_link(latency=5.0), self.thresholds
        )
        self.assertEqual(status, "WARNING")
        # Exactly 80% utilization is WARNING; exactly 95% is CRITICAL.
        status, _, _ = na.classify_link(
            make_link(throughput=320), self.thresholds
        )
        self.assertEqual(status, "WARNING")
        status, _, _ = na.classify_link(
            make_link(throughput=380), self.thresholds
        )
        self.assertEqual(status, "CRITICAL")

    def test_non_finite_thresholds_are_rejected(self):
        for bad_value in (math.nan, math.inf, -math.inf):
            bad = dict(self.thresholds, latency_warning_ms=bad_value)
            with self.assertRaises(ValueError):
                na.validate_thresholds(bad)

    def test_percentage_threshold_above_100_is_rejected(self):
        bad = dict(self.thresholds, utilization_warning_percent=90.0,
                   utilization_critical_percent=110.0)
        with self.assertRaises(ValueError):
            na.validate_thresholds(bad)

    def test_invalid_threshold_order_is_rejected(self):
        bad = dict(self.thresholds, latency_warning_ms=9.0,
                   latency_critical_ms=5.0)
        with self.assertRaises(ValueError):
            na.validate_thresholds(bad)


class TestLoadMetrics(unittest.TestCase):
    def write_csv(self, content):
        temporary_file = tempfile.NamedTemporaryFile(
            mode="w", suffix=".csv", delete=False, encoding="utf-8"
        )
        temporary_file.write(content)
        temporary_file.close()
        self.addCleanup(Path(temporary_file.name).unlink, missing_ok=True)
        return temporary_file.name

    def test_valid_csv_loads(self):
        path = self.write_csv(
            HEADER + "GPU-Server-01,Leaf-01,Spine-01,0.40,0.00,400,210\n"
        )
        links = na.load_metrics(path)
        self.assertEqual(len(links), 1)
        self.assertEqual(links[0]["server_name"], "GPU-Server-01")

    def test_missing_file_is_rejected(self):
        with self.assertRaises(ValueError):
            na.load_metrics("no_such_file.csv")

    def test_missing_column_is_rejected(self):
        path = self.write_csv("server_name,latency_ms\nGPU-Server-01,0.40\n")
        with self.assertRaises(ValueError):
            na.load_metrics(path)

    def test_non_numeric_value_is_rejected(self):
        path = self.write_csv(
            HEADER + "GPU-Server-01,Leaf-01,Spine-01,fast,0.00,400,210\n"
        )
        with self.assertRaises(ValueError):
            na.load_metrics(path)

    def test_negative_latency_is_rejected(self):
        path = self.write_csv(
            HEADER + "GPU-Server-01,Leaf-01,Spine-01,-1.0,0.00,400,210\n"
        )
        with self.assertRaises(ValueError):
            na.load_metrics(path)

    def test_packet_loss_over_100_is_rejected(self):
        path = self.write_csv(
            HEADER + "GPU-Server-01,Leaf-01,Spine-01,0.40,150,400,210\n"
        )
        with self.assertRaises(ValueError):
            na.load_metrics(path)

    def test_throughput_above_capacity_is_rejected(self):
        path = self.write_csv(
            HEADER + "GPU-Server-01,Leaf-01,Spine-01,0.40,0.00,400,450\n"
        )
        with self.assertRaises(ValueError):
            na.load_metrics(path)

    def test_nan_and_infinite_values_are_rejected(self):
        # Regression test: NaN latency was previously classified as
        # HEALTHY because every NaN comparison is False.
        for bad_value in ("NaN", "inf", "-inf"):
            path = self.write_csv(
                HEADER
                + f"GPU-Server-01,Leaf-01,Spine-01,{bad_value},0.00,400,210\n"
            )
            with self.assertRaises(ValueError):
                na.load_metrics(path)

    def test_duplicate_server_is_rejected(self):
        row = "GPU-Server-01,Leaf-01,Spine-01,0.40,0.00,400,210\n"
        path = self.write_csv(HEADER + row + row)
        with self.assertRaises(ValueError):
            na.load_metrics(path)

    def test_missing_switch_names_are_rejected(self):
        path = self.write_csv(
            HEADER + "GPU-Server-01,,Spine-01,0.40,0.00,400,210\n"
        )
        with self.assertRaises(ValueError):
            na.load_metrics(path)

    def test_empty_data_is_rejected(self):
        path = self.write_csv(HEADER)
        with self.assertRaises(ValueError):
            na.load_metrics(path)


class TestSampleDatasetAndReport(unittest.TestCase):
    def test_sample_dataset_has_10_gpu_servers(self):
        links = na.load_metrics("sample_network_metrics.csv")
        self.assertEqual(len(links), 10)
        leaf_switches = {link["leaf_switch"] for link in links}
        spine_switches = {link["spine_switch"] for link in links}
        self.assertEqual(leaf_switches, {"Leaf-01", "Leaf-02"})
        self.assertEqual(spine_switches, {"Spine-01", "Spine-02"})

    def test_sample_results_and_overall_health(self):
        links = na.load_metrics("sample_network_metrics.csv")
        results = na.analyze_links(links, dict(na.DEFAULT_THRESHOLDS))
        statuses = [result["status"] for result in results]
        self.assertEqual(statuses.count("HEALTHY"), 3)
        self.assertEqual(statuses.count("WARNING"), 4)
        self.assertEqual(statuses.count("CRITICAL"), 3)
        self.assertEqual(na.overall_health(results), "CRITICAL")

        report = na.format_report(results, dict(na.DEFAULT_THRESHOLDS))
        self.assertIn("SIMULATED", report)
        self.assertIn("Overall network health: CRITICAL", report)
        self.assertIn("does not prove the root cause", report)


if __name__ == "__main__":
    unittest.main()
