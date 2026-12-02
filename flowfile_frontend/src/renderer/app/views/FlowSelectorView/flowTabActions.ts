// Pure tab-menu logic for the flow tab strip — no Vue/axios imports so it stays unit-testable.
import type { ContextMenuOption } from "../../components/common/ContextMenu/types";

export type TabCloseAction = "close" | "close-others" | "close-all" | "close-left" | "close-right";

/** Flow ids to close for a tab action, in tab order. Unknown target → no-op. */
export function computeCloseTargets(
  flowIds: number[],
  targetId: number,
  action: TabCloseAction,
): number[] {
  const index = flowIds.indexOf(targetId);
  if (index === -1) return [];
  switch (action) {
    case "close":
      return [targetId];
    case "close-others":
      return flowIds.filter((id) => id !== targetId);
    case "close-all":
      return [...flowIds];
    case "close-left":
      return flowIds.slice(0, index);
    case "close-right":
      return flowIds.slice(index + 1);
  }
}

// English fallbacks keep the pure function usable (and readable in tests) without
// an i18n instance; the view passes vue-i18n's `t`.
const DEFAULT_LABELS: Record<string, string> = {
  "flowTab.rename": "Rename",
  "flowTab.close": "Close",
  "flowTab.closeOthers": "Close Others",
  "flowTab.closeAll": "Close All",
  "flowTab.closeLeft": "Close Tabs to the Left",
  "flowTab.closeRight": "Close Tabs to the Right",
};

export function tabMenuOptions(
  flowIds: number[],
  targetId: number,
  translate: (key: string) => string = (key) => DEFAULT_LABELS[key] ?? key,
): ContextMenuOption[] {
  const index = flowIds.indexOf(targetId);
  const count = flowIds.length;
  return [
    { label: translate("flowTab.rename"), action: "rename" },
    { label: translate("flowTab.close"), action: "close" },
    { label: translate("flowTab.closeOthers"), action: "close-others", disabled: count <= 1 },
    { label: translate("flowTab.closeAll"), action: "close-all" },
    {
      label: translate("flowTab.closeLeft"),
      action: "close-left",
      disabled: index <= 0,
    },
    {
      label: translate("flowTab.closeRight"),
      action: "close-right",
      disabled: index >= count - 1,
    },
  ];
}

interface TabState {
  has_unsaved_changes?: boolean;
  save_note?: string | null;
}

/** A tab's flow with what core now says of it: unsaved changes, and the note of the catalog it came from, which
 * marks the tab while the catalog sends one and leaves it when the catalog stops (a publish). */
export function withSettings<T extends TabState>(flow: T, settings: TabState): T {
  return {
    ...flow,
    has_unsaved_changes: settings.has_unsaved_changes,
    save_note: settings.save_note ?? null,
  };
}
