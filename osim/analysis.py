"""Phase-3 analysis engine: runs every algorithm on common datasets, builds
comparison tables (txt + csv), labelled charts and auto-generated observations."""
import json
import random
from pathlib import Path

from . import deadlock, memory, reporting as rp, scheduler, storage
from .logger import get_logger
from .models import Process
from .validation import (load_json, validate_banker, validate_detection, validate_disk,
                         validate_processes, validate_refs, validate_sizes)

log = get_logger("analysis")
ROOT = Path(__file__).resolve().parent.parent


# ------------------------------ common datasets ------------------------------
def sched_datasets(data_dir):
    base = validate_processes(load_json(data_dir / "processes.json")["processes"])
    convoy = [Process("LONG", 0, 50, 5)] + [Process(f"S{i}", i, 2 + i % 3, 1 + i % 4)
                                            for i in range(1, 9)]
    rnd = random.Random(42)
    rand = [Process(f"R{i}", rnd.randint(0, 30), rnd.randint(1, 15), rnd.randint(0, 9))
            for i in range(1, 21)]
    return {"Textbook mix": base, "Convoy effect": convoy, "Random-20": rand}


def page_datasets(data_dir):
    base = validate_refs(load_json(data_dir / "memory.json")["reference_string"])
    rnd = random.Random(7)
    uniform = [rnd.randint(0, 19) for _ in range(200)]
    local, ws = [], list(range(5))
    for i in range(200):
        if i % 40 == 0:
            start = rnd.randint(0, 15)
            ws = list(range(start, start + 5))
        local.append(rnd.randint(0, 19) if rnd.random() < 0.1 else rnd.choice(ws))
    return {"Textbook": base, "Uniform random": uniform, "High locality": local}


def disk_datasets(data_dir):
    size, head, reqs, d = validate_disk(load_json(data_dir / "disk.json"))
    rnd = random.Random(11)
    rand = [rnd.randint(0, 199) for _ in range(50)]
    clus = [rnd.randint(95, 125) for _ in range(40)] + [rnd.randint(0, 199) for _ in range(10)]
    return {"Textbook": (size, head, reqs, d), "Random-50": (200, 100, rand, "up"),
            "Clustered-50": (200, 100, clus, "up")}


# ----------------------------------- sections -----------------------------------
def analyse_scheduling(data_dir, out, quantum=4):
    sections, obs, summary = [], [], {}
    wt, tat, rt = {}, {}, {}
    for name, procs in sched_datasets(data_dir).items():
        results = scheduler.run_all(procs, quantum)
        rows = [r.summary_row() for r in results]
        hdr = ["Algorithm", "Avg WT", "Avg TAT", "Avg RT", "CPU util", "Throughput", "Ctx sw"]
        sections.append(rp.format_table(hdr, rows, f"[Scheduling] dataset: {name} "
                                        f"({len(procs)} processes, RR q={quantum})"))
        rp.write_csv(out / "reports" / f"scheduling_{_slug(name)}.csv", hdr, rows)
        for r in results:
            wt.setdefault(r.algorithm, []).append(round(r.avg_waiting, 2))
            tat.setdefault(r.algorithm, []).append(round(r.avg_turnaround, 2))
            rt.setdefault(r.algorithm, []).append(round(r.avg_response, 2))
        best_wt = min(results, key=lambda r: r.avg_waiting)
        best_rt = min(results, key=lambda r: r.avg_response)
        worst_wt = max(results, key=lambda r: r.avg_waiting)
        most_cs = max(results, key=lambda r: r.context_switches)
        obs.append(f"Scheduling / {name}: lowest average waiting time = {best_wt.algorithm} "
                   f"({best_wt.avg_waiting:.2f}), highest = {worst_wt.algorithm} "
                   f"({worst_wt.avg_waiting:.2f}); best response = {best_rt.algorithm} "
                   f"({best_rt.avg_response:.2f}); most context switches = {most_cs.algorithm} "
                   f"({most_cs.context_switches}).")
        summary[name] = {r.algorithm: {"avg_wt": round(r.avg_waiting, 3),
                                       "avg_tat": round(r.avg_turnaround, 3),
                                       "avg_rt": round(r.avg_response, 3),
                                       "ctx": r.context_switches} for r in results}
    cats = list(sched_datasets(data_dir))
    ch = out / "charts"
    rp.chart_grouped_bars(cats, wt, ch / "sched_avg_waiting.png",
                          "Average waiting time by algorithm", "Time units (lower is better)")
    rp.chart_grouped_bars(cats, tat, ch / "sched_avg_turnaround.png",
                          "Average turnaround time by algorithm", "Time units (lower is better)")
    rp.chart_grouped_bars(cats, rt, ch / "sched_avg_response.png",
                          "Average response time by algorithm", "Time units (lower is better)")
    base = sched_datasets(data_dir)["Textbook mix"]
    rp.chart_gantt(scheduler.run_all(base, quantum), ch / "sched_gantt_textbook.png",
                   "Gantt charts - textbook mix")
    # round-robin quantum sweep on the random dataset
    rand = sched_datasets(data_dir)["Random-20"]
    qs = list(range(1, 11))
    sweep = [scheduler.round_robin(rand, q) for q in qs]
    rp.chart_lines(qs, {"Avg waiting": [r.avg_waiting for r in sweep],
                        "Avg response": [r.avg_response for r in sweep]},
                   ch / "sched_rr_quantum_time.png", "Round Robin: effect of time quantum",
                   "Time quantum", "Time units")
    rp.chart_lines(qs, {"Context switches": [r.context_switches for r in sweep]},
                   ch / "sched_rr_quantum_switches.png", "Round Robin: context-switch overhead",
                   "Time quantum", "Context switches")
    rows = [[q, f"{r.avg_waiting:.2f}", f"{r.avg_response:.2f}", r.context_switches]
            for q, r in zip(qs, sweep)]
    sections.append(rp.format_table(["Quantum", "Avg WT", "Avg RT", "Ctx sw"], rows,
                                    "[Scheduling] Round Robin quantum sweep (Random-20)"))
    obs.append(f"Round Robin: raising the quantum from 1 to 10 cuts context switches from "
               f"{sweep[0].context_switches} to {sweep[-1].context_switches} but response time "
               f"rises from {sweep[0].avg_response:.2f} to {sweep[-1].avg_response:.2f}.")
    return sections, obs, summary


