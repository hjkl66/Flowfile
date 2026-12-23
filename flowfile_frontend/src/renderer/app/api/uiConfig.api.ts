// The shell's runtime flags, read once from core at boot. Paths match the
// FastAPI decorators exactly (no trailing slash) to avoid the 307 redirect trap.

import axios from "../services/axios.config";

const UI_CONFIG_URL = "/system/ui_config";

export interface UiConfig {
  /** Whether the designer offers "share link" / "copy link". */
  share_links: boolean;
  /** Domain appended to a username when an account is created without an email. */
  default_email_domain: string;
}

export const getUiConfig = async (): Promise<UiConfig> => {
  const { data } = await axios.get<UiConfig>(UI_CONFIG_URL);
  return data;
};
