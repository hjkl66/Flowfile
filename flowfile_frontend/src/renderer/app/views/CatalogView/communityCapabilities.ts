// Plain-language mapping of a community node's risk_flags (produced by the
// backend AST security scanner) into the capability chips shown in the consent
// dialog. Extracted from the dialog component so it is unit-testable without a
// DOM mount (@vue/test-utils is not a dependency).

import i18n from "../../i18n";

export interface CapabilityLine {
  flag: string;
  label: string;
  description: string;
}

// Keyed by the scanner's risk_flag ids. Unknown flags fall through to a generic
// line so a newly-added backend flag is still surfaced, never silently dropped.
const CAPABILITY_KEYS: Record<string, string> = {
  network: "network",
  fs_write: "fsWrite",
  fs_read: "fsRead",
  subprocess: "subprocess",
  env_read: "envRead",
  dynamic_code: "dynamicCode",
  secrets: "secrets",
  serialization: "serialization",
};

export function capabilityLines(riskFlags: string[]): CapabilityLine[] {
  return riskFlags.map((flag) => {
    const key = CAPABILITY_KEYS[flag];
    return {
      flag,
      label: key ? i18n.global.t(`communityCapabilities.${key}.label`) : flag,
      description: key
        ? i18n.global.t(`communityCapabilities.${key}.description`)
        : i18n.global.t("communityCapabilities.generic"),
    };
  });
}

export function noCapabilitiesNote(): string {
  return i18n.global.t("communityCapabilities.none");
}

export function environmentNote(environment: "local" | "kernel"): string {
  return i18n.global.t(
    environment === "kernel" ? "communityCapabilities.envKernel" : "communityCapabilities.envLocal",
  );
}

/** First 12 hex chars of the pinned node sha256, matching the receipt short form. */
export function shortSha(sha256: string): string {
  return (sha256 ?? "").slice(0, 12);
}