def analyse_memory(data_dir, out):
    sections, obs, summary = [], [], {}
    ch = out / "charts"
    maxf = 8
    for name, refs in page_datasets(data_dir).items():
        series = {a.upper(): memory.fault_curve(refs, a, maxf) for a in memory.PAGE_ALGOS}
        rows = [[f] + [series[a][f - 1] for a in series] for f in range(1, maxf + 1)]
        hdr = ["Frames"] + list(series)
        sections.append(rp.format_table(hdr, rows, f"[Memory] page faults - {name} "
                                        f"({len(refs)} references)"))
        rp.write_csv(out / "reports" / f"pagefaults_{_slug(name)}.csv", hdr, rows)
        rp.chart_lines(list(range(1, maxf + 1)), series, ch / f"mem_faults_{_slug(name)}.png",
                       f"Page faults vs frames - {name}", "Number of frames", "Page faults")
        at4 = {a: series[a][3] for a in series}
        best = min(at4, key=at4.get)
        obs.append(f"Memory / {name}: with 4 frames, {best} has the fewest faults ({at4[best]}); "
                   f"LRU={at4['LRU']}, FIFO={at4['FIFO']}, Clock={at4['CLOCK']}, OPT={at4['OPT']}.")
        summary[name] = {a: series[a] for a in series}
    bel = validate_refs(load_json(data_dir / "memory.json")["belady_reference_string"])
    fi, lr = memory.fault_curve(bel, "fifo", 7), memory.fault_curve(bel, "lru", 7)
    rp.chart_lines(list(range(1, 8)), {"FIFO": fi, "LRU": lr}, ch / "mem_belady.png",
                   "Belady's anomaly (reference string 1,2,3,4,1,2,5,...)", "Number of frames",
                   "Page faults")
    anomalies = [f + 1 for f in range(1, 7) if fi[f] > fi[f - 1]]
    obs.append(f"Belady's anomaly: FIFO faults go {fi[2]} -> {fi[3]} when frames increase 3 -> 4 "
               f"(anomaly at frame counts {anomalies}); LRU never increases ({lr}).")
    # contiguous allocation
    cfg = load_json(data_dir / "memory.json")
    sets = {"Textbook": (validate_sizes(cfg["partitions"], "partitions"),
                         validate_sizes(cfg["process_sizes"], "process_sizes")),
            "Larger mix": ([150, 50, 400, 120, 300, 80, 600, 220],
                           [90, 250, 40, 310, 130, 500, 70, 210])}
    util = {}
    for name, (parts, sizes) in sets.items():
        res = memory.allocate_all(parts, sizes)
        rows = [[r.strategy, len(sizes) - len(r.unallocated), len(r.unallocated),
                 r.internal_fragmentation, r.external_fragmentation, f"{r.utilization:.1f}%"]
                for r in res]
        sections.append(rp.format_table(
            ["Strategy", "Placed", "Failed", "Internal frag", "External frag", "Mem util"], rows,
            f"[Memory] fixed-partition allocation - {name}"))
        for r in res:
            util.setdefault(r.strategy, []).append(round(r.utilization, 1))
        top = max(res, key=lambda r: (len(sizes) - len(r.unallocated), r.utilization))
        obs.append(f"Allocation / {name}: {top.strategy} placed the most processes "
                   f"({len(sizes) - len(top.unallocated)}/{len(sizes)}) at {top.utilization:.1f}% utilisation.")
    rp.chart_grouped_bars(list(sets), util, ch / "mem_alloc_utilization.png",
                          "Memory utilisation by allocation strategy", "Utilisation % (higher is better)")
    return sections, obs, summary


