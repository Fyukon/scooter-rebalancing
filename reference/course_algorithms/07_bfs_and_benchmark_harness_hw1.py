"""Reproducible local experiment for Assignment 1's report."""
import csv
import importlib.util
import io
import random
import statistics
import subprocess
import sys
import time
from collections import deque
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent
SEED = 20261104
COUNT = 1000
CELLS = {(x, y) for x in range(11) for y in range(11)}
spec = importlib.util.spec_from_file_location("solution", ROOT / "01_astar_online_replanning_hw1.py")
solution = importlib.util.module_from_spec(spec)
spec.loader.exec_module(solution)


def zones(enemies, active):
    blocked = set()
    for (x, y), kind in enemies.items():
        for row, column in CELLS:
            dx, dy = abs(row - x), abs(column - y)
            if kind == "A":
                danger = dx + dy <= 1
            elif kind == "D":
                danger = max(dx, dy) <= (0 if active else 1)
            else:
                danger = max(dx, dy) <= (1 if active else 2)
            if danger:
                blocked.add((row, column))
    return blocked


def make_maps(count, seed):
    rng = random.Random(seed)
    for _ in range(count):
        enemies = {}
        kinds = ["D"] * rng.randint(1, 2) + ["A"] * rng.randint(1, 2) + ["V"]
        for kind in kinds:
            candidates = sorted(CELLS - zones(enemies, False) - {(0, 0)})
            rng.shuffle(candidates)
            for position in candidates:
                if (0, 0) not in zones({position: kind}, False) and not (
                        zones({position: kind}, False) & enemies.keys()):
                    enemies[position] = kind
                    break
            else:
                raise RuntimeError("could not place enemy")
        safe = sorted(CELLS - zones(enemies, False) - {(0, 0)})
        eleven, blindfold, gate = rng.sample(safe, 3)
        yield eleven, blindfold, gate, enemies


def exact_distance(normal_blocked, active_blocked, eleven, blindfold, gate):
    start = (0, 0, False, False)
    queue = deque([(start, 0)])
    seen = {start}
    while queue:
        state, cost = queue.popleft()
        x, y, found, collected = state
        if (x, y) == gate and found:
            return cost
        current_blocked = active_blocked if found and collected else normal_blocked
        for dx, dy in solution.DIRECTIONS:
            nxt = (x + dx, y + dy)
            if nxt not in CELLS or nxt in current_blocked:
                continue
            next_state = (nxt[0], nxt[1], found or nxt == eleven,
                          collected or nxt == blindfold)
            if next_state not in seen:
                seen.add(next_state)
                queue.append((next_state, cost + 1))
    return -1


class Interactor:
    def __init__(self, variant, eleven, blindfold, gate, enemies):
        self.variant, self.eleven, self.blindfold, self.gate = variant, eleven, blindfold, gate
        self.enemies = enemies
        self.normal, self.active = zones(enemies, False), zones(enemies, True)
        self.position = (0, 0)
        self.found = self.collected = False
        self.result = None
        self.trace = []
        self.pending = ""
        self.replies = deque([f"{variant}\n", f"{eleven[0]} {eleven[1]}\n"])
        self.observe()

    def observe(self):
        blocked = self.active if self.found and self.collected else self.normal
        records = []
        x, y = self.position
        for pos in CELLS:
            if pos == self.position or max(abs(pos[0] - x), abs(pos[1] - y)) > self.variant:
                continue
            kind = self.enemies.get(pos)
            if kind is None and pos in blocked:
                kind = "P"
            if pos == self.eleven and not self.found:
                kind = "E"
            if pos == self.blindfold and not self.collected:
                kind = "B"
            if pos == self.gate and self.found:
                kind = "G"
            if kind is not None:
                records.append(f"{pos[0]} {pos[1]} {kind}\n")
        self.replies.append(f"{len(records)}\n")
        self.replies.extend(records)

    def readline(self):
        return self.replies.popleft()

    def write(self, text):
        self.pending += text
        return len(text)

    def flush(self):
        while "\n" in self.pending:
            line, self.pending = self.pending.split("\n", 1)
            fields = line.split()
            if fields[0] == "e":
                self.result = int(fields[1])
                continue
            x, y = int(fields[1]), int(fields[2])
            pos = (x, y)
            blocked = self.active if self.found and self.collected else self.normal
            assert pos in CELLS and solution.distance(self.position, pos) == 1
            assert pos not in blocked, f"unsafe move {pos}"
            newly_found = not self.found and pos == self.eleven
            self.position = pos
            self.found = self.found or pos == self.eleven
            self.collected = self.collected or pos == self.blindfold
            self.trace.append(pos)
            self.observe()
            if newly_found:
                self.replies.append(f"Let’s close the Gate! It is in {self.gate[0]} {self.gate[1]}\n")


