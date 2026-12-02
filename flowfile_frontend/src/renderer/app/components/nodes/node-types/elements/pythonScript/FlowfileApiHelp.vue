<template>
  <!-- Teleport to body: rendered in place, the fixed overlay sits inside the panel's
       overflow:auto chain, which WKWebView (Tauri) clips it to. -->
  <Teleport to="body">
    <div class="modal-overlay" @click="$emit('close')">
      <div class="modal-container" @click.stop>
        <div class="modal-header">
          <h3 class="modal-title">{{ t("pyApi.title") }}</h3>
          <button class="modal-close" :aria-label="t('pyApi.close')" @click="$emit('close')">
            <i class="fa-solid fa-times"></i>
          </button>
        </div>
        <div class="modal-content">
          <section class="api-section">
            <h4>{{ t("pyApi.dataIo") }}</h4>
            <div class="api-item">
              <code>flowfile_ctx.read_input()</code>
              <p>{{ t("pyApi.readInputAll") }}</p>
            </div>
            <div class="api-item">
              <code>flowfile_ctx.read_input("orders")</code>
              <p>
                {{ t("pyApi.readInputNamedBefore") }} <em>node_reference</em>
                {{ t("pyApi.readInputNamedAfter") }}
              </p>
            </div>
            <div class="api-item">
              <code>flowfile_ctx.read_inputs()</code>
              <p>{{ t("pyApi.readInputsDict") }}</p>
            </div>
            <div class="api-item">
              <code>flowfile_ctx.publish_output(df)</code>
              <p>{{ t("pyApi.publishOutput") }}</p>
            </div>
            <div class="api-item">
              <code>flowfile_ctx.publish_output(df, "rejected")</code>
              <p>{{ t("pyApi.publishNamed") }}</p>
            </div>
          </section>

          <section class="api-section">
            <h4>{{ t("pyApi.artifacts") }}</h4>
            <p class="section-description">{{ t("pyApi.artifactsDesc") }}</p>
            <div class="api-item">
              <code>flowfile_ctx.publish_artifact("model", obj)</code>
              <p>{{ t("pyApi.storeArtifact") }}</p>
            </div>
            <div class="api-item">
              <code>flowfile_ctx.read_artifact("model")</code>
              <p>{{ t("pyApi.readArtifact") }}</p>
            </div>
            <div class="api-item">
              <code>flowfile_ctx.delete_artifact("model")</code>
              <p>{{ t("pyApi.deleteArtifact") }}</p>
            </div>
            <div class="api-item">
              <code>flowfile_ctx.list_artifacts() -> list[ArtifactInfo]</code>
              <p v-html="t('pyApi.listArtifacts')"></p>
            </div>
          </section>

          <section class="api-section">
            <h4>{{ t("pyApi.display") }}</h4>
            <p class="section-description" v-html="t('pyApi.displayDesc')"></p>
            <div class="api-item">
              <code>display(obj)</code>
              <p>{{ t("pyApi.displayObj") }}</p>
            </div>
            <div class="api-item">
              <code>display(fig, "My Chart")</code>
              <p>{{ t("pyApi.displayTitle") }}</p>
            </div>
            <div class="api-item">
              <code>explore(df)</code>
              <p>{{ t("pyApi.explore") }}</p>
            </div>
          </section>

          <section class="api-section">
            <h4>{{ t("pyApi.globalArtifacts") }}</h4>
            <p class="section-description">{{ t("pyApi.globalArtifactsDesc") }}</p>
            <div class="api-item">
              <code>flowfile_ctx.publish_global("model", obj)</code>
              <p>{{ t("pyApi.publishGlobal") }}</p>
            </div>
            <div class="api-item">
              <code>flowfile_ctx.publish_global("model", obj, description="...", tags=["ml"])</code>
              <p>{{ t("pyApi.publishGlobalDesc") }}</p>
            </div>
            <div class="api-item">
              <code>flowfile_ctx.get_global("model")</code>
              <p>{{ t("pyApi.getGlobal") }}</p>
            </div>
            <div class="api-item">
              <code>flowfile_ctx.get_global("model", version=2)</code>
              <p>{{ t("pyApi.getGlobalVersion") }}</p>
            </div>
            <div class="api-item">
              <code
                >flowfile_ctx.list_global_artifacts(namespace_id?, tags?) ->
                list[GlobalArtifactInfo]</code
              >
              <p>
                List all available global artifacts. Each item has: <code>.id</code>,
                <code>.name</code>, <code>.version</code>, <code>.status</code>,
                <code>.python_type</code>, <code>.serialization_format</code>,
                <code>.size_bytes</code>, <code>.created_at</code>, <code>.tags</code>,
                <code>.owner_id</code>.
              </p>
            </div>
            <div class="api-item">
              <code>flowfile_ctx.delete_global_artifact("model")</code>
              <p>{{ t("pyApi.deleteGlobal") }}</p>
            </div>
          </section>

          <section class="api-section">
            <h4>{{ t("pyApi.logging") }}</h4>
            <p class="section-description">{{ t("pyApi.loggingDesc") }}</p>
            <div class="api-item">
              <code>flowfile_ctx.log("message")</code>
              <p>{{ t("pyApi.log") }}</p>
            </div>
            <div class="api-item">
              <code>flowfile_ctx.log_info("message")</code>
              <p>{{ t("pyApi.logInfo") }}</p>
            </div>
            <div class="api-item">
              <code>flowfile_ctx.log_warning("message")</code>
              <p>{{ t("pyApi.logWarning") }}</p>
            </div>
            <div class="api-item">
              <code>flowfile_ctx.log_error("message")</code>
              <p>{{ t("pyApi.logError") }}</p>
            </div>
          </section>

          <section class="api-section">
            <h4>{{ t("pyApi.fileUtils") }}</h4>
            <p class="section-description">
              Convenience helpers for working with your own files. Files written here are shared by
              all of your kernels, no one else's, and persist across kernel executions.
            </p>

            <div class="api-item">
              <code>flowfile_ctx.get_shared_location("test_file.csv")</code>
              <p>{{ t("pyApi.sharedLocation") }}</p>
            </div>
            <div class="api-item">
              <code>flowfile_ctx.get_shared_location("subdir/report.parquet")</code>
              <p>{{ t("pyApi.nestedPaths") }}</p>
            </div>
          </section>

          <section class="api-section">
            <h4>{{ t("pyApi.commonPatterns") }}</h4>

            <div class="pattern">
              <h5>{{ t("pyApi.basicTransform") }}</h5>
              <pre><code>import polars as pl

