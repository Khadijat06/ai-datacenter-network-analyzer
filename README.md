# AI Data Center Network Performance Analyzer

A beginner-friendly Python tool that analyzes **simulated** network metrics
for 10 GPU servers connected through a spine-leaf network, identifies
potential congestion and performance bottlenecks, and produces a readable
report with recommended troubleshooting actions.

> A Python-based tool that analyzes AI data center network performance,
> detects congestion, packet loss, high latency, and bandwidth bottlenecks
> using simulated network data.

**Important:** All data in this project is simulated. No real GPU servers,
switches, or AI workloads were tested.

## Project Overview

AI training jobs depend on GPU servers exchanging data quickly and
reliably. If the network between them is congested, lossy, or slow, the
GPUs spend time waiting instead of training.

This tool takes a CSV file of network metrics — latency, packet loss,
bandwidth capacity, and throughput for each GPU server link — and answers
three questions for every link:

1. Is latency too high?
2. Are packets being lost?
3. Is the link running out of bandwidth headroom?

Each link is classified as **HEALTHY**, **WARNING**, or **CRITICAL**, with a
plain-English finding and a recommended next step. The report ends with an
overall network health summary, including averages and the potential
bottleneck link.

## Why This Project Was Created

This is a portfolio project built to practice the fundamentals behind AI
infrastructure networking — latency, packet loss, bandwidth utilization,
congestion, and spine-leaf architecture — in a small program that is easy
to read, run, test, and explain. Simulated data makes that possible without
access to a real data center.

## Business Problem

AI data centers rely on fast, reliable communication between GPU servers.
Network congestion, packet loss, high latency, and bandwidth bottlenecks
can slow down AI training workloads and reduce infrastructure efficiency.
Because training jobs are synchronized, one slow or lossy link can hold up
many other servers, so finding potential problem links early matters.

## Target Users

- Network engineers
- AI infrastructure engineers
- Data center engineers
- Network operations teams
- Students learning data center networking concepts

## Proposed Solution

A lightweight, standard-library-only Python analyzer that:

- Reads simulated metrics for 10 GPU servers from a CSV file.
- Calculates bandwidth utilization for every link.
- Compares latency, packet loss, and utilization against configurable
  thresholds.
- Classifies each link as HEALTHY, WARNING, or CRITICAL.
- Prints a report with findings, recommended troubleshooting actions, and
  an overall health summary that highlights the potential bottleneck.

## Spine-Leaf Network Architecture

In a spine-leaf design, every leaf switch connects to every spine switch,
and servers connect only to leaf switches. This gives multiple equal paths
between servers and makes the network easier to scale than a traditional
three-tier design.

The simulated network has 10 GPU servers, 2 leaf switches, and 2 spine
switches. Each row in the sample data represents one server's link through
one leaf and one spine switch.

```mermaid
flowchart TD
    S1[Spine-01]
    S2[Spine-02]
    L1[Leaf-01]
    L2[Leaf-02]
    S1 --- L1
    S1 --- L2
    S2 --- L1
    S2 --- L2
    L1 --- G1[GPU-Server-01]
    L1 --- G2[GPU-Server-02]
    L1 --- G3[GPU-Server-03]
    L1 --- G4[GPU-Server-04]
    L1 --- G5[GPU-Server-05]
    L2 --- G6[GPU-Server-06]
    L2 --- G7[GPU-Server-07]
    L2 --- G8[GPU-Server-08]
    L2 --- G9[GPU-Server-09]
    L2 --- G10[GPU-Server-10]
```

## Networking Concepts in Simple English

- **Latency:** How long data takes to travel across the network, measured
  in milliseconds (ms). Lower is better. High latency means GPUs wait
  longer for data from other servers.
- **Packet loss:** The percentage of data packets that never arrive.
  Lost packets usually have to be sent again, which wastes time and
  bandwidth.
- **Bandwidth capacity:** The maximum data rate a link can carry, in
  gigabits per second (Gbps). Every simulated link here has a capacity of
  400 Gbps.
