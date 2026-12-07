// Palette grouping: built-in groups first in a fixed order, then dynamic
// custom-category groups (sorted alphabetically) driven by NodeTemplate.node_group
// + node_group_label. Grouping key is always node_group; a custom node whose slug
// matches a built-in group lands there. Extracted from NodeList.vue so the
// hardcoded CategoryKey union dies and the logic is unit-testable.
import { ref, computed, type Ref, type ComputedRef } from "vue";
import i18n from "../../i18n";
import type { NodeTemplate } from "../../types";
import { groupKeyOf, paletteLayout } from "./usePaletteLayout";
import {
  paletteFavorites,
  paletteHidden,
  setPaletteFavorites,
  setPaletteHidden,
  togglePaletteFavorite,
  togglePaletteHidden,
} from "./usePalettePreferences";

const OPEN_STATE_STORAGE_KEY = "nodeList.groupOpenState";
const FAVORITES_STORAGE_KEY = "nodeList.favorites";
const HIDDEN_STORAGE_KEY = "nodeList.hiddenNodes";

// Synthetic groups wrapping the regular palette: favorites on top, hidden at the
// bottom. Namespaced so a custom node's free-form node_group slug can't collide.
export const FAVORITES_GROUP_KEY = "__favorites__";
export const HIDDEN_GROUP_KEY = "__hidden__";

// Fixed built-in order + today's labels (identical to the old CategoryKey map).
// `label` stays the English default (the unit tests and any caller without an
// i18n instance read it); `labelKey` is what the palette renders.
export const BUILTIN_GROUPS: { key: string; label: string; labelKey: string }[] = [
  { key: "input", label: "Input Sources", labelKey: "palette.groups.input" },
  { key: "transform", label: "Transformations", labelKey: "palette.groups.transform" },
  { key: "combine", label: "Combine Operations", labelKey: "palette.groups.combine" },
  { key: "aggregate", label: "Aggregations", labelKey: "palette.groups.aggregate" },
  { key: "ml", label: "Machine Learning", labelKey: "palette.groups.ml" },
  { key: "spatial", label: "Spatial Computing", labelKey: "palette.groups.spatial" },
  { key: "output", label: "Output Operations", labelKey: "palette.groups.output" },
  { key: "custom", label: "User Defined Operations", labelKey: "palette.groups.custom" },
];

const BUILTIN_KEYS = new Set(BUILTIN_GROUPS.map((g) => g.key));

// A group whose registry order reads as random (the spatial nodes register in
// filename order) gets an explicit reading order: read → build → convert →
// analyse → derive → show. Nodes absent from the list keep their relative order
// after the listed ones.
const GROUP_NODE_ORDER: Record<string, string[]> = {
  spatial: [
    "spatial_read",
    "create_points",
    "coordinate_system_conversion",
    "buffer",
    "distance",
    "measure",
    "spatial_join",
    "coordinates_to_five_elements",
    "five_elements_to_coordinates",
    "data_attachment",
    "point_correction",
    "perception_domain_fill",
    "map_preview",
    "map_preview_deckgl",
  ],
};

function orderGroupNodes(key: string, nodes: NodeTemplate[]): NodeTemplate[] {
  const arranged = paletteLayout.value.nodeOrder[key];
  const order = arranged?.length ? arranged : GROUP_NODE_ORDER[key];
  if (!order) return nodes;
  const rank = (node: NodeTemplate): number => {
    const index = order.indexOf(node.item);
    return index < 0 ? order.length : index;
  };
  return [...nodes].sort((a, b) => rank(a) - rank(b));
}

export interface PaletteGroup {
  key: string;
  label: string;
  // i18n key for the label when the group is built-in or synthetic; absent for
  // dynamic user categories, whose label comes from the node itself.
  labelKey?: string;
  nodes: NodeTemplate[];
  // Dynamic groups are user-defined custom categories (not one of the fixed built-ins).
  isDynamic: boolean;
}

