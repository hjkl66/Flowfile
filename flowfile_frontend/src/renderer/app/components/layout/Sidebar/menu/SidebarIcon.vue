<template>
  <svg
    v-if="strokePaths"
    class="sidebar-stroke-icon"
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    stroke-width="1.7"
    stroke-linecap="round"
    stroke-linejoin="round"
    aria-hidden="true"
  >
    <path v-for="(d, i) in strokePaths" :key="i" :d="d" />
  </svg>
  <el-icon v-else-if="resolved" class="sidebar-icon"><component :is="resolved" /></el-icon>
  <i v-else-if="icon" :class="icon"></i>
</template>

<script setup lang="ts">
import { computed } from "vue";
import { sidebarIcon } from "./sidebarIcons";
import { sidebarStrokeIcon } from "./sidebarStrokeIcons";

const props = defineProps<{ icon?: string }>();

// 优先级：手写描边 SVG（最精致）→ Element 图标 → 原 FontAwesome class。
const strokePaths = computed(() => sidebarStrokeIcon(props.icon));
const resolved = computed(() => sidebarIcon(props.icon));
</script>
