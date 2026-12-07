import { createI18n } from "vue-i18n";

const fileNameToLocaleModuleDict = import.meta.glob("./locales/*.json", {
  eager: true,
}) as {
  [key: string]: { default: Record<string, string> };
};

const messages: { [locale: string]: Record<string, string> } = {};

Object.entries(fileNameToLocaleModuleDict)
  .map(([fileName, localeModule]): [string, Record<string, string>] => {
    const fileNameParts = fileName.split("/");
    const fileNameWithoutPath = fileNameParts[fileNameParts.length - 1];
    const localeName = fileNameWithoutPath.split(".json")[0];

    return [localeName, localeModule.default];
  })
  .forEach(([localeName, localeMessages]) => {
    messages[localeName] = localeMessages;
  });

// "gb" is the original (English) catalogue and stays the fallback so a key a
// translation does not carry renders in English instead of as a raw key path.
export const DEFAULT_LOCALE = "gb";
export const LOCALE_STORAGE_KEY = "flowfile.locale.v1";
// Runtime edits made in the translation manager. They never touch the JSON files
// (which ship in the bundle) — they layer on top at load time and are exported
// as a patch the maintainer pastes back into `locales/*.json`.
export const OVERRIDE_STORAGE_KEY = "flowfile.i18n.overrides.v1";
export const SUPPORTED_LOCALES = ["gb", "zh"] as const;
export type AppLocale = (typeof SUPPORTED_LOCALES)[number];
export type MessageTree = Record<string, unknown>;
export type LocaleOverrides = Record<string, Record<string, string>>;

const HTML_LANG: Record<AppLocale, string> = { gb: "en", zh: "zh-CN" };

export function isSupportedLocale(value: unknown): value is AppLocale {
  return typeof value === "string" && (SUPPORTED_LOCALES as readonly string[]).includes(value);
}

function readSavedLocale(): AppLocale | null {
  try {
    const value = localStorage.getItem(LOCALE_STORAGE_KEY);
    return isSupportedLocale(value) ? value : null;
  } catch {
    // Private mode / no storage access — fall back to the browser language.
    return null;
  }
}

function browserPrefersChinese(): boolean {
  if (typeof navigator === "undefined") return false;
  const languages = navigator.languages?.length ? navigator.languages : [navigator.language];
  return languages.some((lang) => typeof lang === "string" && lang.toLowerCase().startsWith("zh"));
}

/**
 * Saved choice wins, else the browser's language decides. English stays the
 * default wherever navigator reports a non-Chinese locale, which is what keeps
 * the English Playwright suites (browser locale en-US) untouched.
 */
export function resolveInitialLocale(): AppLocale {
  return readSavedLocale() ?? (browserPrefersChinese() ? "zh" : DEFAULT_LOCALE);
}

function applyHtmlLang(locale: AppLocale): void {
  if (typeof document !== "undefined") document.documentElement.lang = HTML_LANG[locale];
}

const initialLocale = resolveInitialLocale();
applyHtmlLang(initialLocale);

// The shipped catalogues stay pristine; `rebuildMessages` layers the manager's
// edits on top of a copy and hands that to vue-i18n.
const baseMessages: Record<string, MessageTree> = messages as Record<string, MessageTree>;

function readOverrides(): LocaleOverrides {
  try {
    const raw = localStorage.getItem(OVERRIDE_STORAGE_KEY);
    if (!raw) return {};
    const parsed = JSON.parse(raw) as unknown;
    return parsed && typeof parsed === "object" ? (parsed as LocaleOverrides) : {};
  } catch {
    return {};
  }
}

let overrides: LocaleOverrides = readOverrides();

function setPath(target: MessageTree, path: string, value: string): void {
  const parts = path.split(".");
  let cursor: MessageTree = target;
  for (const part of parts.slice(0, -1)) {
    const next = cursor[part];
    if (typeof next !== "object" || next === null) cursor[part] = {};
    cursor = cursor[part] as MessageTree;
  }
  cursor[parts[parts.length - 1]] = value;
}

function rebuildMessages(locale: string): void {
  const merged = JSON.parse(JSON.stringify(baseMessages[locale] ?? {})) as MessageTree;
  for (const [path, value] of Object.entries(overrides[locale] ?? {})) {
    setPath(merged, path, value);
  }
  // vue-i18n's own type wants the leaf strings; a nested catalogue narrows to
  // `unknown` once it is walked, so the cast is the boundary here.
  i18n.global.setLocaleMessage(locale, merged as Record<string, string>);
}

/**
 * The zh catalogue grew key-by-key from English literals, so it carries keys the
 * English catalogue does not (yet). English is the default UI language, so a
 * missing English key renders a readable label derived from the key itself
 * rather than a raw `section.someKey` path.
 */
