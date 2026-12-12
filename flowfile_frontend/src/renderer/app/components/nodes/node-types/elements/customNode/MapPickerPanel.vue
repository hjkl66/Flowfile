/** * The map entry point for a custom node whose artifact *is* its settings editor. * * Shown as
one button under the settings section that holds the range, next to a * short read-back of what is
currently selected. Clicking it opens the map in a * dialog; picking there posts the choice back and
fills the form field directly, * so there is no copy-and-paste step and no map competing with the
form for room. */
<template>
  <div class="map-entry">
    <div class="map-entry__lead">{{ t("mapPicker.lead") }}</div>
    <div class="map-entry__row">
      <button
        class="map-entry__btn"
        type="button"
        :disabled="!!disabledReason"
        :title="disabledReason || ''"
        @click="openDialog"
      >
        <span class="map-entry__icon">public</span>
        {{ buttonLabel }}
      </button>
      <button
        v-if="hasSelection"
        class="map-entry__clear"
        type="button"
        :title="t('mapPicker.clearHint')"
        @click="clearAll"
      >
        {{ t("mapPicker.clear") }}
      </button>
      <span v-if="disabledReason" class="map-entry__need">{{ disabledReason }}</span>
    </div>

    <!-- The selection is editable here, not just readable: a wrong pick is removed
         without reopening the map (the map is for choosing many at once). -->
    <div v-if="selectedKeys.length" class="map-entry__keys">
      <span v-for="key in selectedKeys" :key="key" class="map-entry__chip">
        {{ key }}
        <button
          class="map-entry__chip-x"
          type="button"
          :title="t('mapPicker.removeOne', { key })"
          @click="removeKey(key)"
        >
          ×
        </button>
      </span>
    </div>
    <p v-else-if="wktText" class="map-entry__summary">{{ summaryText }}</p>
    <p v-else-if="artifactName" class="map-entry__summary map-entry__summary--empty">
      {{ t("mapPicker.nothingPicked") }}
    </p>
  </div>

  <el-dialog
    v-model="dialogOpen"
    :title="t('mapPicker.title')"
    width="min(1100px, 92vw)"
    top="5vh"
    append-to-body
    destroy-on-close
  >
    <div class="map-dialog">
      <div class="map-dialog__bar">
        <span class="map-dialog__hint">{{ t("mapPicker.hint") }}</span>
        <div>
          <button class="map-picker__btn" :disabled="busy" @click="refresh">
            {{ busy ? t("mapPicker.loading") : t("mapPicker.reload") }}
          </button>
          <button class="map-picker__btn map-picker__btn--primary" @click="dialogOpen = false">
            {{ t("mapPicker.done") }}
          </button>
        </div>
      </div>
      <p v-if="message" class="map-picker__status">{{ message }}</p>
      <iframe
        v-if="document"
        ref="frameEl"
        class="map-dialog__frame"
        :srcdoc="document"
        sandbox="allow-scripts allow-downloads"
      ></iframe>
      <!-- No map yet is the normal first-open state, not an error: name the one
           missing action instead of leaving a one-line dead end. -->
      <div v-else class="map-dialog__empty">
        <p class="map-dialog__empty-title">{{ t("mapPicker.notRun") }}</p>
        <ol class="map-dialog__empty-steps">
          <li>{{ t("mapPicker.notRunStep1") }}</li>
          <li>{{ t("mapPicker.notRunStep2") }}</li>
          <li>{{ t("mapPicker.notRunStep3") }}</li>
        </ol>
      </div>
    </div>
  </el-dialog>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { useI18n } from "vue-i18n";
import { KernelApi } from "@/api/kernel.api";
import { getCustomNodeSettingsPreview } from "./interface";
import type { MapPickerBinding } from "./mapPicker";

interface Props {
  binding: MapPickerBinding;
  flowId: number;
  nodeId: number;
  kernelId: string | null;
  /** Live form data: {section: {component: value}}. */
  formData: Record<string, Record<string, unknown>> | null;
}

const props = defineProps<Props>();
const emit = defineEmits<{
  (e: "picked", payload: { selected: string; wkt: string }): void;
}>();

const { t } = useI18n();
const frameEl = ref<HTMLIFrameElement | null>(null);
const document = ref<string>("");
const busy = ref(false);
const message = ref("");
const dialogOpen = ref(false);

const artifactName = computed(() => {
  const raw = props.formData?.[props.binding.artifactSection]?.[props.binding.artifactComponent];
  return typeof raw === "string" ? raw.trim() : "";
});

const selectedText = computed(() => {
  const raw = props.formData?.[props.binding.selectedSection]?.[props.binding.selectedComponent];
  return typeof raw === "string" ? raw.trim() : "";
});

