/**
 * A custom node that publishes an interactive map as its artifact gets an inline
 * "pick on the map" panel inside the settings drawer.
 *
 * The map artifact is the *editor* for the node's range settings, not a read-only
 * report: drawing or clicking on it updates `pick.selected` / `pick.wkt` straight
 * through the normal settings save, so there is no copy-and-paste step.
 *
 * Configured per node type in MAP_PICKER_NODES — everything else is untouched.
 */
import type { SettingsSchema } from "./interface";

export interface MapPickerBinding {
  /** Section the map entry point sits in (the one holding the boundary file). */
  dataSection: string;
  /** Section/component holding the map artifact's name. */
  artifactSection: string;
  artifactComponent: string;
  /** Where the picked result is written back. */
  selectedSection: string;
  selectedComponent: string;
  wktSection: string;
  wktComponent: string;
  /** Range-source selector and its section/component name, switched to match the pick. */
  modeSection: string;
  modeComponent: string;
  modeClickValue: string;
  /** Selected when the map posted a drawn shape (wkt) instead of clicked faces. */
  modeDrawValue: string;
  /** Keys the map artifact posts back (see map_area.py's iframe script). */
  messageSource: string;
  /** The node key, for asking the node to draw the map before it has run. */
  nodeKey: string;
}

/** Node type -> how its map editor writes back. */
export const MAP_PICKER_NODES: Record<string, MapPickerBinding> = {
  map_area: {
    dataSection: "data",
    artifactSection: "artifact",
    artifactComponent: "artifact_name",
    selectedSection: "pick",
    selectedComponent: "selected",
    wktSection: "pick",
    wktComponent: "wkt",
    modeSection: "pick",
    modeComponent: "mode",
    modeClickValue: "click",
    modeDrawValue: "draw",
    messageSource: "flowfile-map-area",
    nodeKey: "map_area",
  },
};

export function mapPickerBinding(nodeType: string | undefined): MapPickerBinding | null {
  if (!nodeType) return null;
  return MAP_PICKER_NODES[nodeType] ?? null;
}

/** The artifact name a node publishes, read from the live form data. */
export function artifactNameFrom(
  formData: Record<string, Record<string, unknown>> | null,
  binding: MapPickerBinding,
): string {
  const raw = formData?.[binding.artifactSection]?.[binding.artifactComponent];
  return typeof raw === "string" ? raw.trim() : "";
}

/** True when the node's range source is the "click faces on the map" mode. */
export function isClickMode(
  formData: Record<string, Record<string, unknown>> | null,
  binding: MapPickerBinding,
): boolean {
  const raw = formData?.[binding.modeSection]?.[binding.modeComponent];
  return typeof raw === "string" && raw === binding.modeClickValue;
}

export type { SettingsSchema };
