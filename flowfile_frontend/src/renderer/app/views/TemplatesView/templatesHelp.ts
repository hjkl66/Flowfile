import type { PageHelpContent } from "../../components/common/PageHelpModal/types";

export const templatesHelp: PageHelpContent = {
  title: "help.templates.title",
  icon: "fa-solid fa-layer-group",
  sections: [
    {
      title: "help.templates.overview",
      icon: "fa-solid fa-info-circle",
      description: "help.templates.overviewBody",
      features: [
        {
          icon: "fa-solid fa-graduation-cap",
          title: "help.templates.beginner",
          description: "help.templates.beginnerBody",
        },
        {
          icon: "fa-solid fa-chart-line",
          title: "help.templates.intermediate",
          description: "help.templates.intermediateBody",
        },
        {
          icon: "fa-solid fa-rocket",
          title: "help.templates.advanced",
          description: "help.templates.advancedBody",
        },
        {
          icon: "fa-solid fa-download",
          title: "help.templates.sampleData",
          description: "help.templates.sampleDataBody",
        },
      ],
    },
    {
      title: "help.templates.quickTips",
      icon: "fa-solid fa-lightbulb",
      tips: [
        {
          type: "success",
          title: "help.templates.loadTitle",
          description: "help.templates.loadBody",
        },
        {
          type: "success",
          title: "help.templates.modifyTitle",
          description: "help.templates.modifyBody",
        },
      ],
    },
  ],
};