function humanizeKey(key: string): string {
  const leaf = key.split(".").pop() ?? key;
  const words = leaf
    .replace(/([a-z0-9])([A-Z])/g, "$1 $2")
    .replace(/[_-]+/g, " ")
    .trim();
  return words ? words.charAt(0).toUpperCase() + words.slice(1) : key;
}

const i18n = createI18n({
  legacy: false,
  locale: initialLocale,
  fallbackLocale: DEFAULT_LOCALE,
  missing: (locale, key) => (locale === DEFAULT_LOCALE ? humanizeKey(key) : key),
  // The tutorial's step copy is authored HTML rendered through v-html, so the
  // "HTML in message" warning would fire on every step.
  warnHtmlMessage: false,
  messages,
  // A half-translated catalogue is expected while the UI is being localised;
  // silent fallback keeps the console clean and never blocks rendering.
  missingWarn: false,
  fallbackWarn: false,
});

// Applied once vue-i18n exists, so a stored edit is live on the first render.
for (const locale of SUPPORTED_LOCALES) rebuildMessages(locale);

export function currentLocale(): AppLocale {
  const locale = i18n.global.locale.value;
  return isSupportedLocale(locale) ? locale : DEFAULT_LOCALE;
}

export function setLocale(locale: AppLocale): AppLocale {
  i18n.global.locale.value = locale;
  applyHtmlLang(locale);
  try {
    localStorage.setItem(LOCALE_STORAGE_KEY, locale);
  } catch {
    // Best-effort only: the switch still applies for this session.
  }
  return locale;
}

/** The catalogue as shipped in the bundle (no runtime edits). */
export function shippedCatalogue(locale: string): MessageTree {
  return baseMessages[locale] ?? {};
}

/** Every runtime edit, keyed by locale then dotted path. */
export function messageOverrides(): LocaleOverrides {
  return JSON.parse(JSON.stringify(overrides)) as LocaleOverrides;
}

export interface OverrideEdit {
  locale: string;
  path: string;
  /** The text the key carried before the edit; null when it had no override. */
  prev: string | null;
}

// One entry per committed edit, so a mistyped or accidentally cleared value has
// a way back — a textarea with the whole value selected loses it in one keypress.
const editHistory: OverrideEdit[] = [];
const MAX_EDITS = 200;

function persistOverrides(): void {
  try {
    localStorage.setItem(OVERRIDE_STORAGE_KEY, JSON.stringify(overrides));
  } catch {
    // A full quota only costs persistence, not the live edit.
  }
}

function rememberEdit(locale: string, path: string, prev: string | null): void {
  editHistory.push({ locale, path, prev });
  if (editHistory.length > MAX_EDITS) editHistory.shift();
}

/** Set (or, with an empty value, drop) one key's runtime text. */
export function setMessageOverride(locale: string, path: string, value: string): void {
  const bucket = overrides[locale] ?? (overrides[locale] = {});
  const prev = path in bucket ? bucket[path] : null;
  const next = value.trim() === "" ? null : value;
  if (prev === next) return;
  rememberEdit(locale, path, prev);
  if (next === null) delete bucket[path];
  else bucket[path] = next;
  if (Object.keys(bucket).length === 0) delete overrides[locale];
  persistOverrides();
  rebuildMessages(locale);
}

/** Drop one key's runtime text, leaving the shipped catalogue in its place. */
export function removeMessageOverride(locale: string, path: string): void {
  const bucket = overrides[locale];
  if (!bucket || !(path in bucket)) return;
  rememberEdit(locale, path, bucket[path]);
  delete bucket[path];
  if (Object.keys(bucket).length === 0) delete overrides[locale];
  persistOverrides();
  rebuildMessages(locale);
}

/** How many edits can still be undone. */
export function messageEditDepth(): number {
  return editHistory.length;
}

/** Roll back the most recent edit; the caller re-reads the affected row. */
export function undoMessageOverride(): OverrideEdit | null {
  const edit = editHistory.pop();
  if (!edit) return null;
  const bucket = overrides[edit.locale] ?? (overrides[edit.locale] = {});
  if (edit.prev === null) delete bucket[edit.path];
  else bucket[edit.path] = edit.prev;
  if (Object.keys(bucket).length === 0) delete overrides[edit.locale];
  persistOverrides();
  rebuildMessages(edit.locale);
  return edit;
}

/** Drop the runtime edits of one locale, or of every locale. */
export function clearMessageOverrides(locale?: string): void {
  if (locale) delete overrides[locale];
  else overrides = {};
  editHistory.length = 0;
  persistOverrides();
  for (const each of SUPPORTED_LOCALES) rebuildMessages(each);
}

export default i18n;
