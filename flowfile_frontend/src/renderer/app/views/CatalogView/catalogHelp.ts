import type { PageHelpContent } from "../../components/common/PageHelpModal/types";

export const catalogHelp: PageHelpContent = {
  title: "help.catalog.title",
  icon: "fa-solid fa-folder-tree",
  sections: [
    {
      title: "help.catalog.overview",
      icon: "fa-solid fa-info-circle",
      description: "help.catalog.overviewBody",
      features: [
        {
          icon: "fa-solid fa-folder-tree",
          title: "help.catalog.catalogsTitle",
          description: "help.catalog.catalogsBody",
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
          title: "help.catalog.sampleDataTitle",
          description: "help.catalog.sampleDataBody",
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
          description: "help.catalog.namespacesBody",
        },
        {
          type: "success",
          title: "help.catalog.runHistoryTitle",
          description: "help.catalog.runHistoryBody",
        },
        {
          type: "warning",
          title: "help.catalog.saveFirstTitle",
          description: "help.catalog.saveFirstBody",
        },
      ],
    },
  ],
};
