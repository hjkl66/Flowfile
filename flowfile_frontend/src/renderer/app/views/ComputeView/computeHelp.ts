import type { PageHelpContent } from "../../components/common/PageHelpModal/types";

export const computeHelp: PageHelpContent = {
  title: "help.compute.title",
  icon: "fa-solid fa-server",
  sections: [
    {
      title: "help.compute.whereTitle",
      icon: "fa-solid fa-info-circle",
      description: "help.compute.whereBody",
      features: [
        {
          icon: "fa-brands fa-python",
          title: "help.compute.kernelsFeatureTitle",
          description: "help.compute.kernelsFeatureBody",
        },
        {
          icon: "fa-solid fa-house-laptop",
          title: "help.compute.defaultWorkerTitle",
          description: "help.compute.defaultWorkerBody",
        },
        {
          icon: "fa-solid fa-network-wired",
          title: "help.compute.otherWorkersTitle",
          description: "help.compute.otherWorkersBody",
        },
      ],
    },
    {
      title: "help.compute.kernelsFeatureTitle",
      icon: "fa-brands fa-python",
      description: "help.compute.kernelsSectionBody",
      features: [
        {
          icon: "fa-solid fa-box",
          title: "help.compute.isolatedTitle",
          description: "help.compute.isolatedBody",
        },
        {
          icon: "fa-solid fa-code",
          title: "help.compute.scriptsTitle",
          description: "help.compute.scriptsBody",
        },
        {
          icon: "fa-solid fa-layer-group",
          title: "help.compute.flavoursTitle",
          description: "help.compute.flavoursBody",
        },
        {
          icon: "fa-solid fa-cubes",
          title: "help.compute.extraPkgsTitle",
          description: "help.compute.extraPkgsBody",
        },
        {
          icon: "fa-solid fa-arrows-rotate",
          title: "help.compute.persistentTitle",
          description: "help.compute.persistentBody",
        },
      ],
    },
    {
      title: "help.compute.tipsTitle",
      icon: "fa-solid fa-lightbulb",
      tips: [
        {
          type: "success",
          title: "help.compute.t1Title",
          description: "help.compute.t1Body",
        },
        {
          type: "warning",
          title: "help.compute.t2Title",
          description: "help.compute.t2Body",
        },
        {
          type: "warning",
          title: "help.compute.t3Title",
          description: "help.compute.t3Body",
        },
        {
          type: "success",
          title: "help.compute.t4Title",
          description: "help.compute.t4Body",
        },
        {
          type: "success",
          title: "help.compute.t5Title",
          description: "help.compute.t5Body",
        },
      ],
    },
  ],
};
