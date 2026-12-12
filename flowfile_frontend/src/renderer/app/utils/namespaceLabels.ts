import i18n from "../i18n";

/** Display-only labels for the system-created namespace names. */
const SYSTEM_NAMESPACE_KEYS: Record<string, string> = {
  General: "namespaceNames.general",
  "Local Flows": "namespaceNames.localFlows",
  "Unnamed Flows": "namespaceNames.unnamedFlows",
  "Python Editor": "namespaceNames.pythonEditor",
  default: "namespaceNames.default",
};

/** The translated label for a namespace/schema name; user names pass through. */
export const namespaceLabel = (name: string | null | undefined): string => {
  if (!name) return "";
  const key = SYSTEM_NAMESPACE_KEYS[name];
  return key ? i18n.global.t(key) : name;
};
