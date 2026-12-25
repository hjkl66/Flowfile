<script setup lang="ts">
/**
 * One node-building reply in the chat, in the shared AI frame: a question card, nodes that exist
 * already, a checked proposal, words, a request for another node, or why nothing changed. An inert card
 * (another draft) has no actions.
 */
import { useI18n } from "vue-i18n";
import { computed } from "vue";
import type { NodeDesignMatch } from "../../../api/ai.api";
import type { AssistantEntry } from "../../../stores/ai-node-designer-store";
import AiResultFrame from "../frame/AiResultFrame.vue";
import DesignQuestions from "./DesignQuestions.vue";
import DesignReview from "./DesignReview.vue";
import type { QuestionPicks } from "./nodeDesign";

const props = defineProps<{ entry: AssistantEntry; pendingId: number | null; busy: boolean }>();
const { t } = useI18n();
const emit = defineEmits<{
  (e: "apply"): void;
  (e: "discard"): void;
  (e: "rework"): void;
  (e: "answer", picks: QuestionPicks): void;
  (e: "start-new"): void;
  (e: "start-another"): void;
  (e: "change-this"): void;
  (e: "open-match", match: NodeDesignMatch): void;
  (e: "copy-match", match: NodeDesignMatch): void;
  (e: "show-form", target: { section: string; control: string | null }): void;
  (e: "show-code"): void;
}>();

const response = computed(() => props.entry.response);
const state = computed(() => {
  if (props.entry.state === "waiting") return "waiting" as const;
  if (props.entry.state === "error" && !response.value) return "error" as const;
  return "done" as const;
});
const model = computed(() =>
  response.value ? { provider: response.value.provider, model: response.value.model } : null,
);
const kind = computed(() => response.value?.kind ?? null);
const error = computed(() => props.entry.error as object | string | null);
const live = computed(() => !props.entry.inert);
const fileActions = (match: NodeDesignMatch) =>
  match.kind === "custom" && !match.read_only && Boolean(match.file_name);
</script>

