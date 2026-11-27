"""Presentation layer: text tables, ASCII Gantt, CSV export and matplotlib charts.
Charts are optional - if matplotlib is missing, text output still works."""
import csv
from pathlib import Path

from .logger import get_logger
from .scheduler import IDLE

log = get_logger("reporting")

try:  # optional dependency
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    HAVE_MPL = True
except Exception:  # pragma: no cover
    HAVE_MPL = False

# validated categorical palette (blue, orange, aqua, yellow, magenta, green)
SERIES = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300"]
INK, MUTED, GRID = "#0b0b0b", "#52514e", "#e4e3df"


# ------------------------------- text output -------------------------------
def format_table(headers, rows, title=None):
    rows = [[str(c) for c in r] for r in rows]
    widths = [max(len(str(h)), *(len(r[i]) for r in rows)) if rows else len(str(h))
              for i, h in enumerate(headers)]
    line = "+" + "+".join("-" * (w + 2) for w in widths) + "+"
    fmt = lambda cells: "| " + " | ".join(str(c).ljust(w) for c, w in zip(cells, widths)) + " |"
    out = ([title] if title else []) + [line, fmt(headers), line] + [fmt(r) for r in rows] + [line]
    return "\n".join(out)


def gantt_text(gantt):
    bar, ticks = "|", ""
    for pid, s, e in gantt:
        w = max(len(pid) + 2, 5)
        bar += pid.center(w) + "|"
        ticks += str(s).ljust(w + 1)
    ticks += str(gantt[-1][2])
    return bar + "\n" + ticks


def write_csv(path, headers, rows):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(headers)
        w.writerows(rows)
    log.info("wrote %s", path)
    return path


def schedule_report(res):
    rows = [[m.pid, m.arrival, m.burst, m.priority, m.start, m.completion,
             m.turnaround, m.waiting, m.response] for m in res.metrics]
    rows.append(["AVG", "", "", "", "", "", f"{res.avg_turnaround:.2f}",
                 f"{res.avg_waiting:.2f}", f"{res.avg_response:.2f}"])
    t = format_table(["PID", "Arr", "Burst", "Pri", "Start", "Done", "TAT", "WT", "RT"], rows,
                     f"== {res.algorithm} ==")
    return (f"{t}\nGantt chart:\n{gantt_text(res.gantt)}\n"
            f"CPU utilisation {res.cpu_utilization:.1f}% | throughput {res.throughput:.3f}/unit "
            f"| context switches {res.context_switches}")


def page_report(res, show_steps=True):
    out = [f"== {res.algorithm} with {res.frames} frames =="]
    if show_steps:
        rows = [[s.page] + [("-" if f is None else f) for f in s.frames] +
                ["FAULT" if s.fault else "hit", "" if s.evicted is None else s.evicted]
                for s in res.steps]
        out.append(format_table(["Ref"] + [f"F{i + 1}" for i in range(res.frames)] +
                                ["Result", "Evicted"], rows))
    out.append(f"Faults={res.faults} Hits={res.hits} Fault rate={res.fault_rate:.1f}% "
               f"Hit ratio={res.hit_ratio:.1f}%")
    return "\n".join(out)


def alloc_report(res):
    rows = []
    for i, size in enumerate(res.sizes):
        a = res.assignment[i]
        rows.append([f"Proc{i + 1}", size, "NOT ALLOCATED" if a is None else f"Partition {a + 1}",
                     "-" if a is None else res.partitions[a], "-" if a is None else res.partitions[a] - size])
    t = format_table(["Process", "Size", "Placed in", "Part. size", "Internal frag"], rows,
                     f"== {res.strategy} ==")
    free = ", ".join(f"{i + 1}({res.partitions[i]})" for i in res.free_partitions) or "none"
    return (f"{t}\nInternal frag={res.internal_fragmentation} | External frag="
            f"{res.external_fragmentation} | Utilisation={res.utilization:.1f}% | "
            f"Free partitions: {free}")


def safety_report(state, res):
    need = state.need
    rows = [[p, " ".join(map(str, a)), " ".join(map(str, m)), " ".join(map(str, n))]
            for p, a, m, n in zip(state.pids, state.allocation, state.maximum, need)]
    out = [format_table(["Process", "Allocation", "Max", "Need"], rows,
                        f"Resources {state.resources}  Available={state.available}")]
    for k, tr in enumerate(res.trace, 1):
        out.append(f"  step {k}: {tr['pid']} need={tr['need']} <= work={tr['work_before']} "
                   f"-> finishes, work becomes {tr['work_after']}")
    out.append("RESULT: SAFE  sequence <" + ", ".join(res.sequence) + ">" if res.safe
               else "RESULT: UNSAFE  (only " + (", ".join(res.sequence) or "no process") + " can finish)")
    return "\n".join(out)


def disk_report(res, size):
    return (f"== {res.algorithm} ==\nPath: {' -> '.join(map(str, res.path))}\n"
            f"Total head movement = {res.total_movement} cylinders | "
            f"avg seek per request = {res.avg_seek:.2f}")


