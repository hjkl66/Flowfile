import type { PageHelpContent } from "../../components/common/PageHelpModal/types";

export const dashboardHelp: PageHelpContent = {
  title: "help.dashboards.title",
  icon: "fa-solid fa-table-cells-large",
  sections: [
    {
      title: "help.dashboards.overview",
      icon: "fa-solid fa-info-circle",
      description: "help.dashboards.overviewBody",
      features: [
        {
          icon: "fa-solid fa-table-cells-large",
          title: "help.dashboards.library",
          description: "help.dashboards.libraryBody",
        },
        {
          icon: "fa-solid fa-border-all",
          title: "help.dashboards.canvas",
          description: "help.dashboards.canvasBody",
        },
        {
          icon: "fa-solid fa-shapes",
          title: "help.dashboards.tiles",
          description: "help.dashboards.tilesBody",
        },
        {
          icon: "fa-solid fa-filter",
          title: "help.dashboards.filters",
          description: "help.dashboards.filtersBody",
        },
      ],
    },
    {
      title: "help.dashboards.canvasGrid",
      icon: "fa-solid fa-border-all",
      description: "help.dashboards.canvasGridBody",
      features: [
        {
          icon: "fa-solid fa-up-down-left-right",
          title: "help.dashboards.dragMove",
          description: "help.dashboards.dragMoveBody",
        },
        {
          icon: "fa-solid fa-up-right-and-down-left-from-center",
          title: "help.dashboards.dragResize",
          description: "help.dashboards.dragResizeBody",
        },
        {
          icon: "fa-solid fa-arrows-up-to-line",
          title: "help.dashboards.autoStack",
          description: "help.dashboards.autoStackBody",
        },
        {
          icon: "fa-solid fa-ruler-combined",
          title: "help.dashboards.defaultSizes",
          description: "help.dashboards.defaultSizesBody",
        },
      ],
    },
    {
      title: "help.dashboards.tileTypes",
      icon: "fa-solid fa-shapes",
      description: "help.dashboards.tileTypesBody",
      features: [
        {
          icon: "fa-solid fa-chart-column",
          title: "help.dashboards.vizTile",
          description: "help.dashboards.vizTileBody",
        },
        {
          icon: "fa-solid fa-hashtag",
          title: "help.dashboards.kpiTile",
          description: "help.dashboards.kpiTileBody",
        },
        {
          icon: "fa-solid fa-pen-to-square",
          title: "help.dashboards.textTile",
          description: "help.dashboards.textTileBody",
        },
        {
          icon: "fa-solid fa-image",
          title: "Image tile",
          description:
            "A picture such as a logo, stored in the dashboard itself so it travels when the dashboard is shared or exported. Add one from the Insert list and choose a file, or drop a PNG, JPEG, WebP, GIF or SVG file onto the canvas. A large photo or screenshot is scaled down until it fits; an image may take 300 KB and a dashboard 2 MB of images, and a GIF or SVG is kept as it is. Its menu replaces the image, switches between fitting the whole image and filling the tile, and sets its alt text.",
        },
        {
          icon: "fa-solid fa-minus",
          title: "help.dashboards.separator",
          description: "help.dashboards.separatorBody",
        },
        {
          icon: "fa-solid fa-mouse-pointer",
          title: "help.dashboards.editText",
          description: "help.dashboards.editTextBody",
        },
        {
          icon: "fa-solid fa-circle-info",
          title: "Tile notes",
          description:
            "Add note… in a chart, KPI, table or filter tile's menu puts a Markdown note (a definition, a source or a caveat) behind an ⓘ beside its title. Readers hover the ⓘ to read it, or click or tap it to keep it open; Esc or a click elsewhere closes it. Links in a note or a text block open in your browser, never in place of the dashboard. Save an empty note to remove it.",
        },
        {
          icon: "fa-solid fa-eye",
          title: "help.dashboards.viewProse",
          description: "help.dashboards.viewProseBody",
        },
      ],
    },
    {
      title: "help.dashboards.datasources",
      icon: "fa-solid fa-filter",
      description: "help.dashboards.datasourcesBody",
      features: [
        {
          icon: "fa-solid fa-calendar-days",
          title: "help.dashboards.dateRange",
          description: "help.dashboards.dateRangeBody",
        },
        {
          icon: "fa-solid fa-arrows-left-right",
          title: "help.dashboards.numericRange",
          description: "help.dashboards.numericRangeBody",
        },
        {
          icon: "fa-solid fa-list-check",
          title: "help.dashboards.categorical",
          description: "help.dashboards.categoricalBody",
        },
        {
          icon: "fa-solid fa-layer-group",
          title: "help.dashboards.scope",
          description: "help.dashboards.scopeBody",
        },
        {
          icon: "fa-solid fa-bullseye",
          title: "help.dashboards.applyTo",
          description: "help.dashboards.applyToBody",
        },
      ],
      tips: [
        {
          type: "warning",
          title: "help.dashboards.noTableTitle",
          description: "help.dashboards.noTableBody",
        },
        {
          type: "warning",
          title: "help.dashboards.prevPeriodTitle",
          description: "help.dashboards.prevPeriodBody",
        },
        {
          type: "warning",
          title: "help.dashboards.untiedTitle",
          description: "help.dashboards.untiedBody",
        },
      ],
    },
    {
      title: "help.dashboards.editorWorkflow",
      icon: "fa-solid fa-pen-ruler",
      description: "help.dashboards.editorWorkflowBody",
      features: [
        {
          icon: "fa-solid fa-plus",
          title: "help.dashboards.insertSidebar",
          description: "help.dashboards.insertSidebarBody",
        },
        {
          icon: "fa-solid fa-sliders",
          title: "help.dashboards.filterBar",
          description: "help.dashboards.filterBarBody",
        },
        {
          icon: "fa-solid fa-pen-to-square",
          title: "help.dashboards.editChart",
          description: "help.dashboards.editChartBody",
        },
        {
          icon: "fa-solid fa-floppy-disk",
          title: "help.dashboards.autosave",
          description: "help.dashboards.autosaveBody",
        },
      ],
      tips: [
        {
          type: "warning",
          title: "help.dashboards.closePromptTitle",
          description: "help.dashboards.closePromptBody",
        },
        {
          type: "success",
          title: "help.dashboards.tileStateTitle",
          description: "help.dashboards.tileStateBody",
        },
      ],
    },
    {
      title: "help.dashboards.viewing",
      icon: "fa-solid fa-eye",
      description: "help.dashboards.viewingBody",
      tips: [
        {
          type: "success",
          title: "help.dashboards.clickEditTitle",
          description: "help.dashboards.clickEditBody",
        },
        {
          type: "warning",
          title: "help.dashboards.filterSessionTitle",
          description: "help.dashboards.filterSessionBody",
        },
      ],
    },
    {
      title: "help.dashboards.quickRef",
      icon: "fa-solid fa-keyboard",
      tips: [
        {
          type: "success",
          title: "help.dashboards.dragHintTitle",
          description: "help.dashboards.dragHintBody",
        },
        {
          type: "success",
          title: "help.dashboards.dblClickTitle",
          description: "help.dashboards.dblClickBody",
        },
        {
          type: "success",
          title: "help.dashboards.tileMenuTitle",
          description: "help.dashboards.tileMenuBody",
        },
      ],
    },
  ],
};
