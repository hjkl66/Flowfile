// Favorites and hidden operators: one set each, shared by the palette and the
// palette manager (which are separate components), persisted in this browser.
import { ref } from "vue";

export const FAVORITES_STORAGE_KEY = "nodeList.favorites";
export const HIDDEN_STORAGE_KEY = "nodeList.hiddenNodes";
const HIDDEN_SEED_KEY = "nodeList.hiddenSeed.v1";

// Nodes the palette starts with hidden. Seeded into the stored set once, so a
// user who unhides one keeps it visible instead of seeing it come back.
export const DEFAULT_HIDDEN_ITEMS = ["google_analytics_reader"];

function loadSet(key: string): Set<string> {
  try {
    const raw = localStorage.getItem(key);
    const parsed = raw ? JSON.parse(raw) : [];
    return new Set(Array.isArray(parsed) ? parsed.filter((v) => typeof v === "string") : []);
  } catch {
    return new Set();
  }
}

function persistSet(key: string, items: ReadonlySet<string>): void {
  try {
    localStorage.setItem(key, JSON.stringify([...items]));
  } catch {
    // Best-effort, like the palette's other preferences.
  }
}

function loadHidden(): Set<string> {
  const stored = loadSet(HIDDEN_STORAGE_KEY);
  try {
    if (!localStorage.getItem(HIDDEN_SEED_KEY)) {
      for (const item of DEFAULT_HIDDEN_ITEMS) stored.add(item);
      persistSet(HIDDEN_STORAGE_KEY, stored);
      localStorage.setItem(HIDDEN_SEED_KEY, "1");
    }
  } catch {
    // No storage: the defaults simply do not apply this session.
  }
  return stored;
}

export const paletteFavorites = ref<Set<string>>(loadSet(FAVORITES_STORAGE_KEY));
export const paletteHidden = ref<Set<string>>(loadHidden());

export function setPaletteFavorites(next: Set<string>): void {
  paletteFavorites.value = next;
  persistSet(FAVORITES_STORAGE_KEY, next);
}

export function setPaletteHidden(next: Set<string>): void {
  paletteHidden.value = next;
  persistSet(HIDDEN_STORAGE_KEY, next);
}

/** Favoriting a hidden operator unhides it. */
export function togglePaletteFavorite(item: string): void {
  const favorites = new Set(paletteFavorites.value);
  if (favorites.has(item)) favorites.delete(item);
  else {
    favorites.add(item);
    if (paletteHidden.value.has(item)) {
      const hidden = new Set(paletteHidden.value);
      hidden.delete(item);
      setPaletteHidden(hidden);
    }
  }
  setPaletteFavorites(favorites);
}

/** Hiding a favorite drops the favorite. */
export function togglePaletteHidden(item: string): void {
  const hidden = new Set(paletteHidden.value);
  if (hidden.has(item)) hidden.delete(item);
  else {
    hidden.add(item);
    if (paletteFavorites.value.has(item)) {
      const favorites = new Set(paletteFavorites.value);
      favorites.delete(item);
      setPaletteFavorites(favorites);
    }
  }
  setPaletteHidden(hidden);
}

/** Test hook: forget everything held in memory. */
export function resetPalettePreferences(): void {
  paletteFavorites.value = new Set();
  paletteHidden.value = new Set();
}
