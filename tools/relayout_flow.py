"""Re-lay a saved Flowfile flow into a compact snake grid.

The layered layout Flowfile writes when it saves a flow puts every node on one
long row: a 17-node chain ends up 3000 px wide and the canvas is mostly empty
horizontal scrolling. This walks the flow in topological order and wraps it into
a grid, reversing every other row so the wiring keeps flowing forward.

Only ``x_position`` / ``y_position`` lines are rewritten; every other byte of the
file is left alone.

    python tools/relayout_flow.py flow.yaml [more.yaml ...] [--cols N] [--dx PX] [--dy PX]

Open the flow again after running this: core keeps an open flow in memory, so a
browser reload alone still shows the old coordinates.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import yaml

EDGE_FIELDS = ("left_input_id", "right_input_id")


def _parents(node: dict) -> set[int]:
    parents = {v for v in (node.get("input_ids") or []) if isinstance(v, int)}
    for field in EDGE_FIELDS:
        value = node.get(field)
        if isinstance(value, int):
            parents.add(value)
    return parents


def topological_order(nodes: list[dict]) -> list[int]:
    """Node ids with every parent before its children; input order breaks ties."""
    by_id = {node["id"]: node for node in nodes}
    children = {node_id: [] for node_id in by_id}
    indegree = {}
    for node_id, node in by_id.items():
        parents = _parents(node) & set(by_id)
        indegree[node_id] = len(parents)
        for parent in parents:
            children[parent].append(node_id)

    ready = sorted(node_id for node_id, count in indegree.items() if count == 0)
    order: list[int] = []
    while ready:
        current = ready.pop(0)
        order.append(current)
        for child in sorted(children[current]):
            indegree[child] -= 1
            if indegree[child] == 0:
                ready.append(child)

    order.extend(node_id for node_id in by_id if node_id not in order)
    return order


def grid_positions(order: list[int], cols: int, dx: int, dy: int) -> dict[int, tuple[int, int]]:
    positions: dict[int, tuple[int, int]] = {}
    for index, node_id in enumerate(order):
        row, col = divmod(index, cols)
        if row % 2:
            col = cols - 1 - col
        positions[node_id] = (col * dx, row * dy)
    return positions


def relayout(path: Path, cols: int, dx: int, dy: int) -> str:
    text = path.read_text(encoding="utf-8")
    flow = yaml.safe_load(text)
    positions = grid_positions(topological_order(flow["nodes"]), cols, dx, dy)

    lines: list[str] = []
    current: int | None = None
    for line in text.splitlines(keepends=True):
        match = re.match(r"^- id:\s*(\d+)\s*$", line)
        if match:
            current = int(match.group(1))
        elif current is not None and re.match(r"^\s+x_position:", line):
            line = re.sub(r"x_position:\s*\S+", f"x_position: {positions[current][0]}", line)
        elif current is not None and re.match(r"^\s+y_position:", line):
            line = re.sub(r"y_position:\s*\S+", f"y_position: {positions[current][1]}", line)
        lines.append(line)

    path.write_text("".join(lines), encoding="utf-8")
    width = max(x for x, _ in positions.values()) + dx
    height = max(y for _, y in positions.values()) + dy
    return f"{path.name}: {len(positions)} 节点 → {width}×{height} px（{cols} 列）"


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="把流程排成紧凑的蛇形网格。")
    parser.add_argument("flows", nargs="+", type=Path)
    parser.add_argument("--cols", type=int, default=5)
    parser.add_argument("--dx", type=int, default=340)
    parser.add_argument("--dy", type=int, default=260)
    args = parser.parse_args(argv)

    if args.cols < 1:
        parser.error("--cols must be at least 1")
    for flow_path in args.flows:
        print(relayout(flow_path, args.cols, args.dx, args.dy))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
