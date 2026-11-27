"""End-to-end tests: CLI exit codes, file loading, Bash bridge, analysis pipeline."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from osim import analysis, bridge
from osim.errors import BridgeError, DataFileError
from osim.validation import load_json

ROOT = Path(__file__).resolve().parent.parent


def cli(*args):
    return subprocess.run([sys.executable, str(ROOT / "main.py"), *args], capture_output=True,
                          text=True, cwd=ROOT, timeout=60)


class TestCLI(unittest.TestCase):
    def test_TC61_valid_run_exit_zero(self):
        for a in (["schedule"], ["memory"], ["deadlock"], ["disk"], ["deadlock", "--mode", "detect"]):
            r = cli(*a)
            self.assertEqual(r.returncode, 0, r.stderr)

    def test_TC62_invalid_data_exit_two_no_traceback(self):
        for sub, f in (("schedule", "bad_processes"), ("disk", "bad_disk"),
                       ("deadlock", "bad_banker"), ("schedule", "corrupt")):
            r = cli(sub, "--input", f"data/invalid/{f}.json")
            self.assertEqual(r.returncode, 2)
            self.assertIn("Error:", r.stderr)
            self.assertNotIn("Traceback", r.stderr)

    def test_TC63_missing_file(self):
        r = cli("disk", "--input", "nope.json")
        self.assertEqual(r.returncode, 2)
        self.assertIn("not found", r.stderr)

    def test_TC64_bad_cli_option_values(self):
        self.assertEqual(cli("schedule", "--quantum", "0").returncode, 2)
        self.assertEqual(cli("memory", "--frames", "0").returncode, 2)
        self.assertEqual(cli("schedule", "--algo", "zzz").returncode, 2)

    def test_TC65_menu_survives_garbage_then_exits_cleanly(self):
        r = subprocess.run([sys.executable, str(ROOT / "main.py"), "menu"], input="9\nabc\n1\n0\n0\n",
                           capture_output=True, text=True, cwd=ROOT, timeout=60)
        self.assertEqual(r.returncode, 0)
        self.assertIn("not a menu option", r.stdout)
        self.assertIn("Goodbye", r.stdout)

    def test_TC66_menu_eof_exits_without_crash(self):
        r = subprocess.run([sys.executable, str(ROOT / "main.py"), "menu"], input="",
                           capture_output=True, text=True, cwd=ROOT, timeout=60)
        self.assertEqual(r.returncode, 0)
        self.assertNotIn("Traceback", r.stderr)


class TestFiles(unittest.TestCase):
    def test_TC67_load_json_errors(self):
        with self.assertRaises(DataFileError):
            load_json("does_not_exist.json")
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as fh:
            fh.write("{bad")
        with self.assertRaises(DataFileError):
            load_json(fh.name)

    def test_TC68_load_json_ok(self):
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as fh:
            json.dump({"a": 1}, fh)
        self.assertEqual(load_json(fh.name), {"a": 1})


class TestBash(unittest.TestCase):
    def test_TC69_sysinfo_json(self):
        snap = bridge.system_snapshot(3)
        for k in ("cpus", "mem_total_kb", "processes", "disk_total_kb"):
            self.assertIn(k, snap)
        self.assertGreaterEqual(snap["cpus"], 1)

    def test_TC70_sysinfo_rejects_bad_argument(self):
        with self.assertRaises(BridgeError):
            bridge.run_script("sysinfo.sh", "abc")

    def test_TC71_missing_script(self):
        with self.assertRaises(BridgeError):
            bridge.run_script("ghost.sh")

    def test_TC72_live_processes_become_valid_workload(self):
        procs = bridge.live_processes(4)
        self.assertTrue(1 <= len(procs) <= 4)
        for p in procs:
            self.assertGreaterEqual(p.burst, 1)
            self.assertGreaterEqual(p.arrival, 0)

    def test_TC73_run_sh_help_and_unknown(self):
        ok = subprocess.run(["bash", str(ROOT / "run.sh"), "help"], capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0)
        bad = subprocess.run(["bash", str(ROOT / "run.sh"), "bogus"], capture_output=True, text=True)
        self.assertEqual(bad.returncode, 2)


class TestAnalysisPipeline(unittest.TestCase):
    def test_TC74_full_analysis_generates_outputs(self):
        with tempfile.TemporaryDirectory() as out:
            text, obs = analysis.run_all(out_dir=out, echo=lambda *_: None)
            self.assertGreater(len(obs), 10)
            self.assertTrue((Path(out) / "reports" / "analysis_report.md").is_file())
            self.assertTrue((Path(out) / "reports" / "summary.json").is_file())
            if analysis.rp.HAVE_MPL:
                self.assertGreaterEqual(len(list((Path(out) / "charts").glob("*.png"))), 10)
            summary = json.loads((Path(out) / "reports" / "summary.json").read_text())
            sched = summary["scheduling"]["Textbook mix"]
            self.assertLessEqual(sched["SRTF"]["avg_wt"], sched["FCFS"]["avg_wt"])
            self.assertEqual(summary["deadlock"]["sequence"], ["P1", "P3", "P4", "P0", "P2"])


if __name__ == "__main__":
    unittest.main()
