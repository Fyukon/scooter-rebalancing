"""Export benchmark V2 playback data from the pinned official ZIP."""

import argparse
from collections import defaultdict
from gzip import GzipFile
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import ModuleType
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
ARCHIVE_SHA256 = "7dd6c9f8ff074483a3a477e8caa593c422783af6204f1bae64c200c528e63d7d"
EVALUATOR_SHA256 = "20aafab6e95d3930856facebdc01c571ba0c60bfcc03573743e2cca2ec432e09"
METRICS = ("complete", "unmet_target", "distance_km", "makespan_minutes")
METHODS = ("team", "stops", "greedy")
CASE_FIELDS = ("id", "period", "difficulty", "deadline_minutes", "nodes", "stations", "trucks", "events")
CASES_PER_SHARD = 25
MAX_SHARD_BYTES = 5_000_000
PREFIX = "benchmarks_v2/"


def _verified(data, expected, label):
    observed = sha256(data).hexdigest()
    if observed != expected:
        raise ValueError(f"{label}: expected SHA-256 {expected}, found {observed}")
    return data


def _load_evaluator(archive):
    name = PREFIX + "benchmark.py"
    evaluator = ModuleType("_official_benchmark_v2")
    evaluator.__file__ = f"{archive.filename}!/{name}"
    source = _verified(archive.read(name), EVALUATOR_SHA256, name)
    exec(compile(source, evaluator.__file__, "exec"), evaluator.__dict__)
    return evaluator


def _evaluate(evaluator, case, solution, *, explicit):
    try:
        evaluator.parse_routes(
            solution, {truck["id"] for truck in case["trucks"]},
            {station["id"] for station in case["stations"]},
        )
        for route in solution["routes"]:
            for stop in route["stops"]:
                if ("edge_ids" in stop) != explicit:
                    requirement = "include" if explicit else "omit"
                    raise ValueError(f"{route['truck_id']}: every stop must {requirement} edge_ids")
        return evaluator.evaluate(case, solution)
    except ValueError as exc:
        return {"error": str(exc)}


def _playback_case(case):
    # The browser only needs the selected traffic weights for this replay.
    period = case["period"]
    return {
        **{key: case[key] for key in CASE_FIELDS},
        "edges": [
            {**edge, "travel_minutes": {period: edge["travel_minutes"][period]}}
            for edge in case["edges"]
        ],
    }


def _case_payload(archive, evaluator, solve, row):
    case = json.loads(_verified(archive.read(PREFIX + row["file"]), row["sha256"], row["file"]))
    if any(case[key] != row[key] for key in ("id", "period", "difficulty")):
        raise ValueError(f"{row['file']}: case metadata differs from the manifest")
    evaluator.validate_case(case)
    saved_baseline = json.loads(archive.read(f"{PREFIX}results/solutions/{row['id']}.greedy.json"))
    try:
        solution, stops, decisions = solve(case)
    except ValueError as exc:
        solution, decisions = None, []
        team_run = stops_run = {"error": str(exc)}
    else:
        team_run = _evaluate(evaluator, case, solution, explicit=True)
        stops_run = _evaluate(evaluator, case, stops, explicit=False)
    return {
        "case": _playback_case(case),
        "team": team_run,
        "stops": stops_run,
        "greedy": _evaluate(evaluator, case, saved_baseline, explicit=False),
        "decisions": decisions,
        "solution": solution,
    }


def _json_bytes(value):
    return json.dumps(value, separators=(",", ":"), allow_nan=False).encode("utf-8")


def _index_row(row, filename, payload):
    return {
        **{key: row[key] for key in ("id", "period", "difficulty")},
        "shard": filename,
        "metrics": {
            method: payload[method] if "error" in payload[method] else {
                metric: payload[method][metric] for metric in METRICS
            }
            for method in METHODS
        },
    }


def _publish(archive, evaluator, solve, output):
    manifest_data = archive.read(PREFIX + "manifest.json")
    manifest = json.loads(manifest_data)
    rows = manifest["cases"]
    unique_count = len({row["id"] for row in rows})
    if manifest["version"] != 2 or unique_count != len(rows) or len(rows) != manifest["total_cases"]:
        raise ValueError("Invalid benchmark V2 manifest or repeated case ID")

    groups = defaultdict(list)
    for row in rows:
        groups[row["difficulty"]].append(row)

    output.parent.mkdir(parents=True, exist_ok=True)
    # Keep an in-progress default export outside the frontend copied by the hosted build.
    stage_parent = ROOT if output.parent == ROOT / "frontend" else output.parent
    with TemporaryDirectory(prefix="benchmark-v2-", dir=stage_parent) as temp:
        stage = Path(temp)
        index = []
        largest_shard = 0
        shard_count = 0
        for difficulty, cases in groups.items():
            for number, start in enumerate(range(0, len(cases), CASES_PER_SHARD), start=1):
                filename = f"{difficulty}-{number:02d}.bin"
                shard = {}
                for row in cases[start:start + CASES_PER_SHARD]:
                    payload = _case_payload(archive, evaluator, solve, row)
                    shard[row["id"]] = payload
                    index.append(_index_row(row, filename, payload))
                path = stage / filename
                with GzipFile(path, "wb", mtime=0) as compressed:
                    compressed.write(_json_bytes(shard))
                size = path.stat().st_size
                if size >= MAX_SHARD_BYTES:
                    raise ValueError(f"{filename}: expected less than {MAX_SHARD_BYTES} bytes, got {size}")
                largest_shard = max(largest_shard, size)
                shard_count += 1

        (stage / "index.json").write_bytes(_json_bytes(index) + b"\n")
        output.mkdir(exist_ok=True)
        for path in stage.glob("*.bin"):
            path.replace(output / path.name)
        (stage / "index.json").replace(output / "index.json")

    print(f"ZIP SHA-256: {ARCHIVE_SHA256}")
    print(f"Evaluator SHA-256: {EVALUATOR_SHA256}")
    print(f"Manifest SHA-256: {sha256(manifest_data).hexdigest()}")
    print(f"{len(index)} cases, {shard_count} shards, largest shard {largest_shard:,} bytes")
    for method in METHODS:
        scores = [row["metrics"][method] for row in index]
        complete = sum(score.get("complete", False) for score in scores)
        errors = sum("error" in score for score in scores)
        print(f"{method}: {complete} complete, {len(scores) - complete - errors} incomplete, {errors} errors")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="Path to the official benchmarks_v2.zip")
    parser.add_argument("--output", type=Path, default=ROOT / "frontend" / "benchmarks")
    args = parser.parse_args()
    sys.path.insert(0, str(ROOT))
    from backend.benchmark_v2 import solve

    with args.archive.expanduser().open("rb") as source:
        _verified(source.read(), ARCHIVE_SHA256, "Benchmark ZIP")
        source.seek(0)
        with ZipFile(source) as archive:
            _publish(archive, _load_evaluator(archive), solve, args.output.expanduser().resolve())


if __name__ == "__main__":
    main()
