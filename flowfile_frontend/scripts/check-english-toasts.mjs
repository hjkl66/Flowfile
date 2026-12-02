#!/usr/bin/env node
/**
 * Reports user-facing toast/dialog copy that is still a hard-coded English
 * literal, so the remaining localization work stays measurable and no new
 * untranslated message slips in.
 *
 *   node scripts/check-english-toasts.mjs           # report only
 *   node scripts/check-english-toasts.mjs --strict  # exit 1 when any remain
 */
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join, relative } from "node:path";

const ROOT = new URL("..", import.meta.url).pathname.replace(/\/$/, "");
const APP = join(ROOT, "src/renderer/app");
const CALL =
  /(ElMessage|ElNotification|ElMessageBox)\.(?:success|error|warning|info|alert|confirm)\(\s*(\{|"|'|`)/g;

const isEnglish = (text) => {
  const plain = text.replace(/\$\{[^}]*\}/g, " ");
  if (!/[A-Za-z]{3,}/.test(plain)) return false;
  if (/[\u4e00-\u9fff]/.test(plain)) return false;
  // Ignore single identifiers such as `t("key")` or a bare field name.
  return plain.trim().split(/\s+/).length >= 2;
};

function walk(dir, out = []) {
  for (const entry of readdirSync(dir)) {
    const path = join(dir, entry);
    const stat = statSync(path);
    if (stat.isDirectory()) walk(path, out);
    else if (/\.(ts|vue)$/.test(entry) && !/\.test\.ts$/.test(entry)) out.push(path);
  }
  return out;
}

const findings = [];
for (const file of walk(APP)) {
  const source = readFileSync(file, "utf8");
  for (const match of source.matchAll(CALL)) {
    const rest = source.slice(match.index, match.index + 400);
    const literal =
      rest.match(/\(\s*"((?:[^"\\]|\\.)*)"/) ??
      rest.match(/\(\s*'((?:[^'\\]|\\.)*)'/) ??
      rest.match(/\(\s*`((?:[^`\\]|\\.)*)`/) ??
      rest.match(/message:\s*"((?:[^"\\]|\\.)*)"/);
    const text = literal?.[1] ?? "";
    if (!isEnglish(text)) continue;
    const line = source.slice(0, match.index).split("\n").length;
    findings.push({ file: relative(ROOT, file), line, text: text.slice(0, 90) });
  }
}

const byArea = new Map();
for (const finding of findings) {
  const parts = finding.file.split("/");
  const area = parts.length > 4 ? `${parts[3]}/${parts[4]}` : parts.slice(3).join("/");
  byArea.set(area, (byArea.get(area) ?? 0) + 1);
}

for (const finding of findings) console.log(`${finding.file}:${finding.line}  ${finding.text}`);
console.log(`\n${findings.length} untranslated message(s) in ${byArea.size} area(s):`);
for (const [area, count] of [...byArea].sort((a, b) => b[1] - a[1])) {
  console.log(`  ${String(count).padStart(3)}  ${area}`);
}

if (process.argv.includes("--strict") && findings.length > 0) process.exit(1);
