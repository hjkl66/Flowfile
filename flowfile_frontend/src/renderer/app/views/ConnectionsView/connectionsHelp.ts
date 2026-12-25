import type { PageHelpContent } from "../../components/common/PageHelpModal/types";
import { connectionTypes } from "./connectionTypes";

export const connectionsHelp: PageHelpContent = {
  title: "help.connections.title",
  icon: "fa-solid fa-link",
  sections: [
    {
      title: "help.connections.overview",
      icon: "fa-solid fa-info-circle",
      description: "help.connections.overviewBody",
      // Derived from the shared connection-types config so icons/labels stay in
      // sync with the tab bar, overview cards, and sidebar sub-menu.
      features: connectionTypes.map((type) => ({
        icon: type.icon,
        title: type.sidebarKey ?? type.label,
        description: `connectionTypes.${type.key}.description`,
        link: { name: "connections", query: { tab: type.key } },
      })),
    },
    {
      title: "help.connections.quickTips",
      icon: "fa-solid fa-lightbulb",
      tips: [
        {
          type: "success",
          title: "help.connections.testFirstTitle",
          description: "help.connections.testFirstBody",
        },
        {
          type: "success",
          title: "help.connections.sharedTitle",
          description: "help.connections.sharedBody",
        },
        {
          type: "warning",
          title: "help.connections.encryptedTitle",
          description: "help.connections.encryptedBody",
        },
      ],
    },
  ],
};
