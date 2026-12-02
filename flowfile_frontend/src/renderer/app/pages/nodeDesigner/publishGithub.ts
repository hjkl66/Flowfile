// Helpers for the in-app "Publish on GitHub" flow: error-code copy, device-poll
// cadence, fork-retry budget, and the Create-PR gate. No axios import so it
// unit-tests as a plain module; the copy itself lives in the i18n catalogue.

import i18n from "../../i18n";

export const GITHUB_ERROR_MESSAGES: Record<string, string> = {
  GITHUB_NOT_CONFIGURED: "publishGithub.errors.GITHUB_NOT_CONFIGURED",
  GITHUB_NOT_CONNECTED: "publishGithub.errors.GITHUB_NOT_CONNECTED",
  GITHUB_TOKEN_INVALID: "publishGithub.errors.GITHUB_TOKEN_INVALID",
  DEVICE_EXPIRED: "publishGithub.errors.DEVICE_EXPIRED",
  DEVICE_DENIED: "publishGithub.errors.DEVICE_DENIED",
  VERSION_NOT_INCREMENTED: "publishGithub.errors.VERSION_NOT_INCREMENTED",
  GITHUB_RATE_LIMITED: "publishGithub.errors.GITHUB_RATE_LIMITED",
  GITHUB_API_ERROR: "publishGithub.errors.GITHUB_API_ERROR",
  NODE_NOT_FOUND: "publishGithub.errors.NODE_NOT_FOUND",
};

export function describeGithubError(code: string, fallback = ""): string {
  const key = GITHUB_ERROR_MESSAGES[code];
  if (key) return i18n.global.t(key);
  return fallback || i18n.global.t("publishGithub.errors.unknown");
}

export const DEVICE_POLL_MIN_INTERVAL_SEC = 5;
export const SLOW_DOWN_BUMP_SEC = 5;

// Next device-flow poll delay. The backend already returns the bumped interval on
// slow_down; honor it, but floor slow_down at the protocol's minimum back-off.
export function nextPollDelayMs(currentIntervalSec: number, status: string): number {
  const interval = currentIntervalSec > 0 ? currentIntervalSec : DEVICE_POLL_MIN_INTERVAL_SEC;
  if (status === "slow_down") {
    return Math.max(interval, DEVICE_POLL_MIN_INTERVAL_SEC + SLOW_DOWN_BUMP_SEC) * 1000;
  }
  return interval * 1000;
}

export const FORK_RETRY_DELAY_MS = 3000;
export const FORK_RETRY_MAX = 20;

export interface CanCreatePrState {
  hasErrors: boolean;
  checking: boolean;
  connected: boolean;
  confirmed: boolean;
  publishing: boolean;
}

export function canCreatePr(state: CanCreatePrState): boolean {
  return (
    state.connected && state.confirmed && !state.hasErrors && !state.checking && !state.publishing
  );
}

export const PR_SUCCESS_MESSAGES: Record<string, string> = {
  created: "publishGithub.pr.created",
  updated: "publishGithub.pr.updated",
  // Old-core skew: pre-"updated" backends still report already_open.
  already_open: "publishGithub.pr.alreadyOpen",
};

export function prSuccessMessage(status: string): string {
  return i18n.global.t(PR_SUCCESS_MESSAGES[status] ?? PR_SUCCESS_MESSAGES.created);
}

// Strict semver only (the Publishing panel enforces X.Y.Z); non-semver input → null.
function parseSemver(version: string): [number, number, number] | null {
  const match = /^(\d+)\.(\d+)\.(\d+)$/.exec(version.trim());
  if (!match) return null;
  return [Number(match[1]), Number(match[2]), Number(match[3])];
}

export function semverGt(a: string, b: string): boolean {
  const pa = parseSemver(a);
  const pb = parseSemver(b);
  if (!pa || !pb) return false;
  for (let i = 0; i < 3; i++) {
    if (pa[i] !== pb[i]) return pa[i] > pb[i];
  }
  return false;
}

export const README_TEMPLATE = `## What it does

Describe what this node does and when to reach for it.

## Inputs

Describe the expected input table(s) and columns.

## Settings

Describe each setting and how it changes the output.
`;

// Insert-template action: fills an empty README, appends the sections otherwise.
export function withReadmeTemplate(current: string): string {
  const trimmed = current.trim();
  return trimmed ? `${trimmed}\n\n${README_TEMPLATE}` : README_TEMPLATE;
}

export interface OpenPrSummary {
  number: number;
  version: string;
}

// Copy for the "you already have an open PR" note in the GitHub card; null = no note.
export function openPrNotice(
  prs: OpenPrSummary[],
  currentVersion: string,
): { text: string; matchesCurrent: boolean } | null {
  if (!prs.length) return null;
  const match = prs.find((p) => p.version === currentVersion);
  if (match) {
    return {
      text: i18n.global.t("publishGithub.openPr.matchesCurrent", {
        number: match.number,
        version: match.version,
      }),
      matchesCurrent: true,
    };
  }
  const other = prs[0];
  return {
    text: i18n.global.t("publishGithub.openPr.other", {
      version: other.version,
      number: other.number,
      current: currentVersion,
    }),
    matchesCurrent: false,
  };
}

export type BumpLevel = "patch" | "minor" | "major";

export function bumpSemver(version: string, level: BumpLevel): string | null {
  const parsed = parseSemver(version);
  if (!parsed) return null;
  const [major, minor, patch] = parsed;
  if (level === "major") return `${major + 1}.0.0`;
  if (level === "minor") return `${major}.${minor + 1}.0`;
  return `${major}.${minor}.${patch + 1}`;
}
