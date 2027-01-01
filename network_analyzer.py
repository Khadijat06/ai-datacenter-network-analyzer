"""AI Data Center Network Performance Analyzer.

This beginner-friendly Python program analyzes *simulated* network
metrics for 10 GPU servers connected through a spine-leaf network.
For each server link it checks latency, packet loss, and bandwidth
utilization, then classifies the link as HEALTHY, WARNING, or CRITICAL
and suggests troubleshooting actions.

All data is simulated. No real GPU servers, switches, or AI workloads
were tested. The report identifies *potential* bottlenecks; it does not
prove the root cause of a performance problem.
"""

import argparse
import csv
import math
import sys
from pathlib import Path

# Default thresholds. These are illustrative values chosen for learning,
# not industry standards. They are configurable from the command line.
# - Latency: AI training traffic is sensitive to delay, so a few
#   milliseconds is already worth investigating in this simulation.
# - Packet loss: even a small percentage can force retransmissions and
#   slow down synchronized training jobs, so the limits are strict.
# - Bandwidth utilization: above 80% a link has little headroom for
#   bursts of traffic; above 95% it is effectively saturated.
DEFAULT_THRESHOLDS = {
    "latency_warning_ms": 2.0,
    "latency_critical_ms": 5.0,
    "packet_loss_warning_percent": 0.1,
    "packet_loss_critical_percent": 1.0,
    "utilization_warning_percent": 80.0,
    "utilization_critical_percent": 95.0,
}

REQUIRED_COLUMNS = [
    "server_name",
    "leaf_switch",
    "spine_switch",
    "latency_ms",
    "packet_loss_percent",
    "bandwidth_capacity_gbps",
    "throughput_gbps",
]


def calculate_bandwidth_utilization(throughput_gbps, capacity_gbps):
    """Return bandwidth utilization as a percentage.

    Bandwidth utilization = (Throughput / Bandwidth capacity) x 100
    Example: 300 Gbps used on a 400 Gbps link = 75% utilization.
    """
    if not math.isfinite(capacity_gbps) or not math.isfinite(throughput_gbps):
        raise ValueError("Bandwidth values must be finite numbers.")
    if capacity_gbps <= 0:
        raise ValueError("Bandwidth capacity must be greater than zero.")
    if throughput_gbps < 0:
        raise ValueError("Throughput cannot be negative.")
    return (throughput_gbps / capacity_gbps) * 100


def validate_thresholds(thresholds):
    """Make sure every warning threshold is below its critical threshold."""
    pairs = [
        ("latency_warning_ms", "latency_critical_ms"),
        ("packet_loss_warning_percent", "packet_loss_critical_percent"),
        ("utilization_warning_percent", "utilization_critical_percent"),
    ]
    for warning_name, critical_name in pairs:
        if not math.isfinite(thresholds[warning_name]) or not math.isfinite(
            thresholds[critical_name]
        ):
            raise ValueError("Thresholds must be finite numbers.")
        if thresholds[warning_name] < 0 or thresholds[critical_name] < 0:
            raise ValueError("Thresholds cannot be negative.")
        if thresholds[warning_name] >= thresholds[critical_name]:
            raise ValueError(
                f"{warning_name} must be lower than {critical_name}."
            )
    # Percentage thresholds above 100 can never trigger, so reject them
    # as configuration mistakes rather than silently accepting them.
    for name in (
        "packet_loss_critical_percent",
        "utilization_critical_percent",
    ):
        if thresholds[name] > 100:
            raise ValueError(f"{name} cannot be greater than 100.")
    return thresholds


