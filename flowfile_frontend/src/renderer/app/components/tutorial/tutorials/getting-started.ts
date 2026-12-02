// Getting Started Tutorial - guides users through creating their first flow.
// Every instructed action advances on the real app event; reading steps block
// stray clicks; steps auto-skip when their outcome already exists.
import {
  firstNodeOfItem,
  hasEdgeBetweenItems,
  hasNodeOfItem,
  type Tutorial,
  type TutorialContext,
} from "../tutorial-engine";
import { useEditorStore, useFlowStore, useNodeStore } from "../../../stores/column-store";
import i18n from "../../../i18n";
import { translateServerMessage } from "../../../i18n/serverMessages";

// Step copy lives in the locale catalogues; the getters below resolve it when
// the step renders, so switching language applies immediately.
const tc = (key: string, params: Record<string, unknown> = {}): string =>
  translateServerMessage(i18n.global.t(key, params));

// Apply pending settings before closing: unmounting the drawer in the same
// tick kills the watcher that normally pushes settings on node deselect.
const closeSettingsDrawer = () => {
  const editorStore = useEditorStore();
  const nodeStore = useNodeStore();
  editorStore.pushNodeData();
  nodeStore.nodeId = -1;
  editorStore.isDrawerOpen = false;
  editorStore.activeDrawerComponent = null;
};

// Bring an off-view target node into view; skip when everything is visible —
// re-fitting a visible canvas can shove nodes under the floating palette.
const fitCanvas = () => {
  const vueFlow = useFlowStore().vueFlowInstance;
  if (!vueFlow?.fitView) return;
  const nodes = vueFlow.getNodes?.value ?? [];
  if (!nodes.length) return;
  const viewport = vueFlow.viewport?.value;
  const dims = vueFlow.dimensions?.value;
  if (!viewport || !dims || !(dims.width > 0)) return;
  const allVisible = nodes.every((node: any) => {
    const pos = node.computedPosition ?? node.position;
    const width = (node.dimensions?.width ?? 100) * viewport.zoom;
    const height = (node.dimensions?.height ?? 60) * viewport.zoom;
    const left = pos.x * viewport.zoom + viewport.x;
    const top = pos.y * viewport.zoom + viewport.y;
    return left >= 0 && top >= 0 && left + width <= dims.width && top + height <= dims.height;
  });
  if (allVisible) return;
  vueFlow.fitView({ padding: 0.3, duration: 300 });
};

const SAMPLE_ROWS = [
  { country: "USA", product: "Widget", revenue: 1000 },
  { country: "Germany", product: "Gadget", revenue: 2500 },
  { country: "France", product: "Widget", revenue: 1800 },
  { country: "USA", product: "Gadget", revenue: 3200 },
  { country: "Germany", product: "Widget", revenue: 1500 },
  { country: "France", product: "Gadget", revenue: 2100 },
];
const SAMPLE_JSON = `[${SAMPLE_ROWS.map((row) => JSON.stringify(row)).join(",\n")}]`;
const SAMPLE_JSON_HTML = `[${SAMPLE_ROWS.map((row) => JSON.stringify(row)).join(",<br>")}]`;
const sampleParams = {
  sampleHtml: SAMPLE_JSON_HTML,
  sampleEncoded: encodeURIComponent(SAMPLE_JSON),
};

const nodeTarget = (item: string) => (ctx: TutorialContext) => {
  const id = firstNodeOfItem(ctx, item);
  return id === undefined ? null : `.vue-flow__node[data-id="${id}"]`;
};

const settingsOpenFor = (ctx: TutorialContext, item: string) =>
  ctx.openSettingsNodeId !== null && (ctx.nodesByItem[item] ?? []).includes(ctx.openSettingsNodeId);

const wrongNodeHint = (wanted: string) => (ev: { type: string; nodeItem?: string }) =>
  ev.type === "node-added" && ev.nodeItem !== wanted
    ? tc("tutorial.gettingStarted.wrongNode", {
        node:
          wanted === "output" ? "Write data" : wanted === "group_by" ? "Group By" : "Manual Input",
      })
    : null;

const wrongEdgeHint = (description: string) => (ev: { type: string }) =>
  ev.type === "edge-connected" ? `Connected — but not the right pair. ${description}` : null;

const wrongSettingsHint = (wanted: string) => (ev: { type: string }) =>
  ev.type === "node-settings-opened"
    ? tc("tutorial.gettingStarted.wrongSettings", { node: wanted })
    : null;

