<template>
  <Teleport to="body">
    <div class="modal-overlay" @click="$emit('close')">
      <div class="modal-container" @click.stop>
        <div class="modal-header">
          <h3 class="modal-title">{{ t("notebookHelp.title") }}</h3>
          <button class="modal-close" :aria-label="t('common.close')" @click="$emit('close')">
            <i class="fa-solid fa-times"></i>
          </button>
        </div>
        <div class="modal-content">
          <section class="api-section">
            <h4 v-html="t('notebookHelp.gettingStarted')"></h4>
            <p
              v-if="kernelMode"
              class="section-description"
              v-html="t('notebookHelp.kernelIntro')"
            ></p>
            <p
              v-else-if="flowMode"
              class="section-description"
              v-html="t('notebookHelp.flowIntro')"
            ></p>
            <p v-else class="section-description" v-html="t('notebookHelp.plainIntro')"></p>
            <template v-if="kernelMode">
              <div class="api-item">
                <code>Run</code>
                <p v-html="t('notebookHelp.run')"></p>
              </div>
              <div class="api-item">
                <code>Run all</code>
                <p v-html="t('notebookHelp.runAll')"></p>
              </div>
              <div class="api-item">
                <code>Push</code>
                <p v-html="t('notebookHelp.push')"></p>
              </div>
              <div class="api-item">
                <code>Run and preview on canvas</code>
                <p v-html="t('notebookHelp.runPreview')"></p>
              </div>
              <div class="api-item">
                <code>Reset session</code>
                <p v-html="t('notebookHelp.resetSession')"></p>
              </div>
            </template>
            <template v-else-if="flowMode">
              <div class="api-item">
                <code>Run</code>
                <p v-html="t('notebookHelp.runFlowMode')"></p>
              </div>
              <div class="api-item">
                <code>Run all</code>
                <p v-html="t('notebookHelp.runAllFlowMode')"></p>
              </div>
              <div class="api-item">
                <code>Push</code>
                <p v-html="t('notebookHelp.pushFlowMode')"></p>
              </div>
              <div class="api-item">
                <code>Edited · Synced · Sync failed</code>
                <p v-html="t('notebookHelp.syncState')"></p>
              </div>
            </template>
            <div class="api-item">
              <code>Shift + Enter</code>
              <p v-html="t('notebookHelp.shiftEnter')"></p>
            </div>
            <div class="api-item">
              <code>Cmd / Ctrl + Enter</code>
              <p v-html="t('notebookHelp.ctrlEnter')"></p>
            </div>
            <div class="api-item">
              <code>Enter on a rendered Markdown cell</code>
              <p v-html="t('notebookHelp.openMarkdown')"></p>
            </div>
            <div class="api-item">
              <code>Alt + ↑ / ↓</code>
              <p v-html="t('notebookHelp.moveCell')"></p>
            </div>
            <div class="api-item">
              <code>⋯ Cell menu</code>
              <p v-if="flowMode" v-html="t('notebookHelp.cellMenuFlow')"></p>
              <p v-else v-html="t('notebookHelp.cellMenu')"></p>
            </div>
            <div class="api-item">
              <code>Undo / Redo</code>
              <p v-html="t('notebookHelp.undoRedo')"></p>
            </div>
            <div v-if="!flowMode" class="api-item">
              <code>Reset session</code>
              <p v-html="t('notebookHelp.resetSessionBody')"></p>
            </div>
            <div v-if="!flowMode" class="api-item">
              <code>Outdated results</code>
              <p v-html="t('notebookHelp.outdated')"></p>
            </div>
            <div v-if="!flowMode" class="api-item">
              <code>Column names</code>
              <p v-html="t('notebookHelp.columnNames')"></p>
            </div>
            <div v-if="!flowMode" class="api-item">
              <code>df</code>
              <p v-html="t('notebookHelp.bareValue')"></p>
            </div>
            <div v-if="!flowMode" class="api-item">
              <code>display(df)</code>
              <p v-html="t('notebookHelp.displayDf')"></p>
            </div>
            <div v-if="!flowMode" class="api-item">
              <code>explore(df)</code>
              <p v-html="t('notebookHelp.exploreDf')"></p>
            </div>
          </section>

          <section v-if="!flowMode" class="api-section">
            <h4 v-html="t('notebookHelp.readCatalog')"></h4>
            <p class="section-description" v-html="t('notebookHelp.readCatalogBody')"></p>
            <div class="api-item">
              <code>flowfile_ctx.list_catalogs()</code>
              <p v-html="t('notebookHelp.listCatalogs')"></p>
            </div>
            <div class="api-item">
              <code
                >flowfile_ctx.get_catalog("Demo").get_schema("market").read_table("fx_rates")</code
              >
              <p v-html="t('notebookHelp.readByPath')"></p>
            </div>
            <div class="api-item">
              <code>flowfile_ctx.read_catalog_table("fx_rates", schema="market")</code>
              <p v-html="t('notebookHelp.readShortcut')"></p>
            </div>
            <div class="api-item">
              <code>flowfile_ctx.list_catalog_tables(schema="market")</code>
              <p v-html="t('notebookHelp.listTables')"></p>
            </div>
          </section>

          <section v-if="!flowMode" class="api-section">
            <h4 v-html="t('notebookHelp.displayExplore')"></h4>
            <p class="section-description" v-html="t('notebookHelp.displayExploreBody')"></p>
            <div class="api-item">
              <code>display(obj, title?)</code>
              <p v-html="t('notebookHelp.displayObj')"></p>
            </div>
            <div class="api-item">
              <code>explore(df)</code>
              <p v-html="t('notebookHelp.exploreFull')"></p>
            </div>
          </section>

          <section v-if="!flowMode" class="api-section">
            <h4 v-html="t('notebookHelp.writeCatalog')"></h4>
            <div class="api-item">
              <code>flowfile_ctx.write_catalog_table(df, "result")</code>
              <p v-html="t('notebookHelp.writeTable')"></p>
            </div>
            <div class="api-item">
              <code
                >flowfile_ctx.get_catalog("Demo").get_schema("market").write_table(df, "result",
                write_mode="overwrite")</code
              >
              <p v-html="t('notebookHelp.writeViaSchema')"></p>
            </div>
          </section>

          <section v-if="!flowMode" class="api-section">
            <h4 v-html="t('notebookHelp.artifactsLogging')"></h4>
            <div class="api-item">
              <code>flowfile_ctx.publish_global("model", obj)</code>
              <p v-html="t('notebookHelp.publishGlobal')"></p>
            </div>
            <div class="api-item">
              <code>flowfile_ctx.get_global("model")</code>
              <p v-html="t('notebookHelp.getGlobal')"></p>
            </div>
            <div class="api-item">
              <code>flowfile_ctx.log_info("message")</code>
              <p v-html="t('notebookHelp.logInfo')"></p>
            </div>
          </section>

          <section v-if="!flowMode" class="api-section">
            <h4 v-html="t('notebookHelp.commonPatterns')"></h4>

            <div class="pattern">
              <h5 v-html="t('notebookHelp.patternRead')"></h5>
              <pre><code>import polars as pl

