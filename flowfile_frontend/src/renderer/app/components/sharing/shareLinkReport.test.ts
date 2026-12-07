import { describe, expect, it } from "vitest";

import type { ShareLinkNodeReport, ShareLinkResponse } from "../../api/shareLink.api";
import {
  DEFAULT_PLACEHOLDER_REASON_KEY,
  LONG_LINK_HINT_KEY,
  LONG_LINK_THRESHOLD,
  PLACEHOLDER_HEADLINE_KEY,
  PRIVACY_NOTE_KEY,
  READY_TO_SHARE_KEY,
  TOO_LARGE_HEADLINE_KEY,
  backendTextKey,
  localFileNote,
  needsLongLinkHint,
  nodeReason,
  placeholderRows,
  shareNotes,
  summarizeReport,
} from "./shareLinkReport";

const supported = (id: number, type = "filter"): ShareLinkNodeReport => ({
  node_id: id,
  node_type: type,
  status: "supported",
});

const placeholder = (
  id: number,
  type = "database_reader",
  reason = "Reads a database",
): ShareLinkNodeReport => ({
  node_id: id,
  node_type: type,
  status: "placeholder",
  reason,
});

function makeResponse(overrides: Partial<ShareLinkResponse> = {}): ShareLinkResponse {
  return {
    url: "https://demo.flowfile.org/designer#flow=abc",
    hash_chars: 120,
    compatible: true,
    nodes_report: [supported(1), supported(2)],
    warnings: [],
    placeholder_count: 0,
    local_file_nodes: [],
    ...overrides,
  };
}

describe("summarizeReport", () => {
  it("reports a fully compatible flow as ready", () => {
    const summary = summarizeReport(makeResponse());
    expect(summary).toEqual({
      okCount: 2,
      placeholderCount: 0,
      total: 2,
      headlineKey: READY_TO_SHARE_KEY,
      headlineParams: { count: 0, total: 2 },
      severity: "success",
    });
  });

  it("counts placeholders in the headline of a degraded flow", () => {
    const summary = summarizeReport(
      makeResponse({
        compatible: false,
        placeholder_count: 1,
        nodes_report: [supported(1), placeholder(2), supported(3)],
      }),
    );
    expect(summary.severity).toBe("warning");
    expect(summary.headlineKey).toBe(PLACEHOLDER_HEADLINE_KEY);
    expect(summary.headlineParams).toEqual({ count: 1, total: 3 });
    expect(summary.okCount).toBe(2);
    expect(summary.placeholderCount).toBe(1);
  });

  it("treats a null url as the too-large refusal regardless of compatibility", () => {
    const summary = summarizeReport(makeResponse({ url: null }));
    expect(summary.severity).toBe("error");
    expect(summary.headlineKey).toBe(TOO_LARGE_HEADLINE_KEY);
  });

  it("never returns a negative ok count when the backend counts disagree", () => {
    const summary = summarizeReport(
      makeResponse({ compatible: false, placeholder_count: 5, nodes_report: [placeholder(1)] }),
    );
    expect(summary.okCount).toBe(0);
  });
});

describe("placeholderRows / nodeReason", () => {
  it("keeps only placeholder entries", () => {
    const rows = placeholderRows(
      makeResponse({ nodes_report: [supported(1), placeholder(2), supported(3), placeholder(4)] }),
    );
    expect(rows.map((r) => r.node_id)).toEqual([2, 4]);
  });

  it("falls back to null when the backend sends no reason", () => {
    expect(nodeReason({ node_id: 1, node_type: "polars_code", status: "placeholder" })).toBeNull();
    expect(
      nodeReason({ node_id: 1, node_type: "polars_code", status: "placeholder", reason: "  " }),
    ).toBeNull();
    expect(DEFAULT_PLACEHOLDER_REASON_KEY).toBeTruthy();
    expect(nodeReason(placeholder(1))).toBe("Reads a database");
  });
});

describe("needsLongLinkHint", () => {
  it.each([
    [0, false],
    [LONG_LINK_THRESHOLD, false],
    [LONG_LINK_THRESHOLD + 1, true],
  ])("hash of %i chars -> %s", (chars, expected) => {
    expect(needsLongLinkHint(chars)).toBe(expected);
  });
});

describe("localFileNote", () => {
  it("is absent when no node reads a local file", () => {
    expect(localFileNote([])).toBeNull();
  });

  it("carries the node count so the note can be translated", () => {
    expect(localFileNote([3])).toEqual({
      key: "shareLinkDialog.localFileNote",
      params: { count: 1 },
    });
  });
});

describe("shareNotes", () => {
  it("always includes the privacy line and appends backend warnings", () => {
    const notes = shareNotes(makeResponse({ warnings: ["Flow parameters are not shared."] }));
    expect(notes).toEqual([{ key: PRIVACY_NOTE_KEY }, { text: "Flow parameters are not shared." }]);
  });

  it("leads with the local-file note and adds the long-link hint", () => {
    const notes = shareNotes(
      makeResponse({ local_file_nodes: [4], hash_chars: LONG_LINK_THRESHOLD + 1 }),
    );
    const keys = notes.map((note) => ("key" in note ? note.key : note.text));
    expect(keys).toEqual(["shareLinkDialog.localFileNote", PRIVACY_NOTE_KEY, LONG_LINK_HINT_KEY]);
  });
});

describe("backendTextKey", () => {
  it("maps a fixed backend sentence", () => {
    expect(backendTextKey("Not available in the browser version")).toEqual({
      key: "shareLinkDialog.reason.absent",
    });
  });

  it("pulls the aggregation out of a parameterised sentence", () => {
    expect(backendTextKey("The browser group by has no 'median' aggregation")).toEqual({
      key: "shareLinkDialog.reason.groupAgg",
      params: { agg: "median" },
    });
  });

  it("keeps a local-file warning's node id and path", () => {
    expect(
      backendTextKey(
        "Node 6 reads the local file '355.csv'. The recipient has to supply that file in the browser.",
      ),
    ).toEqual({
      key: "shareLinkDialog.warning.localFile",
      params: { node: "6", file: "355.csv" },
    });
  });

  it("returns null for text it cannot recognise", () => {
    expect(backendTextKey("Join keys diverged in an unexpected way")).toBeNull();
  });
});
