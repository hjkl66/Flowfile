#!/usr/bin/env node
// Keeps the two locale catalogues honest about each other.
//
// The UI falls back to `gb` when a `zh` key is missing, so a half-filled `zh.json`
// renders as a half-English screen. Nobody notices while writing a feature; it only
// shows up when someone opens that page in the other language. The reverse slip
// happens too: Chinese copy pasted into `gb.json`, which the English UI then shows
// verbatim.
//
//   node scripts/check-i18n-parity.mjs                    report only (exit 0)
//   node scripts/check-i18n-parity.mjs --check            fail on *new* drift
//   node scripts/check-i18n-parity.mjs --update-baseline  accept today's state
//
// `--check` compares against `i18n-baseline.json`, so the existing backlog does not
// block CI while a regression (a key added to one file only, a stub left behind) does.
// Lower the baseline by re-running `--update-baseline` after fixing a batch.

import { readFileSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const HERE = dirname(fileURLToPath(import.meta.url));
const LOCALES = join(HERE, "..", "src", "renderer", "app", "i18n", "locales");
const BASELINE = join(HERE, "i18n-baseline.json");

/** Values that are the key echoed back rather than a translation: `admin.title` = "Title". */
const STUB_LEAVES = new Set([
  "title",
  "intro",
  "description",
  "label",
  "text",
  "body",
  "subtitle",
  "placeholder",
]);

// A single Chinese word such as 描述 / 标签 / 文本 is the honest translation of a
// field genuinely called Description / Label / Text, so a value matching its own
// key word is only a stub when the Chinese side says something longer.
const SHORT_ZH = 4;

function flatten(node, prefix = "", out = {}) {
  for (const [key, value] of Object.entries(node)) {
    const path = prefix ? `${prefix}.${key}` : key;
    if (value && typeof value === "object" && !Array.isArray(value)) {
      flatten(value, path, out);
    } else {
      out[path] = value;
    }
  }
  return out;
}

function load(name) {
  const file = join(LOCALES, `${name}.json`);
  return flatten(JSON.parse(readFileSync(file, "utf8")));
}

/**
 * Keys whose English value is just the key's own words Title-Cased — a stub the
 * generator left behind: `runHistory.emptyTitle` = "No runs recorded yet" is real
 * copy, `"Empty Title"` is not. Requiring every word capitalised is what tells the
 * two apart from a genuine phrase such as `community.noDescription` = "No
 * description" (lowercase "description").
 */
function stubs(english, chinese) {
  const found = [];
  for (const [key, value] of Object.entries(english)) {
    if (typeof value !== "string" || !value.trim()) continue;
    const words = (key.split(".").pop() ?? "").match(/[A-Z]?[a-z0-9]+/g) ?? [];
    if (words.length === 0) continue;
    if (!STUB_LEAVES.has(words[words.length - 1].toLowerCase())) continue;
    const titleCased = words.map((w) => w.charAt(0).toUpperCase() + w.slice(1)).join(" ");
    if (value.trim() !== titleCased) continue;
    // A lone word (label / text / description) is the honest name of a field whose
    // translation is equally short; only a longer Chinese side marks it a stub.
    if (words.length === 1) {
      const translated = chinese[key];
      if (typeof translated === "string" && translated.trim().length <= SHORT_ZH) continue;
    }
    found.push(key);
  }
  return found.sort();
}

const CJK = /[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]/;

// Keys whose English side is legitimately Chinese (a language named in its own
// script, say). Empty today — add a key here only when the Chinese is the point.
const CJK_OK = new Set();

/** Keys whose `gb` value is Chinese: the English UI renders them verbatim. */
function chineseInEnglish(english) {
  return Object.entries(english)
    .filter(([key, value]) => CJK.test(String(value)) && !CJK_OK.has(key))
    .map(([key]) => key)
    .sort();
}

function readBaseline() {
  try {
    return JSON.parse(readFileSync(BASELINE, "utf8"));
  } catch {
    return { missingInZh: [], missingInGb: [], stubs: [] };
  }
}

const zh = load("zh");
const gb = load("gb");
const current = {
  missingInZh: Object.keys(gb)
    .filter((k) => !(k in zh))
    .sort(),
  missingInGb: Object.keys(zh)
    .filter((k) => !(k in gb))
    .sort(),
  stubs: stubs(gb, zh),
  cjkInGb: chineseInEnglish(gb),
};

const args = new Set(process.argv.slice(2));
const groups = (name) => current[name].length;
const load_ = (name) => new Set(readBaseline()[name] ?? []);

if (args.has("--update-baseline")) {
  writeFileSync(BASELINE, `${JSON.stringify(current, null, 2)}\n`, "utf8");
  console.log(
    `baseline written: ${groups("missingInZh")} zh-only gaps, ` +
      `${groups("missingInGb")} gb-only gaps, ${groups("stubs")} stubs, ` +
      `${groups("cjkInGb")} Chinese values in gb`,
  );
  process.exit(0);
}

const label = {
  missingInZh: "gb has, zh lacks (renders English in the Chinese UI)",
  missingInGb: "zh has, gb lacks (renders the key in the English UI)",
  stubs: 'English value is the key itself, e.g. admin.title = "Title"',
  cjkInGb: "gb value is Chinese (the English UI shows it verbatim)",
};

console.log(`locales: zh ${Object.keys(zh).length} keys, gb ${Object.keys(gb).length} keys\n`);
for (const name of Object.keys(current)) {
  console.log(`  ${String(groups(name)).padStart(5)}  ${label[name]}`);
}

if (!args.has("--check")) {
  console.log("\nreport only — pass --check to gate on new drift, --update-baseline to accept it");
  process.exit(0);
}

let failed = false;
for (const name of Object.keys(current)) {
  const known = load_(name);
  const fresh = current[name].filter((k) => !known.has(k));
  if (fresh.length === 0) continue;
  failed = true;
  console.error(`\n${fresh.length} new ${name}:`);
  for (const key of fresh.slice(0, 20)) console.error(`  ${key}`);
  if (fresh.length > 20) console.error(`  … and ${fresh.length - 20} more`);
}

if (failed) {
  console.error(
    "\nA key was added to one catalogue only, an English stub was left in, or " +
      "Chinese copy landed in gb.json. Add the missing translation, or run " +
      "--update-baseline if the gap is deliberate.",
  );
  process.exit(1);
}

const shrunk = Object.keys(current).filter((name) => {
  const known = load_(name);
  return known.size > 0 && known.size > current[name].filter((k) => known.has(k)).length;
});
if (shrunk.length) {
  console.log(`\n${shrunk.join(", ")} shrank — run --update-baseline to lock the progress in.`);
}
console.log("\nno new drift");
