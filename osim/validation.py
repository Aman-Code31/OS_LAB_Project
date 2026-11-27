"""Input validation. Every public function raises ValidationError with a clear
message instead of letting a raw KeyError/TypeError/ValueError escape."""
import json
from pathlib import Path

from .errors import DataFileError, ValidationError
from .models import BankerState, Process

MAX_PROCESSES = 200
MAX_TIME = 10 ** 6
MAX_FRAMES = 64
MAX_PAGE = 10 ** 4
MAX_REFS = 5000
MAX_RESOURCES = 20
MAX_DISK = 10 ** 6
MAX_REQUESTS = 2000


def to_int(value, name, lo=None, hi=None):
    """Convert to int (accepts '5', 5, 5.0; rejects bool, 5.5, 'abc')."""
    if isinstance(value, bool):
        raise ValidationError(f"{name}: boolean is not a valid integer")
    if isinstance(value, float):
        if not value.is_integer():
            raise ValidationError(f"{name}: '{value}' is not a whole number")
        value = int(value)
    elif isinstance(value, str):
        try:
            value = int(value.strip())
        except ValueError:
            raise ValidationError(f"{name}: '{value}' is not an integer") from None
    elif not isinstance(value, int):
        raise ValidationError(f"{name}: expected integer, got {type(value).__name__}")
    if lo is not None and value < lo:
        raise ValidationError(f"{name}: {value} is below the minimum {lo}")
    if hi is not None and value > hi:
        raise ValidationError(f"{name}: {value} exceeds the maximum {hi}")
    return value


def _need_list(value, name):
    if not isinstance(value, list):
        raise ValidationError(f"{name}: expected a list")
    return value


def _need_dict(value, name):
    if not isinstance(value, dict):
        raise ValidationError(f"{name}: expected an object/dictionary")
    return value


def load_json(path):
    p = Path(path)
    if not p.is_file():
        raise DataFileError(f"input file not found: {path}")
    try:
        with p.open(encoding="utf-8") as fh:
            return json.load(fh)
    except json.JSONDecodeError as exc:
        raise DataFileError(f"{path}: invalid JSON ({exc.msg} at line {exc.lineno})") from None
    except OSError as exc:
        raise DataFileError(f"{path}: cannot read ({exc.strerror})") from None


# ---------------- scheduling ----------------
def validate_processes(rows):
    rows = _need_list(rows, "processes")
    if not rows:
        raise ValidationError("processes: at least one process is required")
    if len(rows) > MAX_PROCESSES:
        raise ValidationError(f"processes: more than {MAX_PROCESSES} not supported")
    seen, out = set(), []
    for i, r in enumerate(rows, 1):
        r = _need_dict(r, f"process #{i}")
        for key in ("pid", "arrival", "burst"):
            if key not in r:
                raise ValidationError(f"process #{i}: missing field '{key}'")
        pid = str(r["pid"]).strip()
        if not pid:
            raise ValidationError(f"process #{i}: pid must not be empty")
        if pid in seen:
            raise ValidationError(f"process #{i}: duplicate pid '{pid}'")
        seen.add(pid)
        out.append(Process(
            pid,
            to_int(r["arrival"], f"{pid}.arrival", 0, MAX_TIME),
            to_int(r["burst"], f"{pid}.burst", 1, MAX_TIME),
            to_int(r.get("priority", 0), f"{pid}.priority", 0, 1000),
        ))
    return out


def validate_quantum(q):
    return to_int(q, "time quantum", 1, MAX_TIME)


# ---------------- memory ----------------
def validate_frames(n):
    return to_int(n, "frames", 1, MAX_FRAMES)


def validate_refs(refs):
    refs = _need_list(refs, "reference_string")
    if not refs:
        raise ValidationError("reference_string: must not be empty")
    if len(refs) > MAX_REFS:
        raise ValidationError(f"reference_string: longer than {MAX_REFS}")
    return [to_int(x, f"reference_string[{i}]", 0, MAX_PAGE) for i, x in enumerate(refs)]


