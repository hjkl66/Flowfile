"""Re-lay a saved Flowfile flow so the data flow reads in one direction.

The layered layout Flowfile writes when it saves a flow puts every node on one
long row: a 17-node chain ends up 3000 px wide and the canvas is mostly empty
horizontal scrolling. This offers two packings that keep the reading order
obvious:

``wrap`` (default)
    Rows of N, every row left to right. Only the one edge that wraps to the next
    row runs backwards, so the flow reads like wrapped text.

``columns``
    Text-column order: fill a column top to bottom, then continue at the top of
    the next column. Every edge runs either downward or rightward, but a long
    chain jumps back up once per column, which crosses the whole canvas.

``layers``
    Left to right by dependency depth: a node sits one column right of its
    deepest parent, and nodes of equal depth stack vertically. Edges only ever
    run rightward. Best when the flow has parallel branches; a pure chain still
    becomes one wide row.

``snake``
    Rows of N, reversing every other row. Compact, but odd rows run right to
    left, which makes the direction hard to follow - kept for comparison only.

Only ``x_position`` / ``y_position`` lines are rewritten; every other byte of the
file is left alone.

    python tools/relayout_flow.py flow.yaml [more.yaml ...] [--mode wrap] [--per-row 6]

Open the flow again after running this: core keeps an open flow in memory, so a
browser reload alone still shows the old coordinates.
"""

from __future__ import annotations

import argparse
import math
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


def wrap_positions(order: list[int], per_row: int, dx: int, dy: int) -> dict[int, tuple[int, int]]:
    """Rows of N, left to right, no reversal: reads like wrapped text."""
    positions: dict[int, tuple[int, int]] = {}
    for index, node_id in enumerate(order):
        row, col = divmod(index, per_row)
        positions[node_id] = (col * dx, row * dy)
    return positions


def column_positions(order: list[int], per_col: int, dx: int, dy: int) -> dict[int, tuple[int, int]]:
    """Text-column order: top to bottom, then the next column, never reversing."""
    positions: dict[int, tuple[int, int]] = {}
    for index, node_id in enumerate(order):
        col, row = divmod(index, per_col)
        positions[node_id] = (col * dx, row * dy)
    return positions


def depth_positions(nodes: list[dict], dx: int, dy: int) -> dict[int, tuple[int, int]]:
    """Left to right by dependency depth; equal depths stack vertically."""
    by_id = {node["id"]: node for node in nodes}
    depth: dict[int, int] = {}

    def of(node_id: int, seen: frozenset[int] = frozenset()) -> int:
        if node_id in depth:
            return depth[node_id]
        if node_id in seen:                      # a cycle: break here
            return 0
        parents = (_parents(by_id[node_id]) & set(by_id)) - {node_id}
        depth[node_id] = 0 if not parents else 1 + max(of(p, seen | {node_id}) for p in parents)
        return depth[node_id]

    for node_id in by_id:
        of(node_id)

    rows: dict[int, int] = {}
    positions: dict[int, tuple[int, int]] = {}
    for node_id in sorted(by_id, key=lambda i: (depth[i], i)):
        row = rows.get(depth[node_id], 0)
        rows[depth[node_id]] = row + 1
        positions[node_id] = (depth[node_id] * dx, row * dy)
    return positions


def snake_positions(order: list[int], cols: int, dx: int, dy: int) -> dict[int, tuple[int, int]]:
    positions: dict[int, tuple[int, int]] = {}
    for index, node_id in enumerate(order):
        row, col = divmod(index, cols)
        if row % 2:
            col = cols - 1 - col
        positions[node_id] = (col * dx, row * dy)
    return positions


def relayout(path: Path, mode: str, size: int, dx: int, dy: int) -> str:
    text = path.read_text(encoding="utf-8")
    flow = yaml.safe_load(text)
    order = topological_order(flow["nodes"])
    if mode == "layers":
        positions = depth_positions(flow["nodes"], dx, dy)
    elif mode == "snake":
        positions = snake_positions(order, size, dx, dy)
    elif mode == "columns":
        positions = column_positions(order, size, dx, dy)
    else:
        positions = wrap_positions(order, size, dx, dy)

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
    cols = len({x for x, _ in positions.values()})
    rows = len({y for _, y in positions.values()})
    return f"{path.name}: {len(positions)} 节点 → {width}×{height} px（{cols} 列 × {rows} 行，{mode}）"


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="把流程排成方向清晰的布局。")
    parser.add_argument("flows", nargs="+", type=Path)
    parser.add_argument("--mode", choices=("wrap", "columns", "layers", "snake"), default="wrap")
    parser.add_argument("--per-row", type=int, default=6, help="wrap / snake 每行节点数，也是 columns 每列节点数")
    parser.add_argument("--dx", type=int, default=340)
    parser.add_argument("--dy", type=int, default=260)
    args = parser.parse_args(argv)

    if args.per_row < 1:
        parser.error("--per-row must be at least 1")
    for flow_path in args.flows:
        print(relayout(flow_path, args.mode, args.per_row, args.dx, args.dy))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
