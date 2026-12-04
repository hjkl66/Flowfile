/**
 * Localizes the English default descriptions the backend derives from a node's
 * settings ("Random 10 rows", "Union (inner)", "Catalog: sales").
 *
 * Keyed by the catalogue `item`, so a rule only ever runs against the node type
 * it was written for and cannot rewrite another type's text. Values the user
 * typed themselves, and descriptions of types without a rule, are returned
 * unchanged. `translate` returns null when the active locale has no entry, which
 * keeps the English UI byte-identical to what the server sends.
 */

export type DescriptionTranslate = (key: string, params: Record<string, string>) => string | null;

interface Rule {
  re: RegExp;
  key: string;
  /** Positional capture groups of ``re``, named for the i18n placeholders. */
  params: string[];
}

const RULES: Record<string, Rule[]> = {
  flow_input: [
    { re: /^Subflow input '(.*)'$/, key: "nodeUi.flowInput.portLabel", params: ["name"] },
  ],
  flow_output: [
    { re: /^Subflow output '(.*)'$/, key: "nodeUi.flowOutput.portLabel", params: ["name"] },
  ],

  sample: [
    { re: /^Random (\d+) rows$/, key: "nodeDesc.randomRows", params: ["count"] },
    { re: /^Random ([\d.]+)% of rows$/, key: "nodeDesc.randomPercent", params: ["percent"] },
    { re: /^First (\d+) rows$/, key: "nodeDesc.firstRows", params: ["count"] },
  ],
  random_split: [{ re: /^(.+)$/, key: "nodeDesc.randomSplit", params: ["splits"] }],

  join: [
    { re: /^(.+) join on (.+)$/, key: "nodeDesc.joinOn", params: ["how", "keys"] },
    { re: /^(.+) join$/, key: "nodeDesc.joinPlain", params: ["how"] },
  ],
  fuzzy_match: [
    { re: /^Fuzzy (.+) join on (.+)$/, key: "nodeDesc.fuzzyJoinOn", params: ["how", "keys"] },
    { re: /^Fuzzy (.+) join$/, key: "nodeDesc.fuzzyJoin", params: ["how"] },
  ],
  cross_join: [{ re: /^Cross join$/, key: "nodeDesc.crossJoin", params: [] }],
  union: [{ re: /^Union \((.+)\)$/, key: "nodeDesc.union", params: ["mode"] }],

  pivot: [
    { re: /^Pivot (.+) by (.+) \((.+)\)$/, key: "nodeDesc.pivot", params: ["value", "by", "agg"] },
  ],
  unpivot: [
    { re: /^Unpivot (.+)$/, key: "nodeDesc.unpivotCols", params: ["cols"] },
    { re: /^Unpivot$/, key: "nodeDesc.unpivot", params: [] },
  ],
  unique: [
    {
      re: /^Unique by (.+) \(keep (.+)\)$/,
      key: "nodeDesc.uniqueBy",
      params: ["cols", "strategy"],
    },
    { re: /^Unique rows \(keep (.+)\)$/, key: "nodeDesc.uniqueRows", params: ["strategy"] },
  ],
  text_to_rows: [
    { re: /^Split (.+) by '(.*)'$/, key: "nodeDesc.splitText", params: ["column", "delimiter"] },
  ],

  api_response: [{ re: /^API response \((.+)\)$/, key: "nodeDesc.apiResponse", params: ["shape"] }],
  run_flow: [{ re: /^Run flow (.+) \((.+)\)$/, key: "nodeDesc.runFlow", params: ["name", "mode"] }],

  catalog_writer: [
    { re: /^Catalog: (.+)$/, key: "nodeDesc.catalogTable", params: ["table"] },
    { re: /^Write to Catalog$/, key: "nodeDesc.writeCatalog", params: [] },
  ],
  catalog_reader: [
    { re: /^SQL: (.+)$/, key: "nodeDesc.catalogSql", params: ["query"] },
    { re: /^Catalog: (.+)$/, key: "nodeDesc.catalogTable", params: ["table"] },
    { re: /^Read from Catalog$/, key: "nodeDesc.readCatalog", params: [] },
  ],
  kafka_source: [
    { re: /^Kafka: (.+)$/, key: "nodeDesc.kafkaTopic", params: ["topic"] },
    { re: /^Kafka Source$/, key: "nodeDesc.kafkaSource", params: [] },
  ],
  database_reader: [
    { re: /^Read from (.+)$/, key: "nodeDesc.readTable", params: ["table"] },
    { re: /^Query: (.+)$/, key: "nodeDesc.querySql", params: ["query"] },
  ],
  database_writer: [
    { re: /^Write to (.+) \((.+)\)$/, key: "nodeDesc.writeTable", params: ["table", "mode"] },
  ],
  cloud_storage_reader: [
    { re: /^Read (.+) \((.+)\)$/, key: "nodeDesc.readCloud", params: ["source", "format"] },
  ],
  cloud_storage_writer: [
    { re: /^Write (.+) \((.+)\)$/, key: "nodeDesc.writeCloud", params: ["target", "format"] },
  ],

  train_model: [
    {
      re: /^Train (.+) '(.*)' on (.+)$/,
      key: "nodeDesc.trainModel",
      params: ["model", "name", "column"],
    },
    { re: /^Train Model$/, key: "nodeDesc.trainModelPlain", params: [] },
  ],
  apply_model: [
    {
      re: /^Apply '(.*)'(.*) -> (.+)$/,
      key: "nodeDesc.applyModel",
      params: ["name", "version", "column"],
    },
    { re: /^Apply Model$/, key: "nodeDesc.applyModelPlain", params: [] },
  ],
  evaluate_model: [
    {
      re: /^Evaluate (.+) vs (.+)$/,
      key: "nodeDesc.evaluateModel",
      params: ["predicted", "actual"],
    },
    { re: /^Evaluate Model$/, key: "nodeDesc.evaluateModelPlain", params: [] },
  ],

  gate: [
    { re: /^Gate: (.+)$/, key: "nodeDesc.gateFormula", params: ["formula"] },
    { re: /^Gate$/, key: "nodeDesc.gate", params: [] },
  ],
  wait_for: [
    { re: /^Wait For$/, key: "nodeDesc.waitFor", params: [] },
    { re: /^Wait For \((\d+).*$/, key: "nodeDesc.waitForDeps", params: ["count"] },
  ],
  graph_solver: [
    { re: /^(.+) -> (.+) as '(.*)'$/, key: "nodeDesc.graphMap", params: ["from", "to", "name"] },
  ],
  explode_hierarchy: [
    {
      re: /^(.+) -> (.+) \((.+)\)$/,
      key: "nodeDesc.explodeHierarchy",
      params: ["parent", "child", "detail"],
    },
  ],
  read: [{ re: /^(.+) \(([a-z_]+)\)$/, key: "nodeDesc.readFile", params: ["name", "format"] }],
  output: [{ re: /^(.+) \(([a-z_]+)\)$/, key: "nodeDesc.writeFile", params: ["name", "format"] }],
};

export function localizeNodeDescription(
  item: string | undefined,
  text: string,
  translate: DescriptionTranslate,
): string {
  if (!text) return text;
  const rules = item ? RULES[item] : undefined;
  if (!rules) return text;
  for (const rule of rules) {
    const match = rule.re.exec(text);
    if (!match) continue;
    const params: Record<string, string> = {};
    rule.params.forEach((name, index) => {
      params[name] = match[index + 1] ?? "";
    });
    const translated = translate(rule.key, params);
    if (translated !== null) return translated;
  }
  return text;
}
