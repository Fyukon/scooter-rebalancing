"""Export benchmark V2 playback data from a ZIP of the pinned dataset."""

import argparse
from collections import defaultdict
from gzip import GzipFile
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import ModuleType
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
MANIFEST_SHA256 = "2d565e01863157d43734cd97a441672a9371c2cdd3b79d333221d0c687b72db6"
EVALUATOR_SHA256 = "20aafab6e95d3930856facebdc01c571ba0c60bfcc03573743e2cca2ec432e09"
# SHA-256 of the concatenated raw digests of the official greedy files in manifest order.
GREEDY_SOLUTIONS_SHA256 = "1f5d8367565a81d6a971025a7fc4c253e64666b7883aab1a854565ccde9cda5c"
METRICS = ("complete", "unmet_target", "distance_km", "makespan_minutes")
METHODS = ("team", "stops", "baseline", "greedy")
CASE_FIELDS = ("id", "period", "difficulty", "deadline_minutes", "nodes", "stations", "trucks", "events")
CASES_PER_SHARD = 25
MAX_SHARD_BYTES = 5_000_000


def _verified(data, expected, label):
    observed = sha256(data).hexdigest()
    if observed != expected:
        raise ValueError(f"{label}: expected SHA-256 {expected}, found {observed}")
    return data


def _read_inputs(archive):
    manifests = [name for name in archive.namelist() if name.rsplit("/", 1)[-1] == "manifest.json"]
    if len(manifests) != 1:
        raise ValueError("Expected one benchmark V2 manifest.json in the ZIP")
    manifest_name = manifests[0]
    prefix = manifest_name.removesuffix("manifest.json")
    manifest = json.loads(_verified(archive.read(manifest_name), MANIFEST_SHA256, manifest_name))
    rows = manifest["cases"]
    unique_count = len({row["id"] for row in rows})
    if manifest["version"] != 2 or unique_count != len(rows) or len(rows) != manifest["total_cases"]:
        raise ValueError("Invalid benchmark V2 manifest or repeated case ID")

    inputs = []
    greedy_digests = []
    for row in rows:
        case_name = prefix + row["file"]
        case = _verified(archive.read(case_name), row["sha256"], case_name)
        greedy = archive.read(f"{prefix}results/solutions/{row['id']}.greedy.json")
        greedy_digests.append(sha256(greedy).digest())
        inputs.append((row, case, greedy))
    _verified(b"".join(greedy_digests), GREEDY_SOLUTIONS_SHA256, "Archived greedy solution set")
    return prefix, inputs


def _load_evaluator(archive, prefix):
    name = prefix + "benchmark.py"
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


def _case_payload(evaluator, solve, row, case_data, baseline_data):
    case = json.loads(case_data)
    if any(case[key] != row[key] for key in ("id", "period", "difficulty")):
        raise ValueError(f"{row['file']}: case metadata differs from the manifest")
    evaluator.validate_case(case)
    saved_baseline = json.loads(baseline_data)
    try:
        solution, stops, decisions = solve(case)
    except ValueError as exc:
        solution, decisions = None, []
        team_run = stops_run = {"error": str(exc)}
    else:
        if "error" in solution:
            team_run, solution = solution, None
        else:
            team_run = _evaluate(evaluator, case, solution, explicit=True)
        stops_run = _evaluate(evaluator, case, stops, explicit=False)
    try:
        _, base_stops, _ = solve(case, optimize=False)
        base_run = _evaluate(evaluator, case, base_stops, explicit=False)
    except ValueError as exc:
        base_run = {"error": str(exc)}
    return {
        "case": _playback_case(case),
        "baseline": base_run,
        "team": team_run,
        "stops": stops_run,
        "greedy": _evaluate(evaluator, case, saved_baseline, explicit=False),
        "decisions": [d for d in decisions if d.get("kind") != "reassign"],
        "reassignments": [d for d in decisions if d.get("kind") == "reassign"],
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


def _stage_shard(stage, output, stem, shard):
    legacy_name = stem + ".bin"
    with BytesIO() as buffer:
        with GzipFile(filename=legacy_name, fileobj=buffer, mode="wb", mtime=0) as compressed:
            compressed.write(_json_bytes(shard))
        data = buffer.getvalue()
    size = len(data)
    if size >= MAX_SHARD_BYTES:
        raise ValueError(f"{legacy_name}: expected less than {MAX_SHARD_BYTES} bytes, got {size}")
    legacy = output / legacy_name
    if legacy.is_file() and legacy.read_bytes() == data:
        return legacy_name, size

    # A previous index can still refer to the old bytes, including after a failed export.
    filename = f"{stem}-{sha256(data).hexdigest()}.bin"
    (stage / filename).write_bytes(data)
    return filename, size


def _publish(inputs, evaluator, solve, output):
    groups = defaultdict(list)
    for item in inputs:
        groups[item[0]["difficulty"]].append(item)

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
                batch = cases[start:start + CASES_PER_SHARD]
                shard = {
                    row["id"]: _case_payload(evaluator, solve, row, case, baseline)
                    for row, case, baseline in batch
                }
                filename, size = _stage_shard(stage, output, f"{difficulty}-{number:02d}", shard)
                index.extend(_index_row(row, filename, shard[row["id"]]) for row, _, _ in batch)
                largest_shard = max(largest_shard, size)
                shard_count += 1

        (stage / "index.json").write_bytes(_json_bytes(index) + b"\n")
        output.mkdir(exist_ok=True)
        for path in stage.glob("*.bin"):
            path.replace(output / path.name)
        (stage / "index.json").replace(output / "index.json")

    print(f"{len(index)} cases, {shard_count} shards, largest shard {largest_shard:,} bytes")
    for method in METHODS:
        scores = [row["metrics"][method] for row in index]
        complete = sum(score.get("complete", False) for score in scores)
        errors = sum("error" in score for score in scores)
        print(f"{method}: {complete} complete, {len(scores) - complete - errors} incomplete, {errors} errors")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="Path to the official Benchmark V2 dataset ZIP")
    parser.add_argument("--output", type=Path, default=ROOT / "frontend" / "benchmarks")
    args = parser.parse_args()
    sys.path.insert(0, str(ROOT))
    from backend.benchmark_v2 import solve

    with args.archive.expanduser().open("rb") as source:
        zip_digest = sha256(source.read()).hexdigest()
        source.seek(0)
        with ZipFile(source) as archive:
            prefix, inputs = _read_inputs(archive)
            evaluator = _load_evaluator(archive, prefix)
            print(f"ZIP SHA-256: {zip_digest}")
            print(f"Evaluator SHA-256: {EVALUATOR_SHA256}")
            print(f"Manifest SHA-256: {MANIFEST_SHA256}")
            _publish(inputs, evaluator, solve, args.output.expanduser().resolve())


if __name__ == "__main__":
    main()