export const gettingStartedTutorial: Tutorial = {
  id: "getting-started",
  get name() {
    return tc("tutorial.gettingStarted.name");
  },
  get description() {
    return tc("tutorial.gettingStarted.description");
  },
  steps: [
    {
      id: "welcome",
      get title() {
        return tc("tutorial.gettingStarted.welcome.title");
      },
      get content() {
        return tc("tutorial.gettingStarted.welcome.content", sampleParams);
      },
      position: "center",
      interaction: "modal",
      centerInScreen: true,
      showPrevButton: false,
    },

    {
      id: "create-flow",
      get title() {
        return tc("tutorial.gettingStarted.create-flow.title");
      },
      get content() {
        return tc("tutorial.gettingStarted.create-flow.content", sampleParams);
      },
      target: "[data-tutorial='quick-create-main-btn']",
      position: "bottom",
      interaction: "spotlight",
      advanceWhen: { event: "flow-created" },
      isSatisfied: (ctx) => (ctx.flowId ?? 0) > 0,
      get hint() {
        return tc("tutorial.gettingStarted.create-flow.hint");
      },
      showNextButton: false,
      highlightPadding: 4,
    },

    {
      id: "orientation",
      get title() {
        return tc("tutorial.gettingStarted.orientation.title");
      },
      get content() {
        return tc("tutorial.gettingStarted.orientation.content", sampleParams);
      },
      target: "[data-tutorial='node-list']",
      position: "right",
      interaction: "modal",
      highlightPadding: 4,
    },

    {
      id: "add-manual-input",
      get title() {
        return tc("tutorial.gettingStarted.add-manual-input.title");
      },
      get content() {
        return tc("tutorial.gettingStarted.add-manual-input.content", sampleParams);
      },
      target: "[data-tutorial-node='manual_input']",
      position: "right",
      interaction: "free",
      requires: ["flow"],
      advanceWhen: { event: "node-added", nodeItem: "manual_input" },
      isSatisfied: (ctx) => hasNodeOfItem(ctx, "manual_input"),
      wrongActionHint: wrongNodeHint("manual_input"),
      get hint() {
        return tc("tutorial.gettingStarted.add-manual-input.hint");
      },
      highlightPadding: 4,
    },

    {
      id: "open-input-settings",
      get title() {
        return tc("tutorial.gettingStarted.open-input-settings.title");
      },
      get content() {
        return tc("tutorial.gettingStarted.open-input-settings.content", sampleParams);
      },
      target: nodeTarget("manual_input"),
      position: "left",
      interaction: "free",
      requires: ["flow", "manual_input"],
      advanceWhen: { event: "node-settings-opened", nodeOfItem: "manual_input" },
      isSatisfied: (ctx) => settingsOpenFor(ctx, "manual_input"),
      wrongActionHint: wrongSettingsHint("Manual Input"),
      get hint() {
        return tc("tutorial.gettingStarted.open-input-settings.hint");
      },
      onEnter: fitCanvas,
    },

    {
      id: "enter-sample-data",
      get title() {
        return tc("tutorial.gettingStarted.enter-sample-data.title");
      },
      get content() {
        return tc("tutorial.gettingStarted.enter-sample-data.content", sampleParams);
      },
      target: "#rightDrawer",
      position: "left",
      interaction: "free",
      requires: ["flow", "manual_input"],
      nextLabel: "Done",
      highlightPadding: 4,
      onExit: closeSettingsDrawer,
    },

    {
      id: "add-group-by",
      get title() {
        return tc("tutorial.gettingStarted.add-group-by.title");
      },
      get content() {
        return tc("tutorial.gettingStarted.add-group-by.content", sampleParams);
      },
      target: "[data-tutorial-node='group_by']",
      position: "right",
      interaction: "free",
      requires: ["flow"],
      advanceWhen: { event: "node-added", nodeItem: "group_by" },
      isSatisfied: (ctx) => hasNodeOfItem(ctx, "group_by"),
      wrongActionHint: wrongNodeHint("group_by"),
      get hint() {
        return tc("tutorial.gettingStarted.add-group-by.hint");
      },
      highlightPadding: 4,
    },

    {
      id: "connect-input-to-groupby",
      get title() {
        return tc("tutorial.gettingStarted.connect-input-to-groupby.title");
      },
      get content() {
        return tc("tutorial.gettingStarted.connect-input-to-groupby.content", sampleParams);
      },
      target: nodeTarget("manual_input"),
      secondaryTarget: nodeTarget("group_by"),
      tooltipCorner: true,
      position: "right",
      interaction: "free",
      requires: ["flow", "manual_input", "group_by"],
      advanceWhen: { event: "edge-connected", betweenItems: ["manual_input", "group_by"] },
      isSatisfied: (ctx) => hasEdgeBetweenItems(ctx, "manual_input", "group_by"),
      wrongActionHint: wrongEdgeHint(
        "Drag from Manual Input's right handle to Group By's left handle.",
      ),
      get hint() {
        return tc("tutorial.gettingStarted.connect-input-to-groupby.hint");
      },
      onEnter: fitCanvas,
    },

    {
      id: "open-groupby-settings",
      get title() {
        return tc("tutorial.gettingStarted.open-groupby-settings.title");
      },
      get content() {
        return tc("tutorial.gettingStarted.open-groupby-settings.content", sampleParams);
      },
      target: nodeTarget("group_by"),
      position: "left",
      interaction: "free",
      requires: ["flow", "group_by"],
      advanceWhen: { event: "node-settings-opened", nodeOfItem: "group_by" },
      isSatisfied: (ctx) => settingsOpenFor(ctx, "group_by"),
      wrongActionHint: wrongSettingsHint("Group By"),
      get hint() {
        return tc("tutorial.gettingStarted.open-groupby-settings.hint");
      },
      onEnter: fitCanvas,
    },

    {
      id: "configure-groupby",
      get title() {
        return tc("tutorial.gettingStarted.configure-groupby.title");
      },
      get content() {
        return tc("tutorial.gettingStarted.configure-groupby.content", sampleParams);
      },
      target: "#rightDrawer",
      position: "left",
      interaction: "free",
      requires: ["flow", "group_by"],
      nextLabel: "Done",
      highlightPadding: 4,
      onExit: closeSettingsDrawer,
    },

    {
      id: "add-write-data",
      get title() {
        return tc("tutorial.gettingStarted.add-write-data.title");
      },
      get content() {
        return tc("tutorial.gettingStarted.add-write-data.content", sampleParams);
      },
      target: "[data-tutorial-node='output']",
      position: "right",
      interaction: "free",
      requires: ["flow"],
      advanceWhen: { event: "node-added", nodeItem: "output" },
      isSatisfied: (ctx) => hasNodeOfItem(ctx, "output"),
      wrongActionHint: wrongNodeHint("output"),
      get hint() {
        return tc("tutorial.gettingStarted.add-write-data.hint");
      },
      highlightPadding: 4,
    },

    {
      id: "connect-groupby-to-write",
      get title() {
        return tc("tutorial.gettingStarted.connect-groupby-to-write.title");
      },
      get content() {
        return tc("tutorial.gettingStarted.connect-groupby-to-write.content", sampleParams);
      },
      target: nodeTarget("group_by"),
      secondaryTarget: nodeTarget("output"),
      tooltipCorner: true,
      position: "right",
      interaction: "free",
      requires: ["flow", "group_by", "output"],
      advanceWhen: { event: "edge-connected", betweenItems: ["group_by", "output"] },
      isSatisfied: (ctx) => hasEdgeBetweenItems(ctx, "group_by", "output"),
      wrongActionHint: wrongEdgeHint(
        "Drag from Group By's right handle to Write data's left handle.",
      ),
      get hint() {
        return tc("tutorial.gettingStarted.connect-groupby-to-write.hint");
      },
      onEnter: fitCanvas,
    },

    {
      id: "open-write-settings",
      get title() {
        return tc("tutorial.gettingStarted.open-write-settings.title");
      },
      get content() {
        return tc("tutorial.gettingStarted.open-write-settings.content", sampleParams);
      },
      target: nodeTarget("output"),
      position: "left",
      interaction: "free",
      requires: ["flow", "output"],
      advanceWhen: { event: "node-settings-opened", nodeOfItem: "output" },
      isSatisfied: (ctx) => settingsOpenFor(ctx, "output"),
      wrongActionHint: wrongSettingsHint("Write data"),
      get hint() {
        return tc("tutorial.gettingStarted.open-write-settings.hint");
      },
      onEnter: fitCanvas,
    },

    {
      id: "configure-write-data",
      get title() {
        return tc("tutorial.gettingStarted.configure-write-data.title");
      },
      get content() {
        return tc("tutorial.gettingStarted.configure-write-data.content", sampleParams);
      },
      target: "#rightDrawer",
      position: "left",
      interaction: "free",
      requires: ["flow", "output"],
      nextLabel: "Done",
      highlightPadding: 4,
      onExit: closeSettingsDrawer,
    },

    {
      id: "open-flow-settings",
      get title() {
        return tc("tutorial.gettingStarted.open-flow-settings.title");
      },
      get content() {
        return tc("tutorial.gettingStarted.open-flow-settings.content", sampleParams);
      },
      target: "[data-tutorial='settings-btn']",
      position: "bottom",
      interaction: "spotlight",
      requires: ["flow"],
      advanceWhen: { event: "flow-settings-opened" },
      isSatisfied: (ctx) => ctx.flowSettingsOpened,
      get hint() {
        return tc("tutorial.gettingStarted.open-flow-settings.hint");
      },
      showNextButton: false,
      highlightPadding: 4,
    },

    {
      id: "execution-settings",
      get title() {
        return tc("tutorial.gettingStarted.execution-settings.title");
      },
      get content() {
        return tc("tutorial.gettingStarted.execution-settings.content", sampleParams);
      },
      position: "center",
      corner: "bottom-left",
      interaction: "free",
      veil: false,
      requires: ["flow"],
      nextLabel: "Done",
    },

    {
      id: "run-flow",
      get title() {
        return tc("tutorial.gettingStarted.run-flow.title");
      },
      get content() {
        return tc("tutorial.gettingStarted.run-flow.content", sampleParams);
      },
      target: "[data-tutorial='run-btn']",
      position: "bottom",
      interaction: "spotlight",
      requires: ["flow"],
      advanceWhen: { event: "flow-run-started" },
      isSatisfied: (ctx) => ctx.runStarted,
      get hint() {
        return tc("tutorial.gettingStarted.run-flow.hint");
      },
      showNextButton: false,
      highlightPadding: 4,
    },

    {
      id: "watch-run",
      get title() {
        return tc("tutorial.gettingStarted.watch-run.title");
      },
      get content() {
        return tc("tutorial.gettingStarted.watch-run.content", sampleParams);
      },
      position: "center",
      interaction: "free",
      advanceWhen: { event: "flow-run-completed" },
      isSatisfied: (ctx) => ctx.runCompleted,
      get hint() {
        return tc("tutorial.gettingStarted.watch-run.hint");
      },
    },

    {
      id: "view-results",
      get title() {
        return tc("tutorial.gettingStarted.view-results.title");
      },
      get content() {
        return tc("tutorial.gettingStarted.view-results.content", sampleParams);
      },
      position: "center",
      interaction: "free",
    },

    {
      id: "layout-controls",
      get title() {
        return tc("tutorial.gettingStarted.layout-controls.title");
      },
      get content() {
        return tc("tutorial.gettingStarted.layout-controls.content", sampleParams);
      },
      target: "[data-tutorial='layout-trigger-btn']",
      position: "beside",
      // clears the Layout Controls panel (60px offset + 238px wide, see
      // layoutControls.vue) so the row reads [button][panel][card]
      sideOffset: 314,
      compact: true,
      interaction: "free",
      spotlightShape: "circle",
      highlightPadding: 6,
    },

    {
      id: "save-flow",
      get title() {
        return tc("tutorial.gettingStarted.save-flow.title");
      },
      get content() {
        return tc("tutorial.gettingStarted.save-flow.content", sampleParams);
      },
      target: "[data-tutorial='save-btn']",
      position: "bottom",
      interaction: "free",
      requires: ["flow"],
      advanceWhen: [{ event: "save-dialog-opened" }, { event: "flow-saved" }],
      isSatisfied: (ctx) => ctx.flowSaved || ctx.saveDialogOpen,
      get hint() {
        return tc("tutorial.gettingStarted.save-flow.hint");
      },
      showNextButton: false,
      highlightPadding: 4,
    },

    {
      id: "save-location",
      get title() {
        return tc("tutorial.gettingStarted.save-location.title");
      },
      get content() {
        return tc("tutorial.gettingStarted.save-location.content", sampleParams);
      },
      position: "center",
      corner: "bottom-left",
      interaction: "free",
      veil: false,
      requires: ["flow"],
      advanceWhen: { event: "flow-saved" },
      isSatisfied: (ctx) => ctx.flowSaved,
      get hint() {
        return tc("tutorial.gettingStarted.save-location.hint");
      },
      showNextButton: false,
    },

    {
      id: "generate-code",
      get title() {
        return tc("tutorial.gettingStarted.generate-code.title");
      },
      get content() {
        return tc("tutorial.gettingStarted.generate-code.content", sampleParams);
      },
      target: "[data-tutorial='generate-code-btn']",
      position: "bottom",
      interaction: "spotlight",
      advanceWhen: { event: "code-generator-opened" },
      isSatisfied: (ctx) => ctx.codeGeneratorOpened,
      get hint() {
        return tc("tutorial.gettingStarted.generate-code.hint");
      },
      showNextButton: false,
      highlightPadding: 4,
    },

    {
      id: "code-preview",
      get title() {
        return tc("tutorial.gettingStarted.code-preview.title");
      },
      get content() {
        return tc("tutorial.gettingStarted.code-preview.content", sampleParams);
      },
      position: "center",
      interaction: "free",
      veil: false,
    },

    {
      id: "completion",
      get title() {
        return tc("tutorial.gettingStarted.completion.title");
      },
      get content() {
        return tc("tutorial.gettingStarted.completion.content", sampleParams);
      },
      position: "center",
      interaction: "modal",
      centerInScreen: true,
      showPrevButton: false,
      canSkip: false,
    },
  ],
};

export default gettingStartedTutorial;