<template>
  <AiResultFrame
    :state="state"
    :error="error"
    :record-id="response?.record_id ?? null"
    :model="model"
    :sent="response?.sent ?? null"
    :waiting-text="t('nodeDesigner.aiWorking')"
    testid="nd"
    compact
  >
    <div class="nd-card" :data-kind="kind" data-testid="nd-card">
      <template v-if="kind === 'proposal' && response?.proposal">
        <p v-if="entry.stale" class="nd-card__stale" data-testid="nd-stale">
          {{ t("nodeDesigner.staleNotApplied") }}
          <button
            v-if="!entry.reworked && live"
            type="button"
            class="btn btn-ghost btn-xs"
            @click="emit('rework')"
          >
            {{ t("nodeDesigner.reworkLatest") }}
          </button>
        </p>
        <DesignReview
          :proposal="response.proposal"
          :waiting="pendingId === entry.id && !entry.stale && live"
          :applied="entry.applied"
          :discarded="entry.discarded"
          :superseded="entry.superseded"
          :undone="entry.undone"
          :inert="!live"
          @apply="emit('apply')"
          @discard="emit('discard')"
          @show-form="emit('show-form', $event)"
          @show-code="emit('show-code')"
        />
      </template>

      <template v-else-if="kind === 'question'">
        <p v-if="response?.message" class="nd-card__text">{{ response.message }}</p>
        <DesignQuestions
          v-if="!entry.answered && live"
          :questions="response!.questions"
          :disabled="busy"
          @continue="emit('answer', $event)"
        />
        <p v-else-if="entry.answered" class="nd-card__muted">
          {{ t("nodeDesigner.answered") }}
        </p>
      </template>

      <template v-else-if="kind === 'match'">
        <p class="nd-card__text">
          {{ response?.message || t("nodeDesigner.matchDefaultLead") }}
        </p>
        <ul class="nd-card__matches" data-testid="nd-matches">
          <li v-for="match in response!.matches" :key="match.id" class="nd-card__match">
            <div class="nd-card__match-name">
              <strong>{{ match.name }}</strong>
              <span class="nd-card__muted">
                {{
                  match.kind === "builtin"
                    ? t("nodeDesigner.matchKindBuiltin")
                    : match.community
                      ? t("nodeDesigner.matchKindCommunity")
                      : t("nodeDesigner.matchKindCustom")
                }}
                · {{ t("nodeDesigner.matchInOut", { inputs: match.inputs, outputs: match.outputs }) }}
              </span>
            </div>
            <p v-if="match.reason" class="nd-card__reason">{{ match.reason }}</p>
            <div v-if="!entry.answered && live" class="nd-card__match-actions">
              <template v-if="fileActions(match)">
                <button
                  type="button"
                  class="btn btn-secondary btn-xs"
                  data-testid="nd-open-existing"
                  @click="emit('open-match', match)"
                >
                  {{ t("nodeDesigner.openExisting") }}
                </button>
                <button
                  type="button"
                  class="btn btn-secondary btn-xs"
                  data-testid="nd-use-copy"
                  @click="emit('copy-match', match)"
                >
                  {{ t("nodeDesigner.useCopy") }}
                </button>
              </template>
              <span v-else-if="match.kind === 'builtin'" class="nd-card__muted">
                {{
                  match.place
                    ? t("nodeDesigner.inPaletteUnder", { place: match.place })
                    : t("nodeDesigner.inPalette")
                }}
              </span>
              <span v-else class="nd-card__muted">
                {{ t("nodeDesigner.inPaletteMounted") }}
              </span>
            </div>
          </li>
        </ul>
        <button
          v-if="!entry.answered && live"
          type="button"
          class="btn btn-primary btn-sm"
          :disabled="busy"
          data-testid="nd-start-new"
          @click="emit('start-new')"
        >
          {{ t("nodeDesigner.startNew") }}
        </button>
      </template>

      <template v-else-if="kind === 'new_node'">
        <p class="nd-card__text">
          {{ response?.message?.trim() || t("nodeDesigner.newDifferentNode") }}
        </p>
        <p class="nd-card__muted">{{ t("nodeDesigner.openNodeStays") }}</p>
        <div v-if="!entry.choice && live" class="nd-card__match-actions">
          <button
            type="button"
            class="btn btn-primary btn-sm"
            :disabled="busy"
            data-testid="nd-start-another"
            @click="emit('start-another')"
          >
            {{ t("nodeDesigner.startNewNode") }}
          </button>
          <button
            type="button"
            class="btn btn-secondary btn-sm"
            :disabled="busy"
            data-testid="nd-change-this"
            @click="emit('change-this')"
          >
            {{ t("nodeDesigner.changeThisNode") }}
          </button>
        </div>
        <p v-else-if="entry.choice === 'another'" class="nd-card__muted">
          {{ t("nodeDesigner.startedNewNode") }}
        </p>
        <p v-else-if="entry.choice === 'this'" class="nd-card__muted">
          {{ t("nodeDesigner.changingThisNode") }}
        </p>
      </template>

      <template v-else-if="kind === 'stale'">
        <p class="nd-card__stale" data-testid="nd-stale">
          {{ response?.message }}
          <button
            v-if="!entry.reworked && live"
            type="button"
            class="btn btn-ghost btn-xs"
            @click="emit('rework')"
          >
            {{ t("nodeDesigner.reworkLatest") }}
          </button>
        </p>
      </template>

      <template v-else-if="kind === 'error'">
        <p class="nd-card__error" data-testid="nd-error">{{ response?.message }}</p>
        <p class="nd-card__muted">{{ t("nodeDesigner.draftAsWas") }}</p>
      </template>

      <p v-else-if="response?.message" class="nd-card__text">{{ response.message }}</p>
    </div>
  </AiResultFrame>
</template>

<style scoped>
.nd-card {
  display: flex;
  flex-direction: column;
  gap: var(--spacing-2);
  font-size: var(--font-size-sm);
}
.nd-card__text {
  margin: 0;
  white-space: pre-wrap;
}
.nd-card__muted {
  margin: 0;
  color: var(--color-text-secondary);
  font-size: var(--font-size-xs);
}
.nd-card__error {
  margin: 0;
  color: var(--color-danger);
}
.nd-card__stale {
  margin: 0;
  padding: var(--spacing-1) var(--spacing-2);
  border-radius: var(--border-radius-md);
  background: var(--color-warning-light);
  color: var(--color-warning-darker);
  font-size: var(--font-size-xs);
}
.nd-card__matches {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: var(--spacing-2);
}
.nd-card__match {
  border: 1px solid var(--color-border-light);
  border-radius: var(--border-radius-md);
  padding: var(--spacing-2);
}
.nd-card__match-name {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: var(--spacing-2);
}
.nd-card__reason {
  margin: 2px 0 var(--spacing-1);
  color: var(--color-text-secondary);
}
.nd-card__match-actions {
  display: flex;
  flex-wrap: wrap;
  gap: var(--spacing-1);
}
</style>