def fmt(value):
    return "" if value is None else value


def main():
    output = ROOT / "report_data"
    output.mkdir(exist_ok=True)
    rows = []
    sample_maps = []
    rng = random.Random(SEED)
    for map_id, (eleven, blindfold, gate, enemies) in enumerate(make_maps(COUNT, SEED), 1):
        exact = exact_distance(zones(enemies, False), zones(enemies, True), eleven, blindfold, gate)
        for variant in (1, 2):
            interactor = Interactor(variant, eleven, blindfold, gate, enemies)
            start = time.perf_counter_ns()
            with patch("sys.stdin", interactor), patch("sys.stdout", interactor):
                answer = solution.run()
            elapsed = (time.perf_counter_ns() - start) / 1_000_000
            assert interactor.result == answer and not interactor.replies
            assert answer == exact, (map_id, variant, answer, exact)
            if exact >= 0:
                assert interactor.found and interactor.position == gate, (
                    f"map {map_id}, variant {variant}: solver did not reach the gate "
                    f"after finding Eleven (position {interactor.position}, gate {gate})"
                )
            status = "solved" if exact >= 0 else "unsolvable"
            rows.append({"map_id": map_id, "seed": SEED, "variant": variant,
                         "sight_radius": variant, "eleven": f"{eleven[0]},{eleven[1]}",
                         "blindfold": f"{blindfold[0]},{blindfold[1]}",
                         "gate": f"{gate[0]},{gate[1]}", "enemies": ";".join(
                             f"{k}:{v[0]},{v[1]}" for v, k in sorted(enemies.items())),
                         "optimal_length_bfs": exact, "reported_length": answer,
                         "actual_moves": len(interactor.trace),
                         "runtime_ms": f"{elapsed:.9f}", "outcome": status})
        if len(sample_maps) < 16 and exact < 0:
            sample_maps.append((map_id, eleven, blindfold, gate, dict(enemies), exact))
    with (output / "raw_results.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    (output / "unsolvable_samples.csv").write_text(
        "map_id,eleven,blindfold,gate,enemies\n" + "".join(
            f'{mid},{e[0]}:{e[1]},{b[0]}:{b[1]},{g[0]}:{g[1]},"' +
            ";".join(f"{kind}:{pos[0]}:{pos[1]}" for pos, kind in sorted(en.items())) + '"\n'
            for mid, e, b, g, en, _ in sample_maps))
    print(f"seed={SEED} maps={COUNT} runs={len(rows)}")
    for variant in (1, 2):
        subset = [r for r in rows if r["variant"] == variant]
        vals = [float(r["runtime_ms"]) for r in subset]
        counts = {name: sum(r["outcome"] == name for r in subset)
                  for name in ("solved", "unsolvable")}
        print(variant, counts, "mean", statistics.mean(vals), "median", statistics.median(vals),
              "mode", statistics.mode(vals), "pstdev", statistics.pstdev(vals),
              "verified_answers", len(subset))
    print("unsolvable_maps", sum(r["outcome"] == "unsolvable" for r in rows if r["variant"] == 1))
    print("unsolvable_sample_ids", [x[0] for x in sample_maps])


if __name__ == "__main__":
    main()
