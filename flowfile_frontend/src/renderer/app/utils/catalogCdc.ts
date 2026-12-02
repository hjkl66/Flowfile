import type {
  CatalogTable,
  CdcCursor,
  CdcReaderSettings,
  CdcStart,
  DeltaVersionCommit,
} from "../types";
import i18n from "../i18n";
import { timeAgoShort } from "./time";

const t = i18n.global.t;

/** Columns Delta's change feed adds to every row it returns. */
export const CDF_COLUMNS: { name: string; dtype: string }[] = [
  { name: "_change_type", dtype: "String" },
  { name: "_commit_version", dtype: "Int64" },
  { name: "_commit_timestamp", dtype: "Datetime" },
];

// Backend timestamps are UTC but not always suffixed; JS would read a bare one as local.
export function asUtc(iso: string): string {
  return iso.endsWith("Z") || /[+-]\d{2}:\d{2}$/.test(iso) ? iso : `${iso}Z`;
}

/**
 * Consumer key a reader commits under, mirroring core's ``resolve_consumer_key``.
 *
 * Only the named form is resolvable here: the flow-scoped key embeds a flow uuid the
 * renderer never receives, which is why ``findCursor`` matches those by node suffix.
 */
export function consumerKeyFor(consumerName: string | null | undefined): string | null {
  const trimmed = consumerName?.trim();
  return trimmed ? `name:${trimmed}` : null;
}

export function findCursor(
  cursors: CdcCursor[],
  consumerName: string | null | undefined,
  nodeId: number,
): CdcCursor | null {
  const key = consumerKeyFor(consumerName);
  if (key) return cursors.find((c) => c.consumer_key === key) ?? null;
  const suffix = `:node:${nodeId}`;
  return (
    cursors.find((c) => c.consumer_key.startsWith("flow:") && c.consumer_key.endsWith(suffix)) ??
    null
  );
}

/** Human label for how far behind a cursor is. */
export function pendingLabel(pending: number | null): string {
  if (pending === null) return "--";
  if (pending <= 0) return t("cdc.upToDate");
  return t("cdc.newCommits", { count: pending }, pending);
}

/** "Cursor v12 · advanced 2h ago · 3 new commits", or what a first run would do. */
export function cursorStatusLine(cursor: CdcCursor | null, start: CdcStart): string {
  if (!cursor) {
    return start === "beginning" ? t("cdc.noCursorBeginning") : t("cdc.noCursorNow");
  }
  const parts = [t("cdc.cursorVersion", { version: cursor.last_version })];
  const age = timeAgoShort(asUtc(cursor.updated_at));
  if (age === "now") parts.push(t("cdc.advancedNow"));
  else if (age !== "—") parts.push(t("cdc.advancedAgo", { age }));
  if (cursor.pending_commits !== null) parts.push(pendingLabel(cursor.pending_commits));
  return parts.join(" · ");
}

/** Why the Read selector is unavailable for this table, or null when changes can be read. */
export function readModeDisabledReason(
  table: CatalogTable | null,
  deltaVersion: number | null,
): string | null {
  if (!table) return t("cdc.pickTableFirst");
  if (table.table_type === "virtual") return t("cdc.virtualNoFeed");
  if (table.scd2) {
    return t("cdc.scd2NoFeed");
  }
  if (deltaVersion !== null) {
    return t("cdc.versionPinned");
  }
  return null;
}

/** Picker options for a Delta history: "v12 (MERGE) - 2026-09-22T10:00:00". */
export function deltaVersionOptions(
  history: DeltaVersionCommit[],
): { version: number; label: string }[] {
  return history.map((v) => ({
    version: v.version,
    label: `v${v.version}${v.operation ? ` (${v.operation})` : ""}${v.timestamp ? ` - ${v.timestamp}` : ""}`,
  }));
}

/** Per-field problems with a change-feed read configuration; null where a field is fine. */
export function cdcFieldErrors(settings: CdcReaderSettings): {
  version: string | null;
  timestamp: string | null;
  consumerName: string | null;
} {
  const name = settings.cdc_consumer_name?.trim();
  return {
    version:
      settings.cdc_mode === "since_version" && settings.cdc_from_version == null
        ? t("cdc.errPickVersion")
        : null,
    timestamp:
      settings.cdc_mode === "since_timestamp" && !settings.cdc_from_timestamp
        ? t("cdc.errPickTimestamp")
        : null,
    consumerName: name && !/^[A-Za-z0-9_.:-]+$/.test(name) ? t("cdc.errCursorName") : null,
  };
}