function titleCaseSlug(slug: string): string {
  return slug
    .split(/[_-]+/)
    .filter(Boolean)
    .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
    .join(" ");
}

// Prefer the backend-supplied display label, else title-case the slug.
function labelFor(node: NodeTemplate | undefined, key: string): string {
  const label = node?.node_group_label;
  if (label && label.trim()) return label.trim();
  return titleCaseSlug(key);
}

export interface PaletteUserPrefs {
  favorites?: ReadonlySet<string>;
  hidden?: ReadonlySet<string>;
}

/**
 * Build the ordered palette groups from a flat node list.
 * Built-ins come first (fixed order, today's labels, only if non-empty), then
 * dynamic custom groups sorted alphabetically by display label.
 *
 * With user prefs, favorited nodes are additionally listed in a leading
 * "Favorites" group (they stay in their own group too) and hidden nodes are
 * pulled out of every regular group into a trailing "Hidden nodes" group.
 * Both synthetic groups only appear when non-empty; prefs are keyed by
 * `NodeTemplate.item`.
 */
export function buildPaletteGroups(
  nodes: NodeTemplate[],
  prefs: PaletteUserPrefs = {},
): PaletteGroup[] {
  const hiddenNodes = prefs.hidden?.size ? nodes.filter((n) => prefs.hidden!.has(n.item)) : [];
  const visible = hiddenNodes.length ? nodes.filter((n) => !prefs.hidden!.has(n.item)) : nodes;

  // The manager's arrangement: an operator may have been moved to another group.
  const moved = paletteLayout.value.nodeGroup;
  const byKey = new Map<string, NodeTemplate[]>();
  for (const node of visible) {
    const key = groupKeyOf(node.item, node.node_group);
    const bucket = byKey.get(key);
    if (bucket) bucket.push(node);
    else byKey.set(key, [node]);
  }

  const groups: PaletteGroup[] = [];

  const arranged = paletteLayout.value.groupOrder;
  const orderedBuiltins = [
    ...BUILTIN_GROUPS.filter((g) => arranged.includes(g.key)).sort(
      (a, b) => arranged.indexOf(a.key) - arranged.indexOf(b.key),
    ),
    ...BUILTIN_GROUPS.filter((g) => !arranged.includes(g.key)),
  ];

  for (const { key, label, labelKey } of orderedBuiltins) {
    const groupNodes = byKey.get(key);
    if (groupNodes && groupNodes.length) {
      groups.push({
        key,
        label,
        labelKey,
        nodes: orderGroupNodes(key, groupNodes),
        isDynamic: false,
      });
    }
  }

  const dynamicKeys = [...byKey.keys()]
    .filter((key) => !BUILTIN_KEYS.has(key))
    .sort((a, b) => {
      const ia = arranged.indexOf(a);
      const ib = arranged.indexOf(b);
      if (ia >= 0 && ib >= 0) return ia - ib;
      if (ia >= 0) return -1;
      if (ib >= 0) return 1;
      return 0;
    });
  const dynamic = dynamicKeys.map((key) => {
    const groupNodes = byKey.get(key)!;
    return {
      key,
      label: labelFor(groupNodes[0], key),
      nodes: orderGroupNodes(key, groupNodes),
      isDynamic: true,
    };
  });
  dynamic.sort((a, b) => a.label.localeCompare(b.label));

  const regular = [...groups, ...dynamic];
  const result: PaletteGroup[] = [];

  // Favorites keep palette order so the group reads the same as the list below it.
  const favorites = prefs.favorites?.size
    ? regular.flatMap((g) => g.nodes).filter((n) => prefs.favorites!.has(n.item))
    : [];
  if (favorites.length) {
    result.push({
      key: FAVORITES_GROUP_KEY,
      label: "Favorites",
      labelKey: "palette.favorites",
      nodes: favorites,
      isDynamic: false,
    });
  }
  result.push(...regular);
  if (hiddenNodes.length) {
    result.push({
      key: HIDDEN_GROUP_KEY,
      label: "Hidden nodes",
      labelKey: "palette.hiddenNodes",
      nodes: hiddenNodes,
      isDynamic: false,
    });
  }
  return result;
}