- **Throughput:** How much data is actually moving across the link, also
  in Gbps.
- **Bandwidth utilization:** Throughput as a percentage of capacity. At
  97% utilization, a link has almost no room left for extra traffic.
- **Congestion:** What happens when too much traffic wants to use a link
  at once. Queues build up, latency rises, and packets may be dropped.
- **Bottleneck:** The slowest or most saturated point that limits overall
  performance — in this report, the link with the highest utilization.
- **Spine-leaf architecture:** A data center design where leaf switches
  connect servers upward to spine switches, and every leaf connects to
  every spine, providing multiple paths and predictable performance.

## Technologies Used

- Python 3 (standard library only: `argparse`, `csv`, `pathlib`)
- CSV for the simulated metrics dataset
- `unittest` for automated tests
- Git and GitHub for version control

No frameworks, databases, cloud services, or paid APIs are used.

## How the Program Works

1. `load_metrics()` reads `sample_network_metrics.csv` and validates every
   row: required columns must exist, values must be numbers, latency and
   throughput cannot be negative, packet loss must be between 0 and 100,
   capacity must be greater than zero, and throughput cannot exceed
   capacity, and every value must be a finite number (`NaN` and infinity
  are rejected). Invalid data produces a clear error message, not a crash.
2. `calculate_bandwidth_utilization()` computes utilization for each link.
3. `classify_link()` compares latency, packet loss, and utilization with
   the thresholds and returns HEALTHY, WARNING, or CRITICAL, plus findings
   and recommended actions.
4. `format_report()` prints each link's results, then an overall summary:
   counts by status, average latency, average packet loss, average
   utilization, the potential bottleneck, and overall network health.

## Bandwidth Utilization Calculation

```text
Bandwidth utilization = (Throughput / Bandwidth capacity) x 100
```

Example from the sample data: GPU-Server-10 moves 388 Gbps on a 400 Gbps
link.

```text
(388 / 400) x 100 = 97.0% utilization
```

That link is nearly saturated, so the report flags it as a potential
bottleneck.

## Configurable Thresholds

| Metric | WARNING | CRITICAL |
| --- | --- | --- |
| Latency | > 2.00 ms | > 5.00 ms |
| Packet loss | > 0.10% | > 1.00% |
| Bandwidth utilization | >= 80% | >= 95% |

These defaults are illustrative values chosen for learning, not industry
standards:

- **Latency:** AI training traffic is sensitive to delay, so in this
  simulation a few milliseconds is already worth investigating.
- **Packet loss:** Even a small percentage can force retransmissions and
  stall synchronized training jobs, so the limits are deliberately strict.
- **Utilization:** Above 80% a link has little headroom for bursts of
  traffic; above 95% it is effectively saturated.

Every threshold can be changed from the command line, for example:

```bat
py network_analyzer.py --latency-warning-ms 1.5 --utilization-warning-percent 70
```

## Windows Execution Instructions

Requirements: Python 3. No third-party packages are needed.

