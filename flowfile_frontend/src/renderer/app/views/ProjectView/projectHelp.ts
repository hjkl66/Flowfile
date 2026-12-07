import type { PageHelpContent } from "../../components/common/PageHelpModal/types";

export const projectHelp: PageHelpContent = {
  title: "help.project.title",
  icon: "fa-solid fa-folder-tree",
  sections: [
    {
      title: "help.project.whatTitle",
      icon: "fa-solid fa-circle-info",
      description: "help.project.whatBody",
    },
    {
      title: "help.project.canDoTitle",
      icon: "fa-solid fa-list-check",
      features: [
        {
          icon: "fa-solid fa-camera",
          title: "help.project.saveTitle",
          description: "help.project.saveBody",
        },
        {
          icon: "fa-solid fa-clock-rotate-left",
          title: "help.project.historyTitle",
          description: "help.project.historyBody",
        },
        {
          icon: "fa-solid fa-rotate-left",
          title: "help.project.restoreTitle",
          description: "help.project.restoreBody",
        },
        {
          icon: "fa-solid fa-code-branch",
          title: "help.project.gitTitle",
          description: "help.project.gitBody",
        },
        {
          icon: "fa-solid fa-key",
          title: "help.project.secretsTitle",
          description: "help.project.secretsBody",
          link: { name: "connections", query: { tab: "secrets" } },
        },
        {
          icon: "fa-solid fa-cube",
          title: "help.project.artifactsTitle",
          description: "help.project.artifactsBody",
        },
        {
          icon: "fa-solid fa-link-slash",
          title: "help.project.stopTitle",
          description: "help.project.stopBody",
        },
      ],
    },
    {
      title: "help.project.quickTips",
      icon: "fa-solid fa-lightbulb",
      tips: [
        {
          type: "success",
          title: "help.project.restoreSafeTitle",
          description: "help.project.restoreSafeBody",
        },
        {
          type: "success",
          title: "help.project.secretsLocalTitle",
          description: "help.project.secretsLocalBody",
        },
        {
          type: "warning",
          title: "help.project.outsideTitle",
          description: "help.project.outsideBody",
        },
      ],
    },
  ],
};
