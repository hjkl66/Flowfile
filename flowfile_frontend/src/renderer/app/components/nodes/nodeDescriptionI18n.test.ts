import { describe, expect, it } from "vitest";
import { localizeNodeDescription } from "./nodeDescriptionI18n";

// A stand-in for the locale: every key "exists" and echoes its params, so the
// test checks which rule fired and what it captured.
const echo = (key: string, params: Record<string, string>) =>
  `${key}(${Object.entries(params)
    .map(([k, v]) => `${k}=${v}`)
    .join(",")})`;

const noTranslations = () => null;

describe("localizeNodeDescription", () => {
  it("captures the subflow port name", () => {
    expect(localizeNodeDescription("flow_input", "Subflow input 'orders'", echo)).toBe(
      "nodeUi.flowInput.portLabel(name=orders)",
    );
  });

  it("leaves the server text alone when the locale has no entry", () => {
    expect(localizeNodeDescription("sample", "Random 10 rows", noTranslations)).toBe(
      "Random 10 rows",
    );
  });

  it("localizes the sample variants", () => {
    expect(localizeNodeDescription("sample", "Random 10 rows", echo)).toBe(
      "nodeDesc.randomRows(count=10)",
    );
    expect(localizeNodeDescription("sample", "Random 2.5% of rows", echo)).toBe(
      "nodeDesc.randomPercent(percent=2.5)",
    );
    expect(localizeNodeDescription("sample", "First 100 rows", echo)).toBe(
      "nodeDesc.firstRows(count=100)",
    );
  });

  it("only applies a rule to its own node type", () => {
    // "Catalog: sales" is a catalog writer sentence; a sample node must not take it.
    expect(localizeNodeDescription("sample", "Catalog: sales", echo)).toBe("Catalog: sales");
  });

  it("localizes joins and their keys", () => {
    expect(localizeNodeDescription("join", "left join on id", echo)).toBe(
      "nodeDesc.joinOn(how=left,keys=id)",
    );
    expect(localizeNodeDescription("join", "inner join", echo)).toBe(
      "nodeDesc.joinPlain(how=inner)",
    );
  });

  it("handles fixed sentences", () => {
    expect(localizeNodeDescription("cross_join", "Cross join", echo)).toBe("nodeDesc.crossJoin()");
    expect(localizeNodeDescription("catalog_writer", "Write to Catalog", echo)).toBe(
      "nodeDesc.writeCatalog()",
    );
  });

  it("returns unknown text unchanged", () => {
    expect(localizeNodeDescription("sample", "a description I typed", echo)).toBe(
      "a description I typed",
    );
    expect(localizeNodeDescription(undefined, "Random 10 rows", echo)).toBe("Random 10 rows");
    expect(localizeNodeDescription("sample", "", echo)).toBe("");
  });
});
