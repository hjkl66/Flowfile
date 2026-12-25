import i18n from "../../i18n";
import type { PageHelpContent } from "../../components/common/PageHelpModal/types";

export const aiSettingsHelp: PageHelpContent = {
  title: i18n.global.t("help.aiSettings.aI"),
  icon: "fa-solid fa-wand-magic-sparkles",
  sections: [
    {
      title: i18n.global.t("help.aiSettings.twoTabs"),
      icon: "fa-solid fa-info-circle",
      description: i18n.global.t("help.aiSettings.everythingHere"),
      features: [
        {
          icon: "fa-solid fa-plug",
          title: i18n.global.t("aiSettings.providersLink"),
          description: i18n.global.t("help.aiSettings.providersBody"),
        },
        {
          icon: "fa-solid fa-wand-magic-sparkles",
          title: i18n.global.t("help.aiSettings.assistant"),
          description: i18n.global.t("help.aiSettings.assistantBody"),
        },
      ],
    },
    {
      title: i18n.global.t("help.aiSettings.pickerTitle"),
      icon: "fa-solid fa-comments",
      description: i18n.global.t("help.aiSettings.pickerBody"),
      features: [
        {
          icon: "fa-solid fa-layer-group",
          title: i18n.global.t("help.aiSettings.perTaskTitle"),
          description: i18n.global.t("help.aiSettings.perTaskBody"),
        },
        {
          icon: "fa-solid fa-diagram-project",
          title: i18n.global.t("help.aiSettings.buildModeTitle"),
          description: i18n.global.t("help.aiSettings.buildModeBody"),
        },
      ],
    },
    {
      title: i18n.global.t("help.templates.quickTips"),
      icon: "fa-solid fa-lightbulb",
      tips: [
        {
          type: "success",
          title: i18n.global.t("help.aiSettings.perDeviceTitle"),
          description: i18n.global.t("help.aiSettings.perDeviceBody"),
        },
        {
          type: "warning",
          title: i18n.global.t("help.aiSettings.onDeviceTitle"),
          description: i18n.global.t("help.aiSettings.onDeviceBody"),
        },
        {
          type: "success",
          title: i18n.global.t("help.aiSettings.envVarsTitle"),
          description: i18n.global.t("help.aiSettings.envVarsBody"),
        },
      ],
    },
  ],
};
