import i18n from "../../../i18n";
import type { DataRule, DataRuleResult, DataRulesRun } from "../../../types/semantic.types";
import { isBooleanDtype, isNumericDtype, isTemporalDtype } from "../../../utils/dtype";

/** One input of a rule's form; every input is text and `buildRule` reads it. */
interface RuleField {
  key: string;
  labelKey: string;
  placeholderKey: string;
}

const t = (key: string, named?: Record<string, unknown>): string =>
  named ? i18n.global.t(key, named) : i18n.global.t(key);

type Dtype = string | null | undefined;

/** A kind of data rule a column can hold: `kind` is what the ledger stores as `check`; `fits` says for which
 * column types it is offered (every type when left out). */
export interface RuleKind {
  kind: string;
  labelKey: string;
  hintKey: string;
  fields: RuleField[];
  fits?: (dtype: Dtype) => boolean;
}

const RANGE: RuleField[] = [
  { key: "min", labelKey: "dataRules.fieldMin", placeholderKey: "dataRules.phNoLower" },
  { key: "max", labelKey: "dataRules.fieldMax", placeholderKey: "dataRules.phNoUpper" },
];

/** Adding a kind here offers it; core must run it too (`catalog/semantic/data_rules.py`). */
export const RULE_KINDS: RuleKind[] = [
  {
    kind: "not_null",
    labelKey: "dataRules.kindNotNull",
    hintKey: "dataRules.hintNotNull",
    fields: [],
  },
  { kind: "unique", labelKey: "dataRules.kindUnique", hintKey: "dataRules.hintUnique", fields: [] },
  {
    kind: "one_of",
    labelKey: "dataRules.kindOneOf",
    hintKey: "dataRules.hintOneOf",
    fields: [
      { key: "values", labelKey: "dataRules.fieldValues", placeholderKey: "dataRules.phValues" },
    ],
    fits: (dtype) => !isTemporalDtype(dtype),
  },
  {
    kind: "matches",
    labelKey: "dataRules.kindPattern",
    hintKey: "dataRules.hintPattern",
    fields: [
      { key: "pattern", labelKey: "dataRules.fieldPattern", placeholderKey: "dataRules.phPattern" },
    ],
  },
  {
    kind: "between",
    labelKey: "dataRules.kindBetween",
    hintKey: "dataRules.hintBetween",
    fields: RANGE,
    fits: isNumericDtype,
  },
  {
    kind: "length",
    labelKey: "dataRules.kindLength",
    hintKey: "dataRules.hintLength",
    fields: RANGE,
  },
  {
    kind: "formula",
    labelKey: "dataRules.kindFormula",
    hintKey: "dataRules.hintFormula",
    fields: [
      {
        key: "expression",
        labelKey: "dataRules.fieldFormula",
        placeholderKey: "dataRules.phFormula",
      },
    ],
  },
];

/** The kinds offered for a column of `dtype`. */
export const ruleKindsFor = (dtype: Dtype): RuleKind[] =>
  RULE_KINDS.filter((k) => !k.fits || k.fits(dtype));

/** The stored rules of a `checks` fact's value; anything else is no rules. */
export const rulesOf = (value: unknown): DataRule[] =>
  Array.isArray(value)
    ? value.filter((r): r is DataRule => !!r && typeof (r as DataRule).check === "string")
    : [];

const isSet = (value: unknown): boolean => value !== null && value !== undefined && value !== "";

function range(rule: DataRule, unit: string): string {
  const { min, max } = rule;
  if (isSet(min) && isSet(max))
    return min === max && unit
      ? t("dataRules.exactly", { value: min, unit })
      : t("dataRules.betweenText", { min, max, unit });
  if (isSet(min)) return t("dataRules.atLeast", { min, unit });
  if (isSet(max)) return t("dataRules.atMost", { max, unit });
  return unit ? t("dataRules.anyLength") : t("dataRules.anyValue");
}

const SHOWN_VALUES = 4;

/** A rule as a person reads it: "not null", "0 to 100", "at most 10 characters". */
export function describeRule(rule: DataRule): string {
  switch (rule.check) {
    case "not_null":
      return t("dataRules.descNotNull");
    case "unique":
      return t("dataRules.descUnique");
    case "matches":
      return t("dataRules.descMatches", { pattern: rule.pattern ?? "" });
    case "one_of": {
      const values = Array.isArray(rule.values) ? rule.values.map(String) : [];
      const more = values.length - SHOWN_VALUES;
      const shown = values.slice(0, SHOWN_VALUES).join(", ");
      return more > 0
        ? t("dataRules.descOneOfMore", { shown, more })
        : t("dataRules.descOneOf", { shown });
    }
    case "between":
      return range(rule, "");
    case "length":
      return range(rule, t("dataRules.unitCharacters"));
    case "formula":
      return String(rule.expression ?? "");
    default:
      return rule.check;
  }
}

export const describeRules = (value: unknown): string =>
  rulesOf(value).map(describeRule).join(" · ");

function sorted(value: unknown): unknown {
  if (Array.isArray(value)) return value.map(sorted);
  if (value && typeof value === "object")
    return Object.fromEntries(
      Object.keys(value)
        .sort()
        .map((k) => [k, sorted((value as Record<string, unknown>)[k])]),
    );
  return value;
}

