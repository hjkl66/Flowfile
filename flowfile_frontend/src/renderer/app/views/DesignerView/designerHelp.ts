import type { PageHelpContent } from "../../components/common/PageHelpModal/types";

export const designerHelp: PageHelpContent = {
  title: "help.designer.title",
  icon: "fa-solid fa-diagram-project",
  sections: [
    {
      title: "help.designer.overviewTitle",
      icon: "fa-solid fa-info-circle",
      description: "help.designer.overviewBody",
      features: [
        {
          icon: "fa-solid fa-plus-circle",
          title: "help.designer.addNodesTitle",
          description: "help.designer.addNodesBody",
        },
        {
          icon: "fa-solid fa-link",
          title: "help.designer.connectNodesTitle",
          description: "help.designer.connectNodesBody",
        },
        {
          icon: "fa-solid fa-play",
          title: "help.designer.runFlowsTitle",
          description: "help.designer.runFlowsBody",
        },
        {
          icon: "fa-solid fa-floppy-disk",
          title: "help.designer.saveReuseTitle",
          description: "help.designer.saveReuseBody",
        },
      ],
    },
    {
      title: "help.designer.quickTipsTitle",
      icon: "fa-solid fa-lightbulb",
      tips: [
        {
          type: "success",
          title: "help.designer.tipConfigureTitle",
          description: "help.designer.tipConfigureBody",
        },
        {
          type: "success",
          title: "help.designer.tipMultiSelectTitle",
          description: "help.designer.tipMultiSelectBody",
        },
        {
          type: "success",
          title: "help.designer.tipShortcutsTitle",
          description: "help.designer.tipShortcutsBody",
        },
        {
          type: "warning",
          title: "help.designer.tipConnectTitle",
          description: "help.designer.tipConnectBody",
        },
      ],
    },
  ],
};
