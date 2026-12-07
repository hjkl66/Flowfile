// Pure presentation logic for the share-link report. No Vue/axios imports so it
// unit-tests as a plain module; every string it owns is an i18n key, so the
// caller renders it in the user's language.
import type { ShareLinkNodeReport, ShareLinkResponse } from "../../api/shareLink.api";

export type ShareLinkSeverity = "success" | "warning" | "error";

export interface ShareLinkSummary {
  okCount: number;
  placeholderCount: number;
  total: number;
  headlineKey: string;
  headlineParams: Record<string, number>;
  severity: ShareLinkSeverity;
}

/** An entry of the note list: either a key to translate or server text shown as-is. */
export type ShareLinkNote = { key: string; params?: Record<string, number> } | { text: string };

/** Beyond this the URL gets long enough that chat apps start truncating it. */
export const LONG_LINK_THRESHOLD = 8000;

export const PRIVACY_NOTE_KEY = "shareLinkDialog.privacyNote";
export const LONG_LINK_HINT_KEY = "shareLinkDialog.longLinkHint";
export const TOO_LARGE_HEADLINE_KEY = "shareLinkDialog.tooLargeHeadline";
export const TOO_LARGE_MESSAGE_KEY = "shareLinkDialog.tooLargeMessage";
export const READY_TO_SHARE_KEY = "shareLinkDialog.readyToShare";
export const PLACEHOLDER_HEADLINE_KEY = "shareLinkDialog.placeholdersHeadline";
export const DEFAULT_PLACEHOLDER_REASON_KEY = "shareLinkDialog.placeholderDefault";

/** Backend sentences that map one-to-one onto a message key. */
const BACKEND_TEXT_KEYS: Record<string, string> = {
  "Runs only in the full Flowfile app": "shareLinkDialog.reason.locked",
  "Not available in the browser version": "shareLinkDialog.reason.absent",
  "The browser catalog is a separate, per-browser store": "shareLinkDialog.reason.catalog",
  "Custom Python code does not travel in share links": "shareLinkDialog.reason.code",
  "Subflow inputs have no data source in the browser": "shareLinkDialog.reason.flowInput",
  "Only inner joins run identically in the browser": "shareLinkDialog.reason.joinInner",
  "The browser join keeps every column; this join renames or drops some":
    "shareLinkDialog.reason.joinSelect",
  "The browser select drops columns it does not list; this one keeps them":
    "shareLinkDialog.reason.selectKeep",
  "Advanced filter expressions are executable code and do not travel in share links":
    "shareLinkDialog.reason.filterAdvanced",
  "Two-output (pass/fail) filters are not available in the browser version":
    "shareLinkDialog.reason.filterSplit",
  "The browser version cannot read a whole directory": "shareLinkDialog.reason.readDir",
  "The browser formula node runs exactly one expression": "shareLinkDialog.reason.formulaSingle",
  "Per-group record IDs are not available in the browser version":
    "shareLinkDialog.reason.recordIdGroup",
  "This flow uses secondary output handles; those edges need an up-to-date browser app to load.":
    "shareLinkDialog.warning.handles",
  "Flow parameters do not travel in the link; the browser runs the values as configured.":
    "shareLinkDialog.warning.parameters",
};

/** Backend sentences that carry one value inside a fixed frame. */
const BACKEND_TEXT_PATTERNS: Array<{
  pattern: RegExp;
  key: string;
  params: string[];
}> = [
  {
    pattern: /^The browser group by has no '(.*)' aggregation$/,
    key: "shareLinkDialog.reason.groupAgg",
    params: ["agg"],
  },
  {
    pattern: /^The browser pivot has no '(.*)' aggregation$/,
    key: "shareLinkDialog.reason.pivotAgg",
    params: ["agg"],
  },
  {
    pattern: /^The browser version cannot read (.*) files$/,
    key: "shareLinkDialog.reason.readType",
    params: ["type"],
  },
  {
    pattern: /^The browser version cannot write (.*) files$/,
    key: "shareLinkDialog.reason.writeType",
    params: ["type"],
  },
  {
    pattern:
      /^Node (\d+) reads the local file '(.*)'\. The recipient has to supply that file in the browser\.$/,
    key: "shareLinkDialog.warning.localFile",
    params: ["node", "file"],
  },
];

/**
 * The key a backend sentence translates to, or null when it has no fixed shape
 * (a join-key divergence, say) and has to be shown as the server wrote it.
 */
export function backendTextKey(
  text: string,
): { key: string; params?: Record<string, string> } | null {
  const direct = BACKEND_TEXT_KEYS[text];
  if (direct) return { key: direct };
  for (const entry of BACKEND_TEXT_PATTERNS) {
    const match = entry.pattern.exec(text);
    if (!match) continue;
    const params: Record<string, string> = {};
    entry.params.forEach((name, index) => {
      params[name] = match[index + 1];
    });
    return { key: entry.key, params };
  }
  return null;
}

export function summarizeReport(response: ShareLinkResponse): ShareLinkSummary {
  const total = response.nodes_report.length;
  const placeholderCount = Math.max(0, response.placeholder_count);
  const okCount = Math.max(0, total - placeholderCount);
  const headlineParams = { count: placeholderCount, total };

  if (response.url === null) {
    return {
      okCount,
      placeholderCount,
      total,
      headlineKey: TOO_LARGE_HEADLINE_KEY,
      headlineParams,
      severity: "error",
    };
  }
  if (response.compatible) {
    return {
      okCount,
      placeholderCount,
      total,
      headlineKey: READY_TO_SHARE_KEY,
      headlineParams,
      severity: "success",
    };
  }
  return {
    okCount,
    placeholderCount,
    total,
    headlineKey: PLACEHOLDER_HEADLINE_KEY,
    headlineParams,
    severity: "warning",
  };
}

export function placeholderRows(response: ShareLinkResponse): ShareLinkNodeReport[] {
  return response.nodes_report.filter((node) => node.status === "placeholder");
}

/** The backend's own wording for a placeholder, or null so the caller falls back to the generic line. */
export function nodeReason(node: ShareLinkNodeReport): string | null {
  return node.reason?.trim() || null;
}

export function needsLongLinkHint(hashChars: number): boolean {
  return hashChars > LONG_LINK_THRESHOLD;
}

export function localFileNote(nodeIds: number[]): ShareLinkNote | null {
  if (nodeIds.length === 0) return null;
  return { key: "shareLinkDialog.localFileNote", params: { count: nodeIds.length } };
}

/** Every note shown under the link, in display order. */
export function shareNotes(response: ShareLinkResponse): ShareLinkNote[] {
  const notes: ShareLinkNote[] = [];
  const files = localFileNote(response.local_file_nodes);
  if (files) notes.push(files);
  notes.push({ key: PRIVACY_NOTE_KEY });
  if (needsLongLinkHint(response.hash_chars)) notes.push({ key: LONG_LINK_HINT_KEY });
  notes.push(...response.warnings.map((text) => ({ text })));
  return notes;
}
