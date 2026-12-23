import i18n from "../../i18n";
import type { PageHelpContent } from "../../components/common/PageHelpModal/types";

export const aiSettingsHelp: PageHelpContent = {
  title: i18n.global.t("help.aiSettings.aI"),
  icon: "fa-solid fa-wand-magic-sparkles",
  sections: [
    {
      title: i18n.global.t("help.aiSettings.twoTabs"),
      icon: "fa-solid fa-info-circle",
      description: "Settings for every AI feature in Flowfile.",
      features: [
        {
          icon: "fa-solid fa-plug",
          title: i18n.global.t("aiSettings.providersLink"),
          description:
            "API keys for Anthropic, OpenAI, Google, Groq, OpenRouter or Ollama, or On-device AI: a small model on this computer, no key needed.",
        },
        {
          icon: "fa-solid fa-wand-magic-sparkles",
          title: i18n.global.t("help.aiSettings.assistant"),
          description: "The main model, a model per task, and how the agent works.",
        },
      ],
    },
    {
      title: i18n.global.t("help.aiSettings.pickerTitle"),
      icon: "fa-solid fa-comments",
      description: "The chat's model switcher changes the main model on the Assistant tab.",
      features: [
        {
          icon: "fa-solid fa-layer-group",
          title: "A model per task",
          description: "Any task can have its own model; without one it uses the main model.",
        },
        {
          icon: "fa-solid fa-diagram-project",
          title: "Build mode",
          description:
            "Staged and Single-shot propose edits for review. Live applies changes immediately. Simple build generates a whole flow. Auto always uses review.",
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
          description:
            "Model and agent choices stay in this browser or app. API keys are kept on the server, per account.",
        },
        {
          type: "warning",
          title: i18n.global.t("help.aiSettings.onDeviceTitle"),
          description:
            "Use Ask for questions and explanations. Build generates a whole flow on this device.",
        },
        {
          type: "success",
          title: i18n.global.t("help.aiSettings.envVarsTitle"),
          description: 'A provider marked "key from the environment" needs no key saved here.',
        },
      ],
    },
  ],
};
