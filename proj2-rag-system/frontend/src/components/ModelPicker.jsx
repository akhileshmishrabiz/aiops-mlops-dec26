import { useEffect, useState } from "react";
import { getModels } from "../api.js";

const PROVIDER_LABELS = { ollama: "Local (Ollama)", openai: "OpenAI" };

export const MODE_LABELS = {
  rag: "Documents only",
  hybrid: "Documents + model knowledge",
  llm: "Model only (no RAG)",
};

export default function ModelPicker({ config, settings, onChange }) {
  const [models, setModels] = useState([]);
  const [error, setError] = useState("");
  const { provider, model, topK, mode } = settings;

  // Reload the model list whenever the provider changes.
  useEffect(() => {
    setError("");
    setModels([]);
    getModels(provider)
      .then((res) => setModels(res.models))
      .catch((e) => setError(e.message));
  }, [provider]);

  const pickProvider = (p) =>
    onChange({ ...settings, provider: p, model: config.providers[p].default_model });

  // Always show the current model, even if the provider didn't list it.
  const options = models.includes(model) || !model ? models : [model, ...models];

  return (
    <section className="panel">
      <h2>Model</h2>
      <div className="toggle">
        {Object.keys(config.providers).map((p) => (
          <button
            key={p}
            className={p === provider ? "active" : ""}
            disabled={!config.providers[p].available}
            title={config.providers[p].available ? "" : "Set OPENAI_API_KEY in backend/.env"}
            onClick={() => pickProvider(p)}
          >
            {PROVIDER_LABELS[p] || p}
          </button>
        ))}
      </div>

      <label>
        Chat model
        <select value={model} onChange={(e) => onChange({ ...settings, model: e.target.value })}>
          {options.map((m) => (
            <option key={m}>{m}</option>
          ))}
        </select>
      </label>
      {error && <div className="error small">{error}</div>}

      <label>
        Answer from
        <select value={mode} onChange={(e) => onChange({ ...settings, mode: e.target.value })}>
          {Object.entries(MODE_LABELS).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </select>
      </label>

      <label className={mode === "llm" ? "disabled" : ""}>
        Chunks to retrieve: {topK}
        <input
          type="range"
          min="1"
          max="10"
          value={topK}
          onChange={(e) => onChange({ ...settings, topK: Number(e.target.value) })}
        />
      </label>
    </section>
  );
}
