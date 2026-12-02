import i18n from "../../i18n";
import type { HandshakeVerdict } from "../../api/computeBackends.api";

export type StatusTone = "neutral" | "success" | "warning" | "error";

/** A one-line status for a folded card or row header. */
export interface StatusSummary {
  tone: StatusTone;
  label: string;
}

export interface HandshakeStatus extends StatusSummary {
  icon: string;
}

/** A verdict's status pill: not checked, refused, accepted with limitations or differences, or a match. */
export function handshakeStatus(verdict: HandshakeVerdict | null | undefined): HandshakeStatus {
  if (!verdict) {
    return {
      tone: "neutral",
      icon: "fa-regular fa-circle",
      label: i18n.global.t("compute.hsNotChecked"),
    };
  }
  if (!verdict.ok || !verdict.backend) {
    return {
      tone: "error",
      icon: "fa-solid fa-circle-xmark",
      label: verdict.backend
        ? i18n.global.t("compute.hsRefused")
        : i18n.global.t("compute.hsFailed"),
    };
  }
  const unavailable = Object.keys(verdict.absent ?? {}).length > 0;
  if (unavailable || verdict.differences.length) {
    return {
      tone: "warning",
      icon: "fa-solid fa-triangle-exclamation",
      label: unavailable
        ? i18n.global.t("compute.hsWithLimitations")
        : i18n.global.t("compute.hsWithDifferences"),
    };
  }
  return {
    tone: "success",
    icon: "fa-solid fa-circle-check",
    label: i18n.global.t("compute.hsMatches"),
  };
}

/** A worker's versions as label and value, leaving out any it did not report. */
export function versionRows(verdict: HandshakeVerdict | null | undefined): [string, string][] {
  const backend = verdict?.backend;
  const rows: [string, string | undefined][] = [
    ["Flowfile", backend?.app_version],
    ["Polars", backend?.polars_version],
    ["Python", backend?.python_version],
    ["Platform", backend?.platform],
  ];
  return rows.filter((row): row is [string, string] => !!row[1]?.trim());
}
