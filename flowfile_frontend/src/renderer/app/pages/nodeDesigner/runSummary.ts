import i18n from "../../i18n";
import type { DryRunResponse } from "../../api/nodeDesigner";

export type RunTone = "idle" | "running" | "ok" | "error";

export interface RunSummary {
  tone: RunTone;
  text: string;
}

interface RunState {
  running: boolean;
  result: DryRunResponse | null;
  error: string | null;
}

const tr = (key: string, params: Record<string, unknown> = {}) => i18n.global.t(key, params);
const plural = (count: number, one: string, many: string) =>
  `${count} ${tr(count === 1 ? one : many)}`;
const rowCount = (count: number) =>
  plural(count, "nodeDesigner.wordRowOne", "nodeDesigner.wordRowMany");
const columnCount = (count: number) =>
  plural(count, "nodeDesigner.wordColumnOne", "nodeDesigner.wordColumnMany");
const sizeText = (rows: number, columns: number) => `${rowCount(rows)} · ${columnCount(columns)}`;

export interface OutputSummary extends RunSummary {
  name: string;
}

/** One line per declared output, in handle order, as each Output node on the graph shows it. */
export function outputSummaries(run: RunState, names: string[], count: number): OutputSummary[] {
  return Array.from({ length: count }, (_, index) => {
    const output =
      run.result?.outputs.find((candidate) => candidate.name === names[index]) ??
      run.result?.outputs[index];
    const name =
      count === 1
        ? tr("nodeDesigner.output")
        : names[index] || output?.name || `${tr("nodeDesigner.output")} ${index}`;
    if (run.running) return { name, tone: "running", text: tr("nodeDesigner.runRunning") };
    if (run.error || run.result?.error)
      return { name, tone: "error", text: tr("nodeDesigner.runFailed") };
    if (!run.result) return { name, tone: "idle", text: tr("nodeDesigner.runNotRun") };
    if (!output) return { name, tone: "idle", text: tr("nodeDesigner.runNoOutput") };
    return {
      name,
      tone: "ok",
      text: sizeText(output.row_count, output.columns.length),
    };
  });
}

/** One line for the last test run, as the result bar shows it. */
export function runSummary(run: RunState): RunSummary {
  if (run.running) return { tone: "running", text: tr("nodeDesigner.runRunning") };
  if (run.error || run.result?.error) return { tone: "error", text: tr("nodeDesigner.runFailed") };
  if (!run.result) return { tone: "idle", text: tr("nodeDesigner.runNotRun") };
  const outputs = run.result.outputs;
  if (!outputs.length) return { tone: "ok", text: tr("nodeDesigner.runNoOutput") };
  const first = outputs[0];
  const size = sizeText(first.row_count, first.columns.length);
  const outputsCount = plural(
    outputs.length,
    "nodeDesigner.wordOutputOne",
    "nodeDesigner.wordOutputMany",
  );
  return {
    tone: "ok",
    text:
      outputs.length === 1
        ? size
        : `${outputsCount} · ${tr("nodeDesigner.runFirstPrefix")} ${size}`,
  };
}