def parse_number(value, field_name, row_number):
    """Convert a CSV value to a float, with a clear error if it fails."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValueError(
            f"Row {row_number}: {field_name} must be a number, "
            f"but got {value!r}."
        ) from None
    # float() accepts "inf" and "nan". Those are not real measurements,
    # and NaN comparisons are always False, which could hide a problem
    # link as HEALTHY, so reject non-finite values explicitly.
    if not math.isfinite(number):
        raise ValueError(
            f"Row {row_number}: {field_name} must be a finite number, "
            f"but got {value!r}."
        )
    return number


def load_metrics(csv_path):
    """Load and validate simulated network metrics from a CSV file.

    Each row describes one GPU server link. Invalid data raises
    ValueError with a message that explains what to fix.
    """
    path = Path(csv_path)
    try:
        csv_file = path.open(newline="", encoding="utf-8")
    except FileNotFoundError:
        raise ValueError(f"Metrics file not found: {path}") from None

    with csv_file:
        reader = csv.DictReader(csv_file)
        if reader.fieldnames is None:
            raise ValueError("Metrics file is empty.")
        missing_columns = [
            column for column in REQUIRED_COLUMNS
            if column not in reader.fieldnames
        ]
        if missing_columns:
            raise ValueError(
                "Metrics file is missing column(s): "
                + ", ".join(missing_columns)
            )

        links = []
        seen_servers = set()
        # Row 1 is the header, so data starts at row 2.
        for row_number, row in enumerate(reader, start=2):
            server_name = (row["server_name"] or "").strip()
            if not server_name:
                raise ValueError(f"Row {row_number}: server_name is empty.")
            if server_name in seen_servers:
                raise ValueError(
                    f"Row {row_number}: duplicate server {server_name!r}."
                )
            seen_servers.add(server_name)
            if not (row["leaf_switch"] or "").strip() or not (
                row["spine_switch"] or ""
            ).strip():
                raise ValueError(
                    f"Row {row_number}: leaf_switch and spine_switch "
                    "must not be empty."
                )

            latency_ms = parse_number(row["latency_ms"], "latency_ms", row_number)
            packet_loss = parse_number(
                row["packet_loss_percent"], "packet_loss_percent", row_number
            )
            capacity = parse_number(
                row["bandwidth_capacity_gbps"],
                "bandwidth_capacity_gbps",
                row_number,
            )
            throughput = parse_number(
                row["throughput_gbps"], "throughput_gbps", row_number
            )

            if latency_ms < 0:
                raise ValueError(f"Row {row_number}: latency_ms cannot be negative.")
            if not 0 <= packet_loss <= 100:
                raise ValueError(
                    f"Row {row_number}: packet_loss_percent must be "
                    "between 0 and 100."
                )
            if capacity <= 0:
                raise ValueError(
                    f"Row {row_number}: bandwidth_capacity_gbps must be "
                    "greater than zero."
                )
            if throughput < 0:
                raise ValueError(
                    f"Row {row_number}: throughput_gbps cannot be negative."
                )
            if throughput > capacity:
                raise ValueError(
                    f"Row {row_number}: throughput_gbps ({throughput}) cannot "
                    f"exceed bandwidth_capacity_gbps ({capacity})."
                )

            links.append(
                {
                    "server_name": server_name,
                    "leaf_switch": (row["leaf_switch"] or "").strip(),
                    "spine_switch": (row["spine_switch"] or "").strip(),
                    "latency_ms": latency_ms,
                    "packet_loss_percent": packet_loss,
                    "bandwidth_capacity_gbps": capacity,
                    "throughput_gbps": throughput,
                }
            )

    if not links:
        raise ValueError("Metrics file contains no data rows.")
    return links


def classify_link(link, thresholds):
    """Classify one link as HEALTHY, WARNING, or CRITICAL.

    Returns (status, findings, recommendations). A link is CRITICAL if
    any metric passes its critical threshold, WARNING if any metric
    passes its warning threshold, and HEALTHY otherwise.
    """
    utilization = calculate_bandwidth_utilization(
        link["throughput_gbps"], link["bandwidth_capacity_gbps"]
    )
    findings = []
    recommendations = []
    worst_level = 0  # 0 = healthy, 1 = warning, 2 = critical

    def record(level, finding, recommendation):
        nonlocal worst_level
        worst_level = max(worst_level, level)
        findings.append(finding)
        if recommendation not in recommendations:
            recommendations.append(recommendation)

    # --- Latency check ---
    if link["latency_ms"] > thresholds["latency_critical_ms"]:
        record(
            2,
            f"Critically high latency: {link['latency_ms']:.2f} ms "
            f"(critical threshold {thresholds['latency_critical_ms']:.2f} ms).",
            "Investigate queueing and congestion on the leaf/spine path, "
            "check for a heavily loaded switch or link, and confirm the "
            "traffic is taking the expected route.",
        )
    elif link["latency_ms"] > thresholds["latency_warning_ms"]:
        record(
            1,
            f"High latency: {link['latency_ms']:.2f} ms "
            f"(warning threshold {thresholds['latency_warning_ms']:.2f} ms).",
            "Monitor this link for congestion and check whether latency "
            "rises when training traffic peaks.",
        )

    # --- Packet loss check ---
    if link["packet_loss_percent"] > thresholds["packet_loss_critical_percent"]:
        record(
            2,
            f"Critical packet loss: {link['packet_loss_percent']:.2f}% "
            f"(critical threshold "
            f"{thresholds['packet_loss_critical_percent']:.2f}%).",
            "Check cables and optics for errors, look for switch interface "
            "errors or drops, and investigate congestion that could be "
            "overflowing switch buffers.",
        )
    elif link["packet_loss_percent"] > thresholds["packet_loss_warning_percent"]:
        record(
            1,
            f"Packet loss detected: {link['packet_loss_percent']:.2f}% "
            f"(warning threshold "
            f"{thresholds['packet_loss_warning_percent']:.2f}%).",
            "Check interface error counters and watch whether loss "
            "increases under load.",
        )

    # --- Bandwidth utilization / congestion check ---
    if utilization >= thresholds["utilization_critical_percent"]:
        record(
            2,
            f"Link saturated: {utilization:.1f}% bandwidth utilization "
            f"(critical threshold "
            f"{thresholds['utilization_critical_percent']:.0f}%). "
            "This link is a potential bottleneck.",
            "Consider rebalancing traffic across spine paths, rescheduling "
            "competing jobs, or adding link capacity if demand stays high.",
        )
    elif utilization >= thresholds["utilization_warning_percent"]:
        record(
            1,
            f"Possible congestion: {utilization:.1f}% bandwidth utilization "
            f"(warning threshold "
            f"{thresholds['utilization_warning_percent']:.0f}%).",
            "Watch this link during peak training traffic; it has little "
            "headroom left for bursts.",
        )

    status = {0: "HEALTHY", 1: "WARNING", 2: "CRITICAL"}[worst_level]
    if status == "HEALTHY":
        findings.append("Latency, packet loss, and utilization are all "
                        "within thresholds.")
        recommendations.append("No action needed. Keep monitoring.")
    return status, findings, recommendations


def analyze_links(links, thresholds):
    """Analyze every link and return a list of result dictionaries."""
    results = []
    for link in links:
        status, findings, recommendations = classify_link(link, thresholds)
        result = dict(link)  # copy so the input data is not modified
        result["utilization_percent"] = calculate_bandwidth_utilization(
            link["throughput_gbps"], link["bandwidth_capacity_gbps"]
        )
        result["status"] = status
        result["findings"] = findings
        result["recommendations"] = recommendations
        results.append(result)
    return results


def overall_health(results):
    """Summarize all links as one overall status."""
    statuses = [result["status"] for result in results]
    if "CRITICAL" in statuses:
        return "CRITICAL"
    if "WARNING" in statuses:
        return "WARNING"
    return "HEALTHY"


def format_report(results, thresholds):
    """Build a readable plain-text performance report."""
    lines = []
    lines.append("=" * 68)
    lines.append("AI Data Center Network Performance Report")
    lines.append("=" * 68)
    lines.append("Data source: SIMULATED metrics (no real GPU servers tested)")
    lines.append(
        "Thresholds: latency warning "
        f">{thresholds['latency_warning_ms']:.2f} ms / critical "
        f">{thresholds['latency_critical_ms']:.2f} ms; packet loss warning "
        f">{thresholds['packet_loss_warning_percent']:.2f}% / critical "
        f">{thresholds['packet_loss_critical_percent']:.2f}%; utilization "
        f"warning >={thresholds['utilization_warning_percent']:.0f}% / "
        f"critical >={thresholds['utilization_critical_percent']:.0f}%"
    )
    lines.append("")

    for result in results:
        lines.append(
            f"[{result['status']}] {result['server_name']} "
            f"via {result['leaf_switch']} -> {result['spine_switch']}"
        )
        lines.append(
            f"  Latency: {result['latency_ms']:.2f} ms | "
            f"Packet loss: {result['packet_loss_percent']:.2f}% | "
            f"Throughput: {result['throughput_gbps']:.0f} / "
            f"{result['bandwidth_capacity_gbps']:.0f} Gbps "
            f"({result['utilization_percent']:.1f}% utilized)"
        )
        for finding in result["findings"]:
            lines.append(f"  Finding: {finding}")
        for recommendation in result["recommendations"]:
            lines.append(f"  Action:  {recommendation}")
        lines.append("")

    counts = {
        status: sum(1 for result in results if result["status"] == status)
        for status in ("HEALTHY", "WARNING", "CRITICAL")
    }
    average_latency = (
        sum(result["latency_ms"] for result in results) / len(results)
    )
    average_loss = (
        sum(result["packet_loss_percent"] for result in results) / len(results)
    )
    average_utilization = (
        sum(result["utilization_percent"] for result in results) / len(results)
    )
    busiest_link = max(results, key=lambda result: result["utilization_percent"])
    slowest_link = max(results, key=lambda result: result["latency_ms"])
    lossiest_link = max(
        results, key=lambda result: result["packet_loss_percent"]
    )

    lines.append("-" * 68)
    lines.append("Overall Network Health Summary")
    lines.append("-" * 68)
    lines.append(
        f"Links analyzed: {len(results)} "
        f"({counts['HEALTHY']} HEALTHY, {counts['WARNING']} WARNING, "
        f"{counts['CRITICAL']} CRITICAL)"
    )
    lines.append(f"Average latency: {average_latency:.2f} ms")
    lines.append(f"Average packet loss: {average_loss:.2f}%")
    lines.append(f"Average bandwidth utilization: {average_utilization:.1f}%")
    lines.append(
        f"Potential bottleneck (highest utilization): "
        f"{busiest_link['server_name']} at "
        f"{busiest_link['utilization_percent']:.1f}%"
    )
    lines.append(
        f"Highest latency: {slowest_link['server_name']} at "
        f"{slowest_link['latency_ms']:.2f} ms"
    )
    lines.append(
        f"Highest packet loss: {lossiest_link['server_name']} at "
        f"{lossiest_link['packet_loss_percent']:.2f}%"
    )
    lines.append(f"Overall network health: {overall_health(results)}")
    lines.append("")
    lines.append(
        "Note: all data in this report is simulated. The analyzer "
        "identifies potential bottlenecks from latency, packet loss, and "
        "utilization; it does not prove the root cause of a problem. "
        "Confirm findings with switch counters, interface errors, and "
        "live measurements before making changes."
    )
    return "\n".join(lines)


def main(argv=None):
    """Parse command-line arguments, analyze the data, print the report."""
    parser = argparse.ArgumentParser(
        description="AI Data Center Network Performance Analyzer "
        "(simulated data)"
    )
    parser.add_argument(
        "--input",
        default="sample_network_metrics.csv",
        help="Path to the CSV metrics file "
        "(default: sample_network_metrics.csv).",
    )
    parser.add_argument("--latency-warning-ms", type=float, default=None)
    parser.add_argument("--latency-critical-ms", type=float, default=None)
    parser.add_argument(
        "--packet-loss-warning-percent", type=float, default=None
    )
    parser.add_argument(
        "--packet-loss-critical-percent", type=float, default=None
    )
    parser.add_argument(
        "--utilization-warning-percent", type=float, default=None
    )
    parser.add_argument(
        "--utilization-critical-percent", type=float, default=None
    )
    args = parser.parse_args(argv)

    thresholds = dict(DEFAULT_THRESHOLDS)
    for name in thresholds:
        override = getattr(args, name)
        if override is not None:
            thresholds[name] = override

    try:
        validate_thresholds(thresholds)
        links = load_metrics(args.input)
    except ValueError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 2

    results = analyze_links(links, thresholds)
    print(format_report(results, thresholds))
    return 0


if __name__ == "__main__":
    sys.exit(main())
