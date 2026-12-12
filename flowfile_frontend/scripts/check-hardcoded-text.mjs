#!/usr/bin/env node
// Reports user-facing English written straight into a Vue template instead of
// through `t()`. `check-english-toasts.mjs` covers ElMessage/ElMessageBox calls;
// this covers the static half — text nodes and the attributes a person reads.
//
//   node scripts/check-hardcoded-text.mjs                    report only
//   node scripts/check-hardcoded-text.mjs --check            fail on new findings
//   node scripts/check-hardcoded-text.mjs --update-baseline  accept today's state
//
// Findings are keyed by `file + text` (not by line), so unrelated edits up the
// file never churn the baseline. The report still prints line numbers.

import { readdirSync, readFileSync, statSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join, relative } from "node:path";
import { parse } from "@vue/compiler-sfc";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = join(HERE, "..");
const APP = join(ROOT, "src");
const BASELINE = join(HERE, "hardcoded-text-baseline.json");

/** Attributes a person reads on screen; everything else stays out of the report. */
const TEXT_ATTRS = new Set([
  "placeholder",
  "title",
  "label",
  "alt",
  "aria-label",
  "aria-description",
  "tooltip",
  "description",
  "summary",
  "empty-text",
  "confirm-button-text",
  "cancel-button-text",
]);

const SKIP_DIRS = new Set(["node_modules", "build", "dist", ".git"]);

/** Words that are brands, acronyms or units: the same in every language. */
const NEUTRAL = new Set([
  "t-etl",
  "etl",
  "sql",
  "csv",
  "tsv",
  "json",
  "api",
  "apis",
  "id",
  "ids",
  "url",
  "urls",
  "http",
  "https",
  "s3",
  "gs",
  "gcj",
  "wgs",
  "bd",
  "oauth",
  "jwt",
  "kafka",
  "redpanda",
  "python",
  "polars",
  "git",
  "github",
  "gitlab",
  "docker",
  "delta",
  "parquet",
  "excel",
  "arrow",
  "pandas",
  "ml",
  "ai",
  "llm",
  "gpu",
  "cpu",
  "ram",
  "mb",
  "gb",
  "kb",
  "ms",
  "ctrl",
  "alt",
  "shift",
  "cmd",
  "enter",
  "esc",
  "tab",
  "ok",
  "aws",
  "adls",
  "gcs",
  "az",
  "minio",
  "iso",
  "utc",
  "ddms",
  "gis",
  "poi",
  "kpi",
  "wms",
  "wmts",
  "xyz",
  "ttl",
  "rpm",
  "rpd",
  "byok",
  "sso",
  "saml",
  "crud",
  "ddl",
  "dml",
  "cdc",
  "scd",
]);

const words = (text) =>
  text
    .replace(/[{}[\]().,:;!?"'`]/g, " ")
    .split(/\s+/)
    .filter(Boolean);

/** Text worth reporting: at least one word of Latin letters that is not neutral. */
function isReportable(text) {
  const cleaned = text.replace(/\s+/g, " ").trim();
  if (!cleaned) return false;
  if (!/[A-Za-z]{2}/.test(cleaned)) return false;
  // A lone symbol or a CSS-ish token (`fa-solid`, `#fff`, `data-x`) is not copy.
  if (!/\s/.test(cleaned) && /[-_/#]/.test(cleaned)) return false;
  const latin = words(cleaned).filter((w) => /[A-Za-z]/.test(w));
  if (latin.length === 0) return false;
  return latin.some((w) => !NEUTRAL.has(w.toLowerCase()));
}

function walkFiles(dir, out = []) {
  for (const entry of readdirSync(dir)) {
    if (SKIP_DIRS.has(entry)) continue;
    const path = join(dir, entry);
    if (statSync(path).isDirectory()) walkFiles(path, out);
    else if (entry.endsWith(".vue")) out.push(path);
  }
  return out;
}

/** Walks the template AST, collecting static text and readable attribute values. */
function scanTemplate(node, file, out, insidePre = false) {
  if (!node) return;
  const type = node.type;
  const pre = insidePre || (type === 1 && node.props?.some((p) => p.name === "pre"));

  // 2 = TEXT, 5 = INTERPOLATION; only literal text can be hard-coded English.
  if (type === 2 && !pre) {
    const value = node.content ?? "";
    if (isReportable(value)) {
      out.push({ file, line: node.loc?.start.line ?? 0, kind: "text", value: value.trim() });
    }
  }
  if (type === 1 && !pre) {
    for (const prop of node.props ?? []) {
      // 6 = ATTRIBUTE with a static value.
      if (prop.type !== 6 || !TEXT_ATTRS.has(prop.name)) continue;
      const value = prop.value?.content ?? "";
      if (isReportable(value)) {
        out.push({ file, line: prop.loc?.start.line ?? 0, kind: prop.name, value: value.trim() });
      }
    }
  }
  for (const child of node.children ?? []) scanTemplate(child, file, out, pre);
}

const findings = [];
for (const path of walkFiles(APP)) {
  const source = readFileSync(path, "utf8");
  let descriptor;
  try {
    descriptor = parse(source, { filename: path }).descriptor;
  } catch (error) {
    console.error(`could not parse ${relative(ROOT, path)}: ${error.message}`);
    continue;
  }
  if (descriptor.template?.ast) {
    scanTemplate(descriptor.template.ast, relative(ROOT, path), findings);
  }
}

const key = (f) => `${f.file}\u0000${f.value}`;
const unique = [...new Map(findings.map((f) => [key(f), f])).values()].sort((a, b) =>
  key(a).localeCompare(key(b)),
);

const args = new Set(process.argv.slice(2));

if (args.has("--update-baseline")) {
  writeFileSync(BASELINE, `${JSON.stringify(unique.map(key), null, 2)}\n`, "utf8");
  console.log(`baseline written: ${unique.length} hard-coded string(s)`);
  process.exit(0);
}

console.log(`${unique.length} hard-coded English string(s) in Vue templates`);

if (!args.has("--check")) {
  for (const f of unique.slice(0, 25)) console.log(`  ${f.file}:${f.line}  [${f.kind}] ${f.value}`);
  if (unique.length > 25) console.log(`  … and ${unique.length - 25} more`);
  console.log(
    "\nreport only — pass --check to gate on new findings, --update-baseline to accept them",
  );
  process.exit(0);
}

let baseline = [];
try {
  baseline = JSON.parse(readFileSync(BASELINE, "utf8"));
} catch {
  baseline = [];
}
const known = new Set(baseline);
const fresh = unique.filter((f) => !known.has(key(f)));

if (fresh.length === 0) {
  console.log("no new hard-coded text");
  process.exit(0);
}

console.error(`\n${fresh.length} new hard-coded string(s):`);
for (const f of fresh.slice(0, 20)) console.error(`  ${f.file}:${f.line}  [${f.kind}] ${f.value}`);
if (fresh.length > 20) console.error(`  … and ${fresh.length - 20} more`);
console.error(
  "\nRoute the text through t() and add the key to both locale catalogues, " +
    "or run --update-baseline if the string is deliberately language-neutral.",
);
process.exit(1);
