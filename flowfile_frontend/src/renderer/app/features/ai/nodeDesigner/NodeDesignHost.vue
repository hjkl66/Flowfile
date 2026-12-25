<script setup lang="ts">
/**
 * A node-building reply in the chat trail: its card, held by the node store, and what its buttons do to
 * the Node Designer's draft through the assistant host, in whichever window the designer is. Undo sits
 * under the card applied last.
 */
import { useI18n } from "vue-i18n";
import { computed, ref } from "vue";
import { ElMessage, ElMessageBox } from "element-plus";
import type { NodeDesignMatch, NodeDesignQuestion } from "../../../api/ai.api";
import {
  useAiNodeDesignerStore,
  type AssistantEntry,
} from "../../../stores/ai-node-designer-store";
import { assistantHost } from "../../assistant/host";
import NodeDesignCard from "./NodeDesignCard.vue";
import type { QuestionPicks } from "./nodeDesign";

const props = defineProps<{ entry: AssistantEntry }>();
const { t } = useI18n();

const ai = useAiNodeDesignerStore();
const host = assistantHost();

const undoNote = ref<string | null>(null);
const pendingId = computed(() => ai.pending?.entryId ?? null);
const undoShown = computed(() => !props.entry.inert && ai.lastApplied?.entryId === props.entry.id);

const failure = (err: unknown): string =>
  (err as { message?: string }).message || t("nodeDesigner.aiWindowFailed");

async function apply() {
  try {
    if (!(await ai.apply(props.entry.id))) ElMessage.warning(t("nodeDesigner.aiStale"));
  } catch (err) {
    ElMessage.error(t("nodeDesigner.aiApplyFailed", { error: failure(err) }));
  }
}

async function undo() {
  try {
    undoNote.value = (await ai.undo()) ? null : t("nodeDesigner.aiUndoRefused");
  } catch (err) {
    undoNote.value = t("nodeDesigner.aiUndoFailed", { error: failure(err) });
  }
}

function answer(picks: QuestionPicks) {
  const questions = (props.entry.response?.questions ?? []) as NodeDesignQuestion[];
  void ai.answer(props.entry.id, questions, picks);
}

function showForm(target: { section: string; control: string | null }) {
  void host
    .run({ type: "showNodeControl", section: target.section, control: target.control })
    .catch(() => undefined);
}

function showCode() {
  void host.run({ type: "showNodeCode" }).catch(() => undefined);
}

async function confirmLeaveDraft(): Promise<boolean> {
  const draft = host.context.nodeDraft;
  if (!draft?.dirty) return true;
  const message = draft.sourceFile
    ? t("nodeDesigner.aiLeaveDraftExisting")
    : t("nodeDesigner.aiLeaveDraftNew");
  try {
    await ElMessageBox.confirm(message, t("nodeDesigner.unsavedTitle"), {
      confirmButtonText: t("nodeDesigner.aiContinue"),
      cancelButtonText: t("nodeDesigner.aiStay"),
      type: "warning",
    });
    return true;
  } catch {
    return false;
  }
}

async function openMatch(match: NodeDesignMatch) {
  if (!match.file_name) return;
  await host.run({ type: "openNodeFile", fileName: match.file_name }).catch(() => undefined);
}

async function copyMatch(match: NodeDesignMatch) {
  const request = ai.requestOf(props.entry.id);
  if (!match.file_name || !(await confirmLeaveDraft())) return;
  let name: string;
  try {
    const answer = await ElMessageBox.prompt(
      t("nodeDesigner.aiCopyPrompt"),
      t("nodeDesigner.aiCopyTitle"),
      {
        inputValue: `${match.name} copy`,
        confirmButtonText: t("nodeDesigner.aiMakeCopy"),
        inputValidator: (value: string) => {
          const trimmed = (value ?? "").trim();
          if (!trimmed) return t("nodeDesigner.aiCopyNameRequired");
          if (trimmed.toLowerCase() === match.name.trim().toLowerCase()) {
            return t("nodeDesigner.aiCopyNameDiffer");
          }
          return true;
        },
      },
    );
    name = String(answer.value).trim();
  } catch {
    return;
  }
  try {
    await host.nodeDraft.copy(match.file_name, name);
    ElMessage.info(t("nodeDesigner.aiMadeCopy", { name }));
    if (!request) return;
    // The copy is the node now, so nodes that exist are not offered again.
    ai.offerMatches = false;
    await ai.send(request, { shown: `Use a copy named “${name}”: ${request}` });
  } catch (err) {
    ElMessage.error(t("nodeDesigner.aiCopyFailed", { error: failure(err) }));
  }
}
</script>

<template>
  <div class="nd-host" data-testid="nd-host">
    <NodeDesignCard
      :entry="entry"
      :pending-id="pendingId"
      :busy="ai.busy"
      @apply="apply"
      @discard="ai.discard(entry.id)"
      @rework="ai.rework(entry.id)"
      @answer="answer"
      @start-new="ai.startNew(entry.id)"
      @start-another="ai.startAnother(entry.id)"
      @change-this="ai.changeThis(entry.id)"
      @open-match="openMatch"
      @copy-match="copyMatch"
      @show-form="showForm"
      @show-code="showCode"
    />
    <div v-if="undoShown" class="nd-host__undo">
      <button
        type="button"
        class="btn btn-secondary btn-xs"
        data-testid="nd-undo"
        :disabled="!ai.undoCurrent()"
        :title="
          ai.undoCurrent()
            ? t('nodeDesigner.aiUndoTitleAvailable')
            : t('nodeDesigner.aiUndoTitleUnavailable')
        "
        @click="undo"
      >
        {{ t("nodeDesigner.aiUndoButton") }}
      </button>
      <span v-if="undoNote" class="nd-host__undo-note" role="status">{{ undoNote }}</span>
    </div>
  </div>
</template>

<style scoped>
.nd-host {
  display: flex;
  flex-direction: column;
  gap: var(--spacing-1);
}
.nd-host__undo {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 2px;
}
.nd-host__undo-note {
  color: var(--color-text-secondary);
  font-size: var(--font-size-xs);
}
</style>
