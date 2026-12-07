// The palette's layout, as the person arranged it in the palette manager: the
// order of the groups, the order inside each group, and an operator's group when
// it was moved out of the one its node file declares.
//
// Two layers: a personal arrangement kept in this browser, and a shared one an
// admin saved for everyone on the install. The personal one wins when it exists,
// so a person who arranged the palette keeps it while everyone else starts from
// the team's.
import { computed, ref } from "vue";
import i18n from "../../i18n";

/** Loaded on demand: importing the API at module level drags axios (and the auth
 * service it initialises) into every consumer, unit tests included. */
const loadApi = () => import("../../api/paletteLayout.api");

export const PALETTE_LAYOUT_KEY = "nodeList.paletteLayout.v1";

export interface PaletteLayout {
  /** Group keys, first one first; a key that is not listed keeps its default place. */
  groupOrder: string[];
  /** Per group key, the operator keys in display order; unlisted ones keep theirs. */
  nodeOrder: Record<string, string[]>;
  /** An operator key → the group key it was moved to. */
  nodeGroup: Record<string, string>;
}

const EMPTY: PaletteLayout = { groupOrder: [], nodeOrder: {}, nodeGroup: {} };

function normalise(raw: Partial<PaletteLayout> | null | undefined): PaletteLayout {
  if (!raw || typeof raw !== "object") return { ...EMPTY };
  return {
    groupOrder: Array.isArray(raw.groupOrder)
      ? raw.groupOrder.filter((k): k is string => typeof k === "string")
      : [],
    nodeOrder:
      raw.nodeOrder && typeof raw.nodeOrder === "object"
        ? (raw.nodeOrder as Record<string, string[]>)
        : {},
    nodeGroup:
      raw.nodeGroup && typeof raw.nodeGroup === "object"
        ? (raw.nodeGroup as Record<string, string>)
        : {},
  };
}

function readPersonal(): PaletteLayout | null {
  try {
    const raw = localStorage.getItem(PALETTE_LAYOUT_KEY);
    return raw ? normalise(JSON.parse(raw) as Partial<PaletteLayout>) : null;
  } catch {
    return null;
  }
}

/** This browser's arrangement; null when the person never made one. */
export const personalLayout = ref<PaletteLayout | null>(readPersonal());
/** The arrangement an admin saved for everyone; null when nobody saved one. */
export const teamLayout = ref<PaletteLayout | null>(null);
/** Who saved the team layout, and when — shown in the manager. */
export const teamLayoutMeta = ref<{ updatedAt: string | null; updatedBy: string | null }>({
  updatedAt: null,
  updatedBy: null,
});

/** What the palette uses: personal first, then the team's, then built-in. */
export const paletteLayout = computed<PaletteLayout>(
  () => personalLayout.value ?? teamLayout.value ?? EMPTY,
);

/** Read the shared arrangement once at startup (signed-in people only). */
export async function loadTeamPaletteLayout(): Promise<void> {
  try {
    const { PaletteLayoutApi } = await loadApi();
    const shared = await PaletteLayoutApi.get();
    teamLayout.value = shared.layout ? normalise(shared.layout) : null;
    teamLayoutMeta.value = { updatedAt: shared.updated_at, updatedBy: shared.updated_by };
  } catch {
    // Offline or not signed in: the palette keeps its built-in order.
  }
}

/** Save this browser's arrangement. */
export function savePaletteLayout(next: PaletteLayout): void {
  personalLayout.value = next;
  try {
    localStorage.setItem(PALETTE_LAYOUT_KEY, JSON.stringify(next));
  } catch {
    // Best-effort, like the other palette preferences.
  }
}

export function clearPersonalLayout(): void {
  personalLayout.value = null;
  try {
    localStorage.removeItem(PALETTE_LAYOUT_KEY);
  } catch {
    // Best-effort.
  }
}

/** Save for everyone, and drop the personal copy so this browser shows it too. */
export async function publishTeamLayout(next: PaletteLayout): Promise<void> {
  const { PaletteLayoutApi } = await loadApi();
  const saved = await PaletteLayoutApi.save(next);
  teamLayout.value = normalise(saved.layout ?? next);
  teamLayoutMeta.value = { updatedAt: saved.updated_at, updatedBy: saved.updated_by };
  clearPersonalLayout();
}

export async function clearTeamLayout(): Promise<void> {
  const { PaletteLayoutApi } = await loadApi();
  await PaletteLayoutApi.clear();
  teamLayout.value = null;
  teamLayoutMeta.value = { updatedAt: null, updatedBy: null };
}

/** Whether anything was arranged (either layer), so the manager can offer "reset". */
export function hasPaletteLayout(layout: PaletteLayout = paletteLayout.value): boolean {
  return (
    layout.groupOrder.length > 0 ||
    Object.keys(layout.nodeOrder).length > 0 ||
    Object.keys(layout.nodeGroup).length > 0
  );
}

/**
 * The group an operator shows in: the one it was moved to, else the one its node
 * file declares.
 */
export function groupKeyOf(item: string, declared: string | undefined): string {
  const moved = paletteLayout.value.nodeGroup[item];
  return moved || declared || "custom";
}

/** The label of a group key, in the UI language. */
export function groupLabel(key: string, fallback?: string): string {
  const builtin = i18n.global.t(`palette.groups.${key}`);
  return builtin === `palette.groups.${key}` ? fallback || key : builtin;
}