def validate_sizes(values, name, lo=1):
    values = _need_list(values, name)
    if not values:
        raise ValidationError(f"{name}: must not be empty")
    return [to_int(v, f"{name}[{i}]", lo, MAX_TIME) for i, v in enumerate(values)]


# ---------------- deadlock ----------------
def _matrix(m, rows, cols, name):
    m = _need_list(m, name)
    if len(m) != rows:
        raise ValidationError(f"{name}: expected {rows} rows, got {len(m)}")
    out = []
    for i, row in enumerate(m):
        row = _need_list(row, f"{name}[{i}]")
        if len(row) != cols:
            raise ValidationError(f"{name}[{i}]: expected {cols} columns, got {len(row)}")
        out.append([to_int(v, f"{name}[{i}][{j}]", 0, MAX_TIME) for j, v in enumerate(row)])
    return out


def validate_banker(d):
    d = _need_dict(d, "banker")
    for key in ("available", "allocation"):
        if key not in d:
            raise ValidationError(f"banker: missing field '{key}'")
    avail = _need_list(d["available"], "available")
    m = len(avail)
    if not 1 <= m <= MAX_RESOURCES:
        raise ValidationError(f"available: 1..{MAX_RESOURCES} resource types required")
    available = [to_int(v, f"available[{j}]", 0, MAX_TIME) for j, v in enumerate(avail)]
    alloc_raw = _need_list(d["allocation"], "allocation")
    n = len(alloc_raw)
    if not 1 <= n <= MAX_PROCESSES:
        raise ValidationError("allocation: at least one process row required")
    allocation = _matrix(alloc_raw, n, m, "allocation")
    resources = d.get("resources") or [chr(ord("A") + j) if j < 26 else f"R{j}" for j in range(m)]
    resources = [str(r) for r in _need_list(resources, "resources")]
    if len(resources) != m:
        raise ValidationError("resources: names count must equal number of resource types")
    pids = [str(p) for p in _need_list(d.get("pids") or [f"P{i}" for i in range(n)], "pids")]
    if len(pids) != n or len(set(pids)) != n:
        raise ValidationError("pids: must be unique and match number of allocation rows")
    state = BankerState(pids, resources, available, allocation, [])
    if "max" in d:
        state.maximum = _matrix(d["max"], n, m, "max")
        for i in range(n):
            for j in range(m):
                if allocation[i][j] > state.maximum[i][j]:
                    raise ValidationError(
                        f"{pids[i]}: allocation of {resources[j]} exceeds its declared maximum")
    return state


def validate_request_vector(vec, m, name="request"):
    vec = _need_list(vec, name)
    if len(vec) != m:
        raise ValidationError(f"{name}: expected {m} values, got {len(vec)}")
    return [to_int(v, f"{name}[{j}]", 0, MAX_TIME) for j, v in enumerate(vec)]


def validate_detection(d):
    """Detection input: available, allocation, request matrices (no 'max' needed)."""
    d = _need_dict(d, "detection")
    if "request" not in d:
        raise ValidationError("detection: missing field 'request'")
    state = validate_banker({k: v for k, v in d.items() if k != "max"})
    request = _matrix(d["request"], len(state.pids), len(state.available), "request")
    return state, request


# ---------------- disk ----------------
def validate_disk(d):
    d = _need_dict(d, "disk")
    for key in ("disk_size", "head", "requests"):
        if key not in d:
            raise ValidationError(f"disk: missing field '{key}'")
    size = to_int(d["disk_size"], "disk_size", 2, MAX_DISK)
    head = to_int(d["head"], "head", 0, size - 1)
    reqs = _need_list(d["requests"], "requests")
    if not reqs:
        raise ValidationError("requests: at least one cylinder request required")
    if len(reqs) > MAX_REQUESTS:
        raise ValidationError(f"requests: more than {MAX_REQUESTS} not supported")
    reqs = [to_int(r, f"requests[{i}]", 0, size - 1) for i, r in enumerate(reqs)]
    direction = str(d.get("direction", "up")).lower()
    if direction not in ("up", "down"):
        raise ValidationError("direction: must be 'up' or 'down'")
    return size, head, reqs, direction
