// Runtime flags the shell reads once at boot. Defaults are the upstream
// behaviour, so a failed read leaves the app fully usable rather than flag-less.

import { defineStore } from "pinia";

import { getUiConfig } from "../api/uiConfig.api";

interface UiConfigState {
  loaded: boolean;
  shareLinks: boolean;
  defaultEmailDomain: string;
}

export const useUiConfigStore = defineStore("uiConfig", {
  state: (): UiConfigState => ({
    loaded: false,
    shareLinks: true,
    defaultEmailDomain: "flowfile.app",
  }),

  actions: {
    /** Read the flags once; a later call is a no-op. */
    async load(): Promise<void> {
      if (this.loaded) return;
      try {
        const config = await getUiConfig();
        this.shareLinks = config.share_links;
        this.defaultEmailDomain = config.default_email_domain || "flowfile.app";
      } catch {
        // Keep the defaults — a shell that cannot read its flags still works.
      } finally {
        this.loaded = true;
      }
    },
  },
});
