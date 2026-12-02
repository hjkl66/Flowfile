import type { PageHelpContent } from "../../components/common/PageHelpModal/types";

export const projectHelp: PageHelpContent = {
  title: "help.project.title",
  icon: "fa-solid fa-folder-tree",
  sections: [
    {
      title: "help.project.whatTitle",
      icon: "fa-solid fa-circle-info",
      description:
        "A project turns a folder on your computer into a safe, versioned copy of your work — backed by a standard Git repository. Your flows, connections and schedules are mirrored there automatically as you work. Because it's just Git, it's ideal for syncing to GitHub or any remote.",
    },
    {
      title: "help.project.canDoTitle",
      icon: "fa-solid fa-list-check",
      features: [
        {
          icon: "fa-solid fa-camera",
          title: "help.project.saveTitle",
          description:
            "Write a short message to snapshot everything as it is right now. Save as often as you like.",
        },
        {
          icon: "fa-solid fa-clock-rotate-left",
          title: "help.project.historyTitle",
          description: "help.project.historyBody",
        },
        {
          icon: "fa-solid fa-rotate-left",
          title: "help.project.restoreTitle",
          description:
            "Roll the whole project back to an earlier snapshot. An autosave is taken first, so it's reversible.",
        },
        {
          icon: "fa-solid fa-code-branch",
          title: "help.project.gitTitle",
          description:
            "Every version is a real Git commit, so you can push the folder to GitHub or any remote to back up, share, or collaborate.",
        },
        {
          icon: "fa-solid fa-key",
          title: "help.project.secretsTitle",
          description:
            "Opened on a new machine? Re-enter passwords and API keys so your flows can run.",
          link: { name: "connections", query: { tab: "secrets" } },
        },
        {
          icon: "fa-solid fa-cube",
          title: "help.project.artifactsTitle",
          description:
            "In Settings, choose whether catalog tables, dashboards and ML models are versioned too.",
        },
        {
          icon: "fa-solid fa-link-slash",
          title: "help.project.stopTitle",
          description:
            "Disconnect the folder anytime. Your files stay on disk — Flowfile just stops mirroring them.",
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
          description:
            "Flowfile saves an automatic snapshot before any restore, so you can always come back.",
        },
        {
          type: "success",
          title: "help.project.secretsLocalTitle",
          description:
            "Passwords and keys are kept out of the project folder. On a new computer you'll be asked to re-enter them.",
        },
        {
          type: "warning",
          title: "help.project.outsideTitle",
          description:
            "If the project files were edited by another tool, use Reload to bring those changes back in.",
        },
      ],
    },
  ],
};
