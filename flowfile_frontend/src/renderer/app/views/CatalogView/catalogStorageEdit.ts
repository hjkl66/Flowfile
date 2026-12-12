// Core's rules for changing a catalog's storage and deleting it; core checks both again.
//
// The strings are built in a pure function so the rules stay testable without an i18n
// instance: callers pass vue-i18n's `t`, and without it the English default below is used
// (which is also what the unit tests assert).

import type { NamespaceTree } from "../../types/catalog.types";
import { CLOUD_URI_SCHEMES } from "../../utils/storagePath";

/** vue-i18n's `t`, or the English default when no instance is at hand. */
export type Translate = (key: string, params?: Record<string, unknown>, count?: number) => string;

const KIND_WORDS = {
  flows: "flow",
  tables: "table",
  notebooks: "notebook",
  visualizations: "visualization",
  artifacts: "model",
} as const;

const plural = (n: number, word: string) => `${n} ${word}${n === 1 ? "" : "s"}`;

const DEFAULT_LABELS: Record<string, string> = {
  "storageEdit.uriScheme": "Storage URI must start with s3://, gs://, abfss://, …",
  "storageEdit.needConnection": "Select a storage connection for this URI",
  "storageEdit.needUri": "Enter a storage URI (e.g. s3://bucket/path) for this connection",
  "storageEdit.locked":
    "Its storage can't change: it holds {tables}. Create a new catalog to use other storage.",
  "storageEdit.seeded": "The General catalog is created by Flowfile and cannot be deleted.",
  "storageEdit.deleteBlocked": "Only an empty catalog can be deleted; this one holds {held}.",
  "storageEdit.heldSep": ", ",
};

const englishT: Translate = (key, params) => {
  // kind.* keys carry a count, so their plural is spelled here instead of translated.
  if (key.startsWith("storageEdit.kind.")) {
    const word = KIND_WORDS[key.slice("storageEdit.kind.".length) as keyof typeof KIND_WORDS];
    return word ? plural(Number(params?.n ?? 0), word) : key;
  }
  let out = DEFAULT_LABELS[key] ?? key;
  for (const [name, value] of Object.entries(params ?? {})) {
    out = out.replace(`{${name}}`, String(value));
  }
  return out;
};

/** Why a storage URI and connection pair cannot be saved; null when it can (both blank means local). */
export function catalogStorageError(
  uri: string,
  connectionName: string | null,
  t: Translate = englishT,
): string | null {
  const trimmed = uri.trim();
  if (trimmed && !CLOUD_URI_SCHEMES.some((s) => trimmed.startsWith(s))) {
    return t("storageEdit.uriScheme");
  }
  if (trimmed && !connectionName) return t("storageEdit.needConnection");
  if (connectionName && !trimmed) return t("storageEdit.needUri");
  return null;
}

/** The physical tables stored in the catalog and its schemas; virtual tables store nothing. */
export function storedTableCount(catalog: NamespaceTree): number {
  return [catalog, ...catalog.children].reduce(
    (count, ns) => count + ns.tables.filter((t) => t.table_type === "physical").length,
    0,
  );
}

/** Why the catalog's storage cannot change any more; null while it holds no stored table. */
export function storageLockedReason(
  catalog: NamespaceTree,
  t: Translate = englishT,
): string | null {
  const tables = storedTableCount(catalog);
  if (tables === 0) return null;
  return t("storageEdit.locked", { tables: t("storageEdit.kind.tables", { n: tables }, tables) });
}

const CONTENT_KINDS = ["flows", "tables", "notebooks", "visualizations", "artifacts"] as const;

/** What the namespaces hold, as "2 tables, 1 flow"; empty when they hold nothing but schemas. */
function heldBy(namespaces: NamespaceTree[], t: Translate): string[] {
  return CONTENT_KINDS.map((key) => ({
    n: namespaces.reduce((sum, ns) => sum + ns[key].length, 0),
    key,
  }))
    .filter(({ n }) => n > 0)
    .map(({ n, key }) => t(`storageEdit.kind.${key}`, { n }, n));
}

/** Whether a schema holds nothing, so core deletes it and nothing that points at it is left behind. */
export function isEmptySchema(schema: NamespaceTree): boolean {
  return schema.children.length === 0 && heldBy([schema], englishT).length === 0;
}

/**
 * Why the catalog cannot be deleted; null when neither it nor its schemas hold anything.
 * The page deletes its empty schemas first, since core deletes only an empty namespace.
 */
export function deleteBlockedReason(
  catalog: NamespaceTree,
  t: Translate = englishT,
): string | null {
  if (isSeededCatalog(catalog)) return t("storageEdit.seeded");
  const held = heldBy([catalog, ...catalog.children], t);
  if (held.length === 0) return null;
  return t("storageEdit.deleteBlocked", { held: held.join(t("storageEdit.heldSep")) });
}

const SEEDED_CATALOG_NAME = "General";
const SEEDED_SCHEMA_NAMES = new Set([
  "default",
  "Unnamed Flows",
  "Local Flows",
  "Python Editor",
  "sync",
]);

/** Whether the catalog is the root catalog Flowfile seeds and saves into; core refuses to delete it. */
export function isSeededCatalog(catalog: NamespaceTree): boolean {
  return catalog.parent_id === null && catalog.name === SEEDED_CATALOG_NAME;
}

/** Whether the schema is one Flowfile keeps under the seeded root catalog; core refuses to delete it. */
export function isSeededSchema(schema: NamespaceTree, roots: NamespaceTree[]): boolean {
  if (!SEEDED_SCHEMA_NAMES.has(schema.name)) return false;
  return roots.some((root) => isSeededCatalog(root) && root.id === schema.parent_id);
}