const wktText = computed(() => {
  const raw = props.formData?.[props.binding.wktSection]?.[props.binding.wktComponent];
  return typeof raw === "string" ? raw.trim() : "";
});

const pickedCount = computed(
  () =>
    selectedText.value
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean).length,
);

/** The chosen keys, one chip each, so a single wrong pick can be dropped in place. */
const selectedKeys = computed(() =>
  selectedText.value
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean),
);

const hasSelection = computed(() => selectedKeys.value.length > 0 || !!wktText.value);

/**
 * Why the map cannot open yet, as a sentence naming the one thing to fix. Empty
 * when everything is in place. A disabled button with no reason is the worst
 * state for this panel: it is exactly what "I cannot work out how to use it"
 * looks like.
 */
const disabledReason = computed(() => {
  // No kernel and no run are needed to draw the map: the node renders it from its
  // settings alone. Only a missing artifact name blocks, and only for the write-back.
  if (!artifactName.value) return t("mapPicker.needNameFirst");
  return "";
});

function writeSelection(keys: string[]) {
  emit("picked", { selected: keys.join(", "), wkt: "" });
}

function removeKey(key: string) {
  writeSelection(selectedKeys.value.filter((k) => k !== key));
}

function clearAll() {
  writeSelection([]);
}

const buttonLabel = computed(() =>
  pickedCount.value > 0
    ? t("mapPicker.openWithCount", { count: pickedCount.value })
    : t("mapPicker.open"),
);

/** What the form shows without opening the map: the chosen keys, or the drawn shape. */
const summaryText = computed(() => {
  if (selectedText.value) return t("mapPicker.summaryKeys", { keys: selectedText.value });
  if (wktText.value) {
    const head = wktText.value.length > 60 ? `${wktText.value.slice(0, 60)}…` : wktText.value;
    return t("mapPicker.summaryShape", { shape: head });
  }
  return "";
});

async function refresh() {
  busy.value = true;
  message.value = "";
  try {
    // The node draws this map from its settings alone, so ask it first: the map then
    // opens before anything has run, and it follows an edited boundary file. Only a
    // node that offers no preview (404) falls back to the published artifact.
    const preview = await getCustomNodeSettingsPreview(props.binding.nodeKey, props.formData);
    if (preview) {
      document.value = preview;
      return;
    }
    // An artifact-backed map only exists after a run, which needs the node's kernel.
    if (!artifactName.value || !props.kernelId) {
      document.value = "";
      message.value = !artifactName.value
        ? t("mapPicker.needNameFirst")
        : t("mapPicker.needKernel");
      return;
    }
    const payload = await KernelApi.getArtifactPreview(
      props.kernelId,
      props.flowId,
      artifactName.value,
    );
    document.value = payload?.mime_type === "text/html" ? payload.data : "";
  } catch {
    document.value = "";
  } finally {
    busy.value = false;
  }
}

function openDialog() {
  dialogOpen.value = true;
  // Always redraw: the preview is generated fresh from the current settings, so an
  // edited boundary file or basemap shows up on the next open.
  void refresh();
}

/**
 * The map page posts {source, selected, wkt}. Anything from another origin, from
 * another node's frame, or without the configured source tag is ignored.
 */
function onMessage(event: MessageEvent) {
  const data = event.data as {
    source?: string;
    selected?: string;
    wkt?: string;
    hello?: boolean;
  } | null;
  if (!data || data.source !== props.binding.messageSource) return;
  if (
    event.source &&
    frameEl.value?.contentWindow &&
    event.source !== frameEl.value.contentWindow
  ) {
    return;
  }
  // The map page is also what the Artifacts tab shows. Answering the hello tells it this frame is
  // the settings control, so it turns the map into a picker instead of a result view.
  if (data.hello) {
    if (event.source) {
      (event.source as Window).postMessage(
        { source: props.binding.messageSource, host: "form" },
        "*",
      );
    }
    return;
  }
  emit("picked", {
    selected: typeof data.selected === "string" ? data.selected : "",
    wkt: typeof data.wkt === "string" ? data.wkt : "",
  });
  const count = (data.selected ?? "").split(",").filter((s) => s.trim()).length;
  message.value = count ? t("mapPicker.picked", { count }) : t("mapPicker.pickedShape");
}

onMounted(() => window.addEventListener("message", onMessage));
onBeforeUnmount(() => window.removeEventListener("message", onMessage));

// The artifact is re-read when the map's name or its kernel changes, so an edited
// name shows the right map instead of the previous one.
watch([artifactName, () => props.kernelId], () => {
  document.value = "";
  message.value = "";
  if (dialogOpen.value && artifactName.value && props.kernelId) void refresh();
});
</script>