df = flowfile_ctx.get_catalog("Demo").get_schema("market").read_table("fx_rates")
strong = df.filter(pl.col("rate") > 1).collect()
display(strong)</code></pre>
            </div>

            <div class="pattern">
              <h5 v-html="t('notebookHelp.patternExplore')"></h5>
              <pre><code>df = flowfile_ctx.read_catalog_table("fx_rates", schema="market")
explore(df)</code></pre>
            </div>

            <div class="pattern">
              <h5 v-html="t('notebookHelp.patternWrite')"></h5>
              <pre><code>import polars as pl

df = flowfile_ctx.read_catalog_table("fx_rates", schema="market").collect()
summary = df.group_by("currency").agg(pl.col("rate").mean())
flowfile_ctx.write_catalog_table(summary, "fx_rate_avg")</code></pre>
            </div>
          </section>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup lang="ts">
import { useI18n } from "vue-i18n";

/** `flowMode`: the canvas notebook; `kernelMode`: it runs in a session on a picked kernel. */
const { t } = useI18n();
defineProps<{ flowMode?: boolean; kernelMode?: boolean }>();

defineEmits<{
  (e: "close"): void;
}>();
</script>

<style scoped>
.modal-overlay {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background-color: rgba(0, 0, 0, 0.5);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 200002;
}

.modal-container {
  background-color: var(--el-bg-color);
  border-radius: var(--el-border-radius-base);
  box-shadow: var(--el-box-shadow);
  max-width: 700px;
  width: 90%;
  max-height: 85vh;
  display: flex;
  flex-direction: column;
}

.modal-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 1rem 1.5rem;
  border-bottom: 1px solid var(--el-border-color-lighter);
  flex-shrink: 0;
}

.modal-title {
  margin: 0;
  font-size: 1.1rem;
  font-weight: 600;
}

.modal-close {
  background: none;
  border: none;
  cursor: pointer;
  font-size: 1.1rem;
  color: var(--el-text-color-secondary);
  padding: 0.25rem;
}

.modal-close:hover {
  color: var(--el-text-color-primary);
}

.modal-content {
  padding: 1.5rem;
  overflow-y: auto;
  flex: 1;
}

.api-section {
  margin-bottom: 1.5rem;
}

.api-section:last-child {
  margin-bottom: 0;
}

.api-section h4 {
  font-size: 1rem;
  font-weight: 600;
  margin: 0 0 0.75rem 0;
  color: var(--el-text-color-primary);
}

.section-description {
  font-size: 0.85rem;
  color: var(--el-text-color-secondary);
  margin: 0 0 0.75rem 0;
  line-height: 1.5;
}

.api-item {
  margin-bottom: 0.5rem;
  padding: 0.5rem 0.75rem;
  background-color: var(--el-fill-color-lighter);
  border-radius: 4px;
}

.api-item code {
  font-family: var(--el-font-family, monospace);
  font-size: 0.85rem;
  color: var(--el-color-primary);
  font-weight: 500;
}

.api-item p {
  margin: 0.25rem 0 0 0;
  font-size: 0.8rem;
  color: var(--el-text-color-secondary);
}

.api-item p code {
  font-size: 0.78rem;
}

.pattern {
  margin-bottom: 1rem;
}

.pattern h5 {
  font-size: 0.85rem;
  font-weight: 600;
  margin: 0 0 0.5rem 0;
  color: var(--el-text-color-regular);
}

.pattern pre {
  background-color: #282c34;
  border-radius: 4px;
  padding: 0.75rem 1rem;
  overflow-x: auto;
  margin: 0;
}

.pattern pre code {
  font-family: var(--el-font-family, monospace);
  font-size: 0.8rem;
  color: #abb2bf;
  white-space: pre;
}
</style>
