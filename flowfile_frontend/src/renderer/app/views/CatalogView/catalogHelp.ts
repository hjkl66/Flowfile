import type { PageHelpContent } from "../../components/common/PageHelpModal/types";

export const catalogHelp: PageHelpContent = {
  title: "help.catalog.title",
  icon: "fa-solid fa-folder-tree",
  sections: [
    {
      title: "help.catalog.overview",
      icon: "fa-solid fa-info-circle",
      description:
        "The Data Catalog is your central hub for tables, flows, runs and schedules. Organize assets into catalogs and schemas and explore data with the built-in SQL editor.",
      features: [
        {
          icon: "fa-solid fa-folder-tree",
          title: "Catalogs & Schemas",
          description:
            "Use catalogs for broad groupings (by team or domain) and schemas for finer separation within them",
        },
        {
          icon: "fa-solid fa-table",
          title: "help.catalog.registerTables",
          description: "help.catalog.registerTablesBody",
        },
        {
          icon: "fa-solid fa-bolt",
          title: "help.catalog.virtualTables",
          description: "help.catalog.virtualTablesBody",
        },
        {
          icon: "fa-solid fa-diagram-project",
          title: "help.catalog.registerFlows",
          description: "help.catalog.registerFlowsBody",
        },
        {
          icon: "fa-solid fa-clock-rotate-left",
          title: "help.catalog.runHistorySection",
          description: "help.catalog.runHistorySectionBody",
        },
        {
          icon: "fa-solid fa-calendar-days",
          title: "help.catalog.schedules",
          description: "help.catalog.schedulesBody",
        },
        {
          icon: "fa-solid fa-database",
          title: "help.catalog.sqlExplorer",
          description: "help.catalog.sqlExplorerBody",
        },
        {
          icon: "fa-solid fa-flask",
          title: "Sample Data",
          description:
            "Load a retail starter set with ready-made flows, or the TPC-H benchmark at the scale you need",
          link: { name: "catalog", query: { tab: "catalog", samples: "1" } },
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