1. Install Python 3 from [python.org](https://www.python.org/downloads/)
   and tick **"Add python.exe to PATH"** during installation.
2. Download or clone this repository, then open Command Prompt or
   PowerShell in the project folder.
3. Run the analyzer on the simulated dataset:

   ```bat
   py network_analyzer.py
   ```

4. Run it on a different CSV file or with custom thresholds:

   ```bat
   py network_analyzer.py --input my_metrics.csv --latency-critical-ms 4
   ```

5. Run the automated tests:

   ```bat
   py -m unittest test_network_analyzer.py -v
   ```

On Linux or macOS, use `python3` instead of `py`.

## Example Output

The full report is saved in [`sample_report.txt`](sample_report.txt) and
matches the actual program output. A shortened excerpt:

```text
[HEALTHY] GPU-Server-01 via Leaf-01 -> Spine-01
  Latency: 0.40 ms | Packet loss: 0.00% | Throughput: 210 / 400 Gbps (52.5% utilized)

[WARNING] GPU-Server-06 via Leaf-02 -> Spine-02
  Latency: 1.10 ms | Packet loss: 0.03% | Throughput: 345 / 400 Gbps (86.2% utilized)
  Finding: Possible congestion: 86.2% bandwidth utilization (warning threshold 80%).

[CRITICAL] GPU-Server-10 via Leaf-02 -> Spine-02
  Latency: 4.20 ms | Packet loss: 1.30% | Throughput: 388 / 400 Gbps (97.0% utilized)
  Finding: Link saturated: 97.0% bandwidth utilization (critical threshold 95%).
           This link is a potential bottleneck.

Overall Network Health Summary
Links analyzed: 10 (3 HEALTHY, 4 WARNING, 3 CRITICAL)
Average latency: 2.28 ms
Average packet loss: 0.57%
Average bandwidth utilization: 75.7%
Potential bottleneck (highest utilization): GPU-Server-10 at 97.0%
Overall network health: CRITICAL
```

All values above are simulated.

## Automated Testing Results

Tests are in `test_network_analyzer.py` and cover:

- Normal performance classified as HEALTHY.
- High latency at WARNING and CRITICAL levels.
- Packet loss at WARNING and CRITICAL levels.
- Congestion from high bandwidth utilization, and a saturated link.
- Bandwidth utilization calculations, including edge cases.
- Invalid input: missing file, missing columns, non-numeric values,
  negative latency, packet loss over 100%, throughput above capacity,
  duplicate servers, missing switch names, `NaN`/infinite values, and
  empty data.
- Threshold boundary conditions (for example, exactly 80% utilization
  is a WARNING and exactly 95% is CRITICAL) and invalid threshold
  configuration.
- Custom thresholds changing the classification.
- The sample dataset containing 10 GPU servers across 2 leaf and 2 spine
  switches, with the expected 3 HEALTHY / 4 WARNING / 3 CRITICAL result.

**Verified results:** all 28 automated tests pass, and
`sample_report.txt` was verified to match the actual program output.

## Expected Business Value

- **Faster triage:** One report shows which links deserve attention first,
  instead of checking every server manually.
- **Clearer communication:** HEALTHY / WARNING / CRITICAL summaries are
  easy to share with engineers and managers.
- **Better capacity conversations:** Utilization figures show where
  headroom is running out before links saturate completely.
- **Low cost:** The tool is free, needs no monitoring platform, and runs
  on an ordinary Windows computer.

These are expected benefits of analyzing metrics this way. No financial
savings or real-world performance improvements are claimed, because the
data is simulated.

## Project Limitations

- All data is simulated. No real GPU servers, switches, or AI workloads
  were tested, and results do not describe any real network.
- The analyzer identifies *potential* bottlenecks from three metrics. It
  does not prove root causes; real diagnosis also needs switch counters,
  interface error statistics, queue data, and live measurements.
- Each server is represented by a single link through one leaf and one
  spine switch. Real spine-leaf networks have multiple paths, load
  balancing, and technologies such as RDMA and congestion control that
  this project does not model.
- Thresholds are illustrative defaults, not industry standards, and
  should be tuned to a real environment before operational use.
- The tool analyzes a static CSV snapshot. It does not collect live
  telemetry, store history, or send alerts.

## Future Improvements

- Analyze metrics over time to spot trends instead of one snapshot.
- Add per-leaf and per-spine summaries to find overloaded switches.
- Support JSON input in addition to CSV.
- Export the report to a file or simple HTML page.
- Model multiple paths per server and simple load balancing.
- Add jitter and retransmission metrics.

## Repository Structure

```text
ai-datacenter-network-analyzer/
├── README.md                      Project documentation
├── network_analyzer.py            Main Python program
├── sample_network_metrics.csv     Simulated metrics for 10 GPU servers
├── sample_report.txt              Actual output from the sample data
├── test_network_analyzer.py       Automated tests
├── .gitignore                     Standard Python exclusions
└── LICENSE                        MIT License
```

## License

This project is released under the MIT License. See [`LICENSE`](LICENSE).