# --------------------------------- charts ---------------------------------
def _style(ax, title, xlabel, ylabel):
    ax.set_title(title, loc="left", fontsize=12, color=INK, fontweight="bold")
    ax.set_xlabel(xlabel, color=MUTED)
    ax.set_ylabel(ylabel, color=MUTED)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(GRID)
    ax.tick_params(colors=MUTED)


def _save(fig, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(path, dpi=130, facecolor="#fcfcfb")
    plt.close(fig)
    log.info("chart saved %s", path)
    return path


def chart_gantt(results, path, title="CPU scheduling Gantt charts"):
    if not HAVE_MPL:
        return None
    pids = sorted({p for r in results for p, _, _ in r.gantt if p != IDLE})
    color = {p: SERIES[i % len(SERIES)] for i, p in enumerate(pids)}
    fig, axes = plt.subplots(len(results), 1, figsize=(10, 1.25 * len(results) + 1.2), sharex=True)
    axes = [axes] if len(results) == 1 else axes
    for ax, r in zip(axes, results):
        for p, s, e in r.gantt:
            if p == IDLE:
                continue
            ax.barh(0, e - s, left=s, color=color[p], edgecolor="#fcfcfb", linewidth=2, height=0.7)
            if e - s >= 1:
                ax.text((s + e) / 2, 0, p, ha="center", va="center", color="white",
                        fontsize=8, fontweight="bold")
        ax.set_yticks([])
        ax.set_ylabel(r.algorithm, rotation=0, ha="right", va="center", color=INK, fontsize=9)
        for s in ("top", "right", "left"):
            ax.spines[s].set_visible(False)
        ax.spines["bottom"].set_color(GRID)
        ax.tick_params(colors=MUTED)
    axes[-1].set_xlabel("Time units", color=MUTED)
    axes[0].set_title(title, loc="left", fontsize=12, fontweight="bold", color=INK)
    return _save(fig, path)


def chart_grouped_bars(categories, series, path, title, ylabel, xlabel=""):
    """series: {name: [values per category]}"""
    if not HAVE_MPL:
        return None
    fig, ax = plt.subplots(figsize=(9, 4.6))
    n = len(series)
    width = 0.8 / n
    for k, (name, vals) in enumerate(series.items()):
        xs = [i + (k - (n - 1) / 2) * width for i in range(len(categories))]
        bars = ax.bar(xs, vals, width=width * 0.9, label=name, color=SERIES[k % len(SERIES)])
        for b, v in zip(bars, vals):
            ax.text(b.get_x() + b.get_width() / 2, b.get_height(), f"{v:g}", ha="center",
                    va="bottom", fontsize=7, color=MUTED)
    ax.set_xticks(range(len(categories)))
    ax.set_xticklabels(categories)
    _style(ax, title, xlabel, ylabel)
    ax.legend(frameon=False, fontsize=8, ncol=min(n, 6), loc="upper center",
              bbox_to_anchor=(0.5, -0.12) if xlabel else (0.5, -0.08))
    return _save(fig, path)


def chart_lines(x, series, path, title, xlabel, ylabel, integer_x=True):
    if not HAVE_MPL:
        return None
    fig, ax = plt.subplots(figsize=(8, 4.6))
    for k, (name, ys) in enumerate(series.items()):
        c = SERIES[k % len(SERIES)]
        ax.plot(x, ys, color=c, linewidth=2, marker="o", markersize=5,
                markeredgecolor="#fcfcfb", markeredgewidth=1.5, label=name)
    _style(ax, title, xlabel, ylabel)
    if integer_x:
        ax.set_xticks(list(x))
    ax.legend(frameon=False, fontsize=8, loc="upper right")
    return _save(fig, path)


def chart_disk_paths(results, path, title="Disk head movement"):
    """Small multiples: one panel per algorithm, shared y axis (no overlapping lines)."""
    if not HAVE_MPL:
        return None
    cols = 3
    rows = (len(results) + cols - 1) // cols
    fig, axes = plt.subplots(rows, cols, figsize=(11, 3.2 * rows), sharey=True)
    axes = list(axes.flat)
    for ax, r in zip(axes, results):
        ax.plot(range(len(r.path)), r.path, color=SERIES[0], linewidth=2, marker="o",
                markersize=4, markeredgecolor="#fcfcfb", markeredgewidth=1)
        ax.set_title(f"{r.algorithm}: {r.total_movement} cylinders", loc="left", fontsize=10,
                     color=INK, fontweight="bold")
        ax.grid(axis="y", color=GRID, linewidth=0.8)
        ax.set_axisbelow(True)
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
        for sp in ("left", "bottom"):
            ax.spines[sp].set_color(GRID)
        ax.tick_params(colors=MUTED, labelsize=8)
        ax.set_xlabel("Service step", color=MUTED, fontsize=8)
    for ax in axes[len(results):]:
        ax.set_visible(False)
    axes[0].set_ylabel("Cylinder", color=MUTED)
    fig.suptitle(title, x=0.01, ha="left", fontsize=12, fontweight="bold", color=INK)
    return _save(fig, path)