/** One rule of one column, whatever order its keys came in: how a result finds its rule. */
export const ruleKey = (column: string, rule: DataRule): string =>
  `${column}\u0000${JSON.stringify(sorted(rule))}`;

export type RuleOutcome = "pass" | "fail" | "error";

export const outcomeOf = (result: DataRuleResult): RuleOutcome =>
  result.error ? "error" : result.passed ? "pass" : "fail";

const rows = (n: number): string =>
  `${n.toLocaleString()} ${n === 1 ? t("dataRules.rowOne") : t("dataRules.rowMany")}`;

/** What a run found for one rule, as a sentence. */
export function resultText(result: DataRuleResult): string {
  if (result.error) return t("dataRules.couldNotRun", { error: result.error });
  if (result.passed) return t("dataRules.passesAll", { rows: rows(result.total_rows) });
  return t("dataRules.fails", {
    failed: result.failed_rows.toLocaleString(),
    rows: rows(result.total_rows),
  });
}

/** When a table's results were measured (they come from one run), as the server gave it; null when none ran. */
export const lastRun = (results: Record<string, DataRuleResult> | undefined): string | null =>
  Object.values(results ?? {})
    .map((r) => r.ran_at)
    .filter((at): at is string => !!at)
    .sort()
    .at(-1) ?? null;

/** "run 27/11/2026, 14:02:10" for a moment the server gave; nothing without one. */
export const ranText = (at: string | null | undefined): string =>
  at ? t("dataRules.ranAt", { time: new Date(at).toLocaleString() }) : "";

/** What to say after a run of `tableId`'s rules beside its results; null when these say it all. */
export function runNote(run: DataRulesRun, tableId: number): string | null {
  const answered = run.tables.find((t) => t.table_id === tableId);
  if (!answered) return "No accepted rules to run. A proposed rule runs once accepted.";
  if (answered.skipped) return answered.skipped;
  if (run.run_id === null && answered.results.length > 0)
    return "Only you see these results: the catalog did not keep them.";
  return null;
}

/** A table's rules against its results: "3 of 4 rules pass", or that they did not run yet. */
export function rulesSummary(
  rules: { column: string; rule: DataRule }[],
  results: Record<string, DataRuleResult> | undefined,
): string {
  if (rules.length === 0) return "";
  const count = `${rules.length} ${rules.length === 1 ? t("dataRules.ruleOne") : t("dataRules.ruleMany")}`;
  const found = rules.map((r) => results?.[ruleKey(r.column, r.rule)]).filter((r) => !!r);
  if (found.length === 0) return t("dataRules.notRunYetCount", { count });
  const passing = found.filter((r) => outcomeOf(r as DataRuleResult) === "pass").length;
  const waiting = rules.length - found.length;
  const text = t("dataRules.passingOf", { passing, count });
  return waiting > 0 ? t("dataRules.withWaiting", { text, waiting }) : text;
}

const asNumber = (text: string): number | null => {
  const n = Number(text);
  return text.trim() !== "" && Number.isFinite(n) ? n : null;
};

const TRUE_OR_FALSE: Record<string, boolean> = { true: true, false: false };

/** The rule a filled-in form describes, or what is wrong with it. */
export function buildRule(
  kind: string,
  draft: Record<string, string>,
  dtype: Dtype,
): { rule: DataRule } | { error: string } {
  const text = (key: string) => (draft[key] ?? "").trim();
  if (kind === "matches")
    return text("pattern")
      ? { rule: { check: kind, pattern: text("pattern") } }
      : { error: t("dataRules.errPattern") };
  if (kind === "formula")
    return text("expression")
      ? { rule: { check: kind, expression: text("expression") } }
      : { error: t("dataRules.errFormula") };
  if (kind === "one_of") {
    const words = [
      ...new Set(
        text("values")
          .split(",")
          .map((w) => w.trim()),
      ),
    ].filter(Boolean);
    if (words.length === 0) return { error: t("dataRules.errOneValue") };
    if (isBooleanDtype(dtype)) {
      const answers = words.map((w) => TRUE_OR_FALSE[w.toLowerCase()]);
      return answers.some((a) => a === undefined)
        ? { error: t("dataRules.errBoolean") }
        : { rule: { check: kind, values: [...new Set(answers)] } };
    }
    if (!isNumericDtype(dtype)) return { rule: { check: kind, values: words } };
    const numbers = words.map(asNumber);
    return numbers.some((n) => n === null)
      ? { error: t("dataRules.errNumbers") }
      : { rule: { check: kind, values: numbers } };
  }
  if (kind === "between" || kind === "length") {
    const ends: { min?: number; max?: number } = {};
    for (const end of ["min", "max"] as const) {
      if (!text(end)) continue;
      const n = asNumber(text(end));
      if (n === null || (kind === "length" && (!Number.isInteger(n) || n < 0)))
        return { error: kind === "length" ? "Give whole numbers of 0 or more." : "Give numbers." };
      ends[end] = n;
    }
    if (ends.min === undefined && ends.max === undefined)
      return { error: t("dataRules.errMinOrMax") };
    if (ends.min !== undefined && ends.max !== undefined && ends.min > ends.max)
      return { error: t("dataRules.errMinMax") };
    return { rule: { check: kind, ...ends } };
  }
  return { rule: { check: kind } };
}
