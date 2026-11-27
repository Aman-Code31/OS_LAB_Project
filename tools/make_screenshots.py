#!/usr/bin/env python3
"""Render terminal-style screenshots (PNG) from the captured output traces.

Run after `./run.sh demo`.  Each screenshot is a faithful image of real program
output stored in outputs/traces/ (nothing is typed in by hand).
"""
import shutil
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
import matplotlib

ROOT = Path(__file__).resolve().parent.parent
TR, OUT, CH = ROOT / "outputs" / "traces", ROOT / "screenshots", ROOT / "outputs" / "charts"
FONT = Path(matplotlib.get_data_path()) / "fonts" / "ttf" / "DejaVuSansMono.ttf"
BOLD = Path(matplotlib.get_data_path()) / "fonts" / "ttf" / "DejaVuSansMono-Bold.ttf"

# (screenshot name, trace file, first line, last line (exclusive; None=end), title)
SHOTS = [
    ("01_main_menu_session", "10_menu_session.txt", 0, 50, "Interactive menu (scripted session, incl. invalid input)"),
    ("02_cpu_scheduling", "01_cpu_scheduling.txt", 0, 44, "CPU scheduling - FCFS / SJF / SRTF with Gantt charts"),
    ("03_cpu_comparison", "01_cpu_scheduling.txt", -14, None, "CPU scheduling - comparison summary"),
    ("04_page_replacement", "02_memory_page_replacement.txt", -12, None, "Memory - page replacement summary"),
    ("05_belady_anomaly", "03_memory_belady.txt", 0, None, "Memory - Belady's anomaly"),
    ("06_partition_allocation", "04_memory_allocation.txt", 0, 40, "Memory - partition allocation strategies"),
    ("07_bankers_algorithm", "05_deadlock_banker.txt", 0, 40, "Deadlock - Banker's algorithm"),
    ("08_deadlock_detection", "06_deadlock_detection.txt", 0, None, "Deadlock - detection"),
    ("09_disk_scheduling", "07_disk_scheduling.txt", 0, 40, "Storage - disk scheduling"),
    ("10_full_analysis_tables", "08_full_analysis.txt", 4, 50, "Analysis - comparison tables"),
    ("11_validation_errors", "09_validation_errors.txt", 0, 40, "Reliability - invalid input handling"),
    ("12_bash_snapshot", "11_system_snapshot.txt", 0, None, "Bash integration - live system snapshot"),
    ("13_bash_log_summary", "13_log_summary.txt", 0, None, "Bash integration - activity-log summary"),
    ("14_unit_tests", "14_tests.txt", -16, None, "Testing - unit-test results"),
]
CHARTS = ["sched_avg_waiting", "sched_gantt_textbook", "sched_rr_quantum_time",
          "mem_faults_high_locality", "mem_belady", "disk_total_movement"]


def render(lines, title, path):
    f, fb = ImageFont.truetype(str(FONT), 15), ImageFont.truetype(str(BOLD), 15)
    lh, pad, top = 20, 18, 40
    w = min(max(len(l) for l in lines) if lines else 40, 140) * 9 + 2 * pad
    w = max(w, 640)
    img = Image.new("RGB", (w, top + lh * len(lines) + pad), "#1e1f22")
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, w, 30], fill="#2d2f33")
    for i, c in enumerate(("#ff5f56", "#ffbd2e", "#27c93f")):
        d.ellipse([12 + i * 22, 9, 24 + i * 22, 21], fill=c)
    d.text((90, 7), title, font=fb, fill="#c9ccd1")
    for i, line in enumerate(lines):
        col = "#e6e6e6"
        if line.startswith("$"):
            col = "#7ee787"
        elif line.startswith(("Error", "  !", "ERROR")) or "FAIL" in line:
            col = "#ff7b72"
        elif line.startswith("==") or line.startswith("RESULT") or line.endswith("ok") or line == "OK":
            col = "#79c0ff"
        d.text((pad, top + i * lh), line.rstrip()[:140], font=f, fill=col)
    img.save(path)


def main():
    OUT.mkdir(exist_ok=True)
    for name, trace, a, b, title in SHOTS:
        src = TR / trace
        if not src.is_file():
            print(f"skip {name}: {trace} missing (run ./run.sh demo first)")
            continue
        lines = src.read_text(encoding="utf-8").splitlines()
        sel = lines[a:b] if b is not None else lines[a:]
        sel = [l.replace(str(ROOT) + "/", "") for l in sel]
        render(sel, title, OUT / f"{name}.png")
        print("wrote", OUT / f"{name}.png")
    for c in CHARTS:
        if (CH / f"{c}.png").is_file():
            shutil.copy(CH / f"{c}.png", OUT / f"chart_{c}.png")
            print("copied chart", c)


if __name__ == "__main__":
    sys.exit(main())