// The catalogue's localized display name for a node, or null when it has none.
// Read off the global instance (not `useI18n`) so this module stays usable from
// the pure grouping tests, which set up no component instance.
function localizedNodeName(node: NodeTemplate): string | null {
  const key = `nodeMeta.${node.item}.title`;
  try {
    return i18n.global.te(key) ? i18n.global.t(key) : null;
  } catch {
    return null;
  }
}

function filterNode(node: NodeTemplate, query: string): boolean {
  if (node.name.toLowerCase().includes(query)) return true;
  const localized = localizedNodeName(node);
  if (localized && localized.toLowerCase().includes(query)) return true;
  return (node.tags ?? []).some((tag) => tag.toLowerCase().includes(query));
}

// Filter a group's nodes; a group with no match drops out.
function filterGroup(group: PaletteGroup, query: string): PaletteGroup | null {
  const nodes = group.nodes.filter((node) => filterNode(node, query));
  return nodes.length ? { ...group, nodes } : null;
}

function loadOpenState(): Record<string, boolean> {
  try {
    const raw = localStorage.getItem(OPEN_STATE_STORAGE_KEY);
    if (!raw) return {};
    const parsed = JSON.parse(raw);
    return parsed && typeof parsed === "object" ? parsed : {};
  } catch {
    return {};
  }
}

function persistOpenState(state: Record<string, boolean>): void {
  try {
    localStorage.setItem(OPEN_STATE_STORAGE_KEY, JSON.stringify(state));
  } catch {
    // localStorage may be unavailable (private mode); open-state is best-effort.
  }
}

export function usePaletteGroups(nodes: Ref<NodeTemplate[]>) {
  const searchQuery = ref("");
  // Per-group open/closed, keyed by group key. New groups default open.
  const openState = ref<Record<string, boolean>>(loadOpenState());
  // Per-node favorite / hidden flags keyed by NodeTemplate.item, persisted locally.
  const favorites = paletteFavorites;
  const hidden = paletteHidden;

  const allGroups = computed(() =>
    buildPaletteGroups(nodes.value, { favorites: favorites.value, hidden: hidden.value }),
  );

  // Search filters nodes within each group (and sub-group); empty groups drop out.
  const filteredGroups: ComputedRef<PaletteGroup[]> = computed(() => {
    const query = searchQuery.value.trim().toLowerCase();
    if (!query) return allGroups.value;
    return allGroups.value
      .map((group) => filterGroup(group, query))
      .filter((group): group is PaletteGroup => group !== null);
  });

  // Every group defaults open except the hidden bucket, which stays out of the way.
  const defaultOpen = (key: string): boolean => key !== HIDDEN_GROUP_KEY;

  const isGroupOpen = (key: string): boolean => {
    // While searching, matching groups are force-expanded.
    if (searchQuery.value.trim()) return true;
    return openState.value[key] ?? defaultOpen(key);
  };

  const toggleGroup = (key: string): void => {
    if (searchQuery.value.trim()) return;
    const next = { ...openState.value, [key]: !(openState.value[key] ?? defaultOpen(key)) };
    openState.value = next;
    persistOpenState(next);
  };

  const isFavorite = (item: string): boolean => favorites.value.has(item);
  const isHidden = (item: string): boolean => hidden.value.has(item);

  const setFavorites = setPaletteFavorites;
  const setHidden = setPaletteHidden;
  const toggleFavorite = togglePaletteFavorite;
  const toggleHidden = togglePaletteHidden;

  return {
    searchQuery,
    filteredGroups,
    isGroupOpen,
    toggleGroup,
    isFavorite,
    isHidden,
    toggleFavorite,
    toggleHidden,
  };
}
