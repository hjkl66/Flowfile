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
export const SUPPORTED_LOCALES = ["gb", "zh"] as const;
export type AppLocale = (typeof SUPPORTED_LOCALES)[number];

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

export default i18n;