def analyse_deadlock(data_dir, out):
    cfg = load_json(data_dir / "deadlock.json")
    state = validate_banker(cfg["banker"])
    safety = deadlock.banker_safety(state)
    sections = [rp.safety_report(state, safety)]
    rows = []
    for rq in cfg["banker"].get("requests", []):
        r = deadlock.banker_request(state, rq["pid"], rq["request"])
        rows.append([rq["pid"], rq["request"], "GRANTED" if r.granted else "DENIED", r.reason])
    sections.append(rp.format_table(["Process", "Request", "Decision", "Reason"], rows,
                                    "[Deadlock] Banker's resource-request decisions"))
    drows = []
    for sc in cfg["detection_scenarios"]:
        st, req = validate_detection(sc)
        d = deadlock.detect_deadlock(st, req)
        drows.append([sc["name"], "DEADLOCK" if d.has_deadlock else "none",
                      ", ".join(d.deadlocked) or "-", ", ".join(d.finish_order)])
    sections.append(rp.format_table(["Scenario", "Result", "Deadlocked", "Finish order"], drows,
                                    "[Deadlock] detection algorithm"))
    rp.write_csv(out / "reports" / "deadlock_requests.csv",
                 ["process", "request", "decision", "reason"], rows)
    obs = [f"Deadlock: initial state is {'SAFE' if safety.safe else 'UNSAFE'} "
           f"(sequence {', '.join(safety.sequence)}); "
           f"{sum(r[2] == 'GRANTED' for r in rows)} of {len(rows)} sample requests were granted.",
           "Deadlock detection: " + "; ".join(f"{r[0]} -> {r[1]}" for r in drows) + "."]
    return sections, obs, {"safe": safety.safe, "sequence": safety.sequence}


def analyse_storage(data_dir, out):
    sections, obs, summary = [], [], {}
    ch = out / "charts"
    totals = {}
    for name, (size, head, reqs, d) in disk_datasets(data_dir).items():
        res = storage.run_all(head, reqs, size, d)
        rows = [[r.algorithm, r.total_movement, f"{r.avg_seek:.2f}"] for r in res]
        sections.append(rp.format_table(["Algorithm", "Total movement", "Avg seek/request"], rows,
                                        f"[Storage] {name} ({len(reqs)} requests, head={head}, "
                                        f"disk={size}, dir={d})"))
        rp.write_csv(out / "reports" / f"disk_{_slug(name)}.csv",
                     ["algorithm", "total_movement", "avg_seek"], rows)
        for r in res:
            totals.setdefault(r.algorithm, []).append(r.total_movement)
        best, worst = min(res, key=lambda r: r.total_movement), max(res, key=lambda r: r.total_movement)
        obs.append(f"Storage / {name}: {best.algorithm} moves the head least "
                   f"({best.total_movement}); {worst.algorithm} the most ({worst.total_movement}), "
                   f"i.e. {worst.total_movement / best.total_movement:.1f}x more.")
        summary[name] = {r.algorithm: r.total_movement for r in res}
        if name == "Textbook":
            rp.chart_disk_paths(res, ch / "disk_paths_textbook.png",
                                "Disk head movement - textbook request queue")
    rp.chart_grouped_bars(list(disk_datasets(data_dir)), totals, ch / "disk_total_movement.png",
                          "Total head movement by algorithm", "Cylinders (lower is better)")
    return sections, obs, summary


def _slug(s):
    return "".join(c.lower() if c.isalnum() else "_" for c in s).strip("_")


def run_all(out_dir=None, data_dir=None, quantum=4, echo=print):
    out = Path(out_dir or ROOT / "outputs")
    data = Path(data_dir or ROOT / "data")
    (out / "reports").mkdir(parents=True, exist_ok=True)
    log.info("full analysis started (data=%s out=%s)", data, out)
    all_sections, all_obs, summary = [], [], {}
    for key, fn in (("scheduling", lambda: analyse_scheduling(data, out, quantum)),
                    ("memory", lambda: analyse_memory(data, out)),
                    ("deadlock", lambda: analyse_deadlock(data, out)),
                    ("storage", lambda: analyse_storage(data, out))):
        sec, obs, summ = fn()
        all_sections += sec
        all_obs += obs
        summary[key] = summ
        echo(f"--- {key} analysis complete ---")
    text = "\n\n".join(all_sections)
    (out / "reports" / "analysis_tables.txt").write_text(text + "\n", encoding="utf-8")
    md = ["# OSim analysis report (auto-generated)", "", "## Observations", ""]
    md += [f"- {o}" for o in all_obs]
    md += ["", "## Charts", ""]
    md += [f"![{p.stem}](../charts/{p.name})" for p in sorted((out / "charts").glob("*.png"))]
    (out / "reports" / "analysis_report.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    (out / "reports" / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    log.info("full analysis finished: %d tables, %d observations", len(all_sections), len(all_obs))
    return text, all_obs
