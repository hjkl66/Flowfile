import type { PageHelpContent } from "../../components/common/PageHelpModal/types";

export const catalogHelp: PageHelpContent = {
  title: "help.catalog.title",
  icon: "fa-solid fa-folder-tree",
  sections: [
    {
      title: "help.catalog.overview",
      icon: "fa-solid fa-info-circle",
      description:
        "The Data Catalog is your central hub for managing tables, flows, and schedules. Organize assets into namespaces and explore data with the built-in SQL editor.",
      features: [
        {
          icon: "fa-solid fa-table",
          title: "help.catalog.registerTables",
          description:
            "Register external data sources as catalog tables for easy discovery and reuse",
        },
        {
          icon: "fa-solid fa-diagram-project",
          title: "help.catalog.registerFlows",
          description: "help.catalog.registerFlowsBody",
        },
        {
          icon: "fa-solid fa-clock",
          title: "help.catalog.schedules",
          description: "help.catalog.schedulesBody",
        },
        {
          icon: "fa-solid fa-database",
          title: "help.catalog.sqlExplorer",
          description: "help.catalog.sqlExplorerBody",
        },
      ],
    },
    {
      title: "help.catalog.quickTips",
      icon: "fa-solid fa-lightbulb",
      tips: [
        {
          type: "success",
          title: "help.catalog.namespacesTitle",
          description:
            "Group related tables and flows into namespaces for a cleaner catalog structure.",
        },
        {
          type: "success",
          title: "help.catalog.runHistoryTitle",
          description:
            "The run history panel shows execution logs and errors for each registered flow.",
        },
        {
          type: "warning",
          title: "help.catalog.saveFirstTitle",
          description:
            "Save your flow in the Designer first, then register it here for scheduling.",
        },
      ],
    },
  ],
};