<style scoped>
.map-entry {
  margin: 0.35rem 0 0.75rem;
}

.map-entry {
  display: flex;
  flex-direction: column;
  gap: 0.45rem;
  margin: 0.55rem 0 0.15rem;
  padding: 0.6rem 0.7rem;
  border: 1px dashed var(--color-border-light, rgba(15, 23, 42, 0.22));
  border-radius: 8px;
  background: rgba(46, 143, 230, 0.04);
}

.map-entry__lead {
  font-size: 0.76rem;
  line-height: 1.45;
  color: var(--color-text-secondary, #64748b);
}

.map-entry__row {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  flex-wrap: wrap;
}

.map-entry__btn {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
  cursor: pointer;
  font-size: 0.82rem;
  font-weight: 600;
  padding: 8px 16px;
  border-radius: 6px;
  border: 1px solid var(--color-primary, #2e8fe6);
  background: var(--color-primary, #2e8fe6);
  color: #fff;
}

.map-entry__btn:hover:not(:disabled) {
  background: #2477c4;
  border-color: #2477c4;
}

.map-entry__btn:disabled {
  cursor: default;
  opacity: 0.45;
  border-color: var(--color-border-light, rgba(15, 23, 42, 0.2));
  color: var(--color-text-secondary, #64748b);
}

.map-entry__icon {
  font-family: "Material Icons";
  font-size: 0.95rem;
  line-height: 1;
}

.map-entry__need {
  font-size: 0.72rem;
  opacity: 0.7;
}

.map-entry__summary {
  margin: 0.35rem 0 0;
  font-size: 0.72rem;
  line-height: 1.5;
  opacity: 0.85;
  word-break: break-all;
}

.map-entry__clear {
  cursor: pointer;
  font-size: 0.72rem;
  padding: 4px 9px;
  border-radius: 6px;
  border: 1px solid var(--color-border-light, rgba(15, 23, 42, 0.2));
  background: transparent;
  color: var(--color-text-secondary, #64748b);
}

.map-entry__clear:hover {
  border-color: #e5484d;
  color: #e5484d;
}

.map-entry__keys {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  margin-top: 0.4rem;
}

.map-entry__chip {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  padding: 2px 4px 2px 8px;
  border-radius: 10px;
  font-size: 0.72rem;
  line-height: 1.5;
  background: rgba(127, 127, 127, 0.14);
  border: 1px solid var(--color-border-light, rgba(15, 23, 42, 0.12));
}

.map-entry__chip-x {
  cursor: pointer;
  border: none;
  background: transparent;
  color: inherit;
  font-size: 0.85rem;
  line-height: 1;
  padding: 0 2px;
  opacity: 0.6;
}

.map-entry__chip-x:hover {
  opacity: 1;
  color: #e5484d;
}

.map-entry__summary--empty {
  opacity: 0.55;
}

.map-dialog__bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem;
  margin-bottom: 0.5rem;
  flex-wrap: wrap;
}

.map-dialog__hint {
  font-size: 0.75rem;
  opacity: 0.75;
}

.map-dialog__frame {
  width: 100%;
  height: 68vh;
  border: none;
  border-radius: 6px;
  background: #fff;
}

.map-dialog__empty {
  padding: 2.2rem 1.6rem;
  border: 1px dashed var(--color-border-light, rgba(15, 23, 42, 0.22));
  border-radius: 6px;
  background: rgba(46, 143, 230, 0.03);
}

.map-dialog__empty-title {
  font-size: 0.9rem;
  font-weight: 600;
  margin: 0 0 0.7rem;
  color: var(--color-text-primary, #0f172a);
}

.map-dialog__empty-steps {
  margin: 0;
  padding-left: 1.3rem;
  font-size: 0.82rem;
  line-height: 1.9;
  color: var(--color-text-secondary, #64748b);
}

.map-picker__btn {
  cursor: pointer;
  font-size: 0.75rem;
  padding: 4px 10px;
  margin-left: 0.35rem;
  border-radius: 5px;
  border: 1px solid var(--color-border-light, rgba(15, 23, 42, 0.18));
  background: transparent;
  color: inherit;
}

.map-picker__btn--primary {
  border-color: var(--color-primary, #2e8fe6);
  color: var(--color-primary, #2e8fe6);
  font-weight: 600;
}

.map-picker__btn:disabled {
  opacity: 0.5;
  cursor: default;
}

.map-picker__hint,
.map-picker__status {
  font-size: 0.75rem;
  opacity: 0.75;
  margin: 0.2rem 0;
  line-height: 1.5;
}

.map-picker__status {
  opacity: 1;
  font-weight: 600;
  color: var(--color-primary, #2e8fe6);
}
</style>
