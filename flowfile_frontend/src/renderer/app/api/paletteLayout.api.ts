// Shared palette layout: one arrangement for everyone on this install (no
// trailing slashes — the router matches them byte-for-byte).
import axios from "../services/axios.config";
import type { PaletteLayout } from "../views/DesignerView/usePaletteLayout";

export interface SharedPaletteLayout {
  layout: PaletteLayout | null;
  updated_at: string | null;
  updated_by: string | null;
}

export const PaletteLayoutApi = {
  get: async (): Promise<SharedPaletteLayout> => {
    const { data } = await axios.get<SharedPaletteLayout>("/system/palette_layout");
    return data;
  },

  save: async (layout: PaletteLayout): Promise<SharedPaletteLayout> => {
    const { data } = await axios.put<SharedPaletteLayout>("/system/palette_layout", layout);
    return data;
  },

  clear: async (): Promise<void> => {
    await axios.delete("/system/palette_layout");
  },
};
