// Execution locations as the Flow Settings dialog and node drawer offer them, with backend verdicts.

import i18n from "../i18n";
import type { ComputeBackend, HandshakeVerdict } from "../api/computeBackends.api";
import type { ExecutionLocation } from "../types";

export type BackendRow = Pick<ComputeBackend, "id" | "verdict">;

export interface ExecutionLocationOption {
  key: ExecutionLocation;
  label: string;
}

const LEGACY_LOCATIONS: ExecutionLocation[] = ["local", "remote"];

export function executionLocationLabel(location: ExecutionLocation): string {
  if (location === "local") return i18n.global.t("executionLocation.local");
  if (location === "remote") return i18n.global.t("executionLocation.remote");
  if (location === "auto") return i18n.global.t("executionLocation.auto");
  return location;
}

/** A name a verdict's `absent` holds, in words: a plugin as it is, "python" as core's Python functions. */
export function absentLabel(name: string): string {
  return name === "python" ? i18n.global.t("executionLocation.pythonFunctions") : name;
}

/** A bounded picker label; capability names and diagnostics belong in the selected backend's details. */
export function verdictSummary(verdict: HandshakeVerdict | null): string {
  if (!verdict) return i18n.global.t("executionLocation.notChecked");
  if (!verdict.ok || !verdict.backend) {
    return verdict.backend
      ? i18n.global.t("executionLocation.notAccepted")
      : i18n.global.t("compute.hsFailed");
  }
  const unavailable = Object.keys(verdict.absent).length;
  if (unavailable) return i18n.global.t("executionLocation.limited", { n: unavailable });
  return verdict.differences.length
    ? i18n.global.t("compute.hsWithDifferences")
    : i18n.global.t("executionLocation.compatible");
}

function withVerdicts(
  keys: ExecutionLocation[],
  rows: BackendRow[],
  label: (key: ExecutionLocation) => string,
): ExecutionLocationOption[] {
  const verdicts = new Map(rows.map((row) => [row.id, row.verdict]));
  return keys.map((key) => ({
    key,
    label: verdicts.has(key)
      ? `${label(key)} · ${verdictSummary(verdicts.get(key) ?? null)}`
      : label(key),
  }));
}

/**
 * "auto" and the configured backends, then the flow's own value when neither; never "local". A flow core answers
 * as "local" or "remote" (the compute protocol off) gets that pair.
 */
export function executionLocationOptions(
  current: ExecutionLocation,
  rows: BackendRow[],
): ExecutionLocationOption[] {
  if (LEGACY_LOCATIONS.includes(current)) {
    return LEGACY_LOCATIONS.map((key) => ({ key, label: executionLocationLabel(key) }));
  }
  const keys = ["auto", ...rows.map((row) => row.id)];
  if (!keys.includes(current)) keys.push(current);
  return withVerdicts(keys, rows, executionLocationLabel);
}

export function nodeExecutionLocationLabel(location: ExecutionLocation): string {
  if (location === "auto") return i18n.global.t("executionLocation.autoNode");
  if (location === "worker") return i18n.global.t("executionLocation.defaultWorker");
  if (location === "local") return i18n.global.t("executionLocation.local");
  return location;
}

/** A backend id as a badge names it: the built-in worker as "default worker", any other as it is. */
export function backendName(id: string): string {
  return id === "worker" ? i18n.global.t("executionLocation.backendWorkerName") : id;
}

/** A backend id inside a sentence: "the default worker", or `backend "<id>"` for any other. */
export function backendInSentence(id: string): string {
  return id === "worker"
    ? i18n.global.t("executionLocation.backendWorkerSentence")
    : i18n.global.t("executionLocation.backendOther", { id });
}

/** "auto", "worker" and the configured backends, then the node's own value ("local" only as that). */
export function nodeExecutionLocationOptions(
  current: ExecutionLocation,
  rows: BackendRow[],
): ExecutionLocationOption[] {
  const keys = ["auto", "worker", ...rows.map((row) => row.id)];
  if (!keys.includes(current)) keys.push(current);
  return withVerdicts(keys, rows, nodeExecutionLocationLabel);
}

export function scheduleBackendLabel(backend: string): string {
  if (backend === "") return "The flow's own setting";
  if (backend === "worker") return "Default worker";
  return backend;
}

/** A schedule's "Runs on": the flow's own setting (""), the default worker, the configured backends, then its own. */
export function scheduleBackendOptions(
  current: string,
  rows: BackendRow[],
): ExecutionLocationOption[] {
  const keys = ["", "worker", ...rows.map((row) => row.id).filter((id) => id !== "worker")];
  if (!keys.includes(current)) keys.push(current);
  return withVerdicts(keys, rows, scheduleBackendLabel);
}
