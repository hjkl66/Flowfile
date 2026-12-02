import type { PageHelpContent } from "../../components/common/PageHelpModal/types";

export const templatesHelp: PageHelpContent = {
  title: "help.templates.title",
  icon: "fa-solid fa-layer-group",
  sections: [
    {
      title: "help.templates.overview",
      icon: "fa-solid fa-info-circle",
      description:
        "Browse pre-built flow templates to get started quickly. Templates include sample data and are organized by difficulty level.",
      features: [
        {
          icon: "fa-solid fa-graduation-cap",
          title: "help.templates.beginner",
          description:
            "Simple flows to learn the basics — reading files, filtering, and writing output",
        },
        {
          icon: "fa-solid fa-chart-line",
          title: "help.templates.intermediate",
          description: "help.templates.intermediateBody",
        },
        {
          icon: "fa-solid fa-rocket",
          title: "help.templates.advanced",
          description:
            "Complex pipelines with Python scripts, custom nodes, and external connections",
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
          description:
            "Templates are starting points — customize them to fit your own data and needs.",
        },
      ],
    },
  ],
};