df = flowfile_ctx.read_input()
df = df.filter(pl.col("age") > 18)
flowfile_ctx.publish_output(df)</code></pre>
            </div>

            <div class="pattern">
              <h5>{{ t("pyApi.trainModel") }}</h5>
              <pre><code>import polars as pl
from sklearn.ensemble import RandomForestClassifier

df = flowfile_ctx.read_input().collect()
X = df.select(["feature_1", "feature_2"]).to_numpy()
y = df.get_column("target").to_numpy()

model = RandomForestClassifier()
model.fit(X, y)

flowfile_ctx.publish_artifact("model", model)
flowfile_ctx.publish_output(flowfile_ctx.read_input())</code></pre>
            </div>

            <div class="pattern">
              <h5>{{ t("pyApi.applyModel") }}</h5>
              <pre><code>import polars as pl

model = flowfile_ctx.read_artifact("model")
df = flowfile_ctx.read_input().collect()

X = df.select(["feature_1", "feature_2"]).to_numpy()
predictions = model.predict(X)

result = df.with_columns(
    pl.Series("prediction", predictions)
)
flowfile_ctx.publish_output(result.lazy())</code></pre>
            </div>

            <div class="pattern">
              <h5>{{ t("pyApi.publishGlobalArtifact") }}</h5>
              <pre><code>from sklearn.ensemble import RandomForestClassifier

model = flowfile_ctx.read_artifact("model")
flowfile_ctx.publish_global("rf_model", model,
    description="Trained random forest",
    tags=["ml", "production"])
flowfile_ctx.log_info("Model published to catalog")</code></pre>
            </div>

            <div class="pattern">
              <h5>{{ t("pyApi.writeShared") }}</h5>
              <pre><code>import polars as pl

df = flowfile_ctx.read_input().collect()

# Write to the shared directory (accessible from all services)
df.write_csv(flowfile_ctx.get_shared_location("exports/output.csv"))
df.write_parquet(flowfile_ctx.get_shared_location("exports/output.parquet"))</code></pre>
            </div>

            <div class="pattern">
              <h5>{{ t("pyApi.namedInputs") }}</h5>
              <pre><code>import polars as pl

# Read specific inputs by their source node name
orders = flowfile_ctx.read_input("orders")
customers = flowfile_ctx.read_input("customers")

# Join them
result = orders.join(customers, on="customer_id")
flowfile_ctx.publish_output(result)</code></pre>
            </div>

            <div class="pattern">
              <h5>{{ t("pyApi.multipleOutputs") }}</h5>
              <pre><code>import polars as pl

df = flowfile_ctx.read_input()
clean = df.filter(pl.col("valid") == True)
rejected = df.filter(pl.col("valid") == False)

# Each goes to a different output handle
flowfile_ctx.publish_output(clean, "clean")
flowfile_ctx.publish_output(rejected, "rejected")</code></pre>
            </div>
          </section>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup lang="ts">
import { useI18n } from "vue-i18n";

const { t } = useI18n();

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
  /* Above the expanded editor dialog (200001) — this modal also opens from inside it. */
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
