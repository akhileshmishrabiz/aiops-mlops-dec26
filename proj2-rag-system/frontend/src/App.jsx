import { useEffect, useState } from "react";
import { getConfig } from "./api.js";
import ModelPicker from "./components/ModelPicker.jsx";
import Documents from "./components/Documents.jsx";
import Chat from "./components/Chat.jsx";

export default function App() {
  const [config, setConfig] = useState(null);
  const [error, setError] = useState("");
  const [settings, setSettings] = useState({ provider: "ollama", model: "", topK: 4, mode: "rag" });

  const loadConfig = () =>
    getConfig()
      .then((cfg) => {
        setConfig(cfg);
        setError("");
        return cfg;
      })
      .catch((e) => setError(`Backend unreachable: ${e.message}`));

  useEffect(() => {
    loadConfig().then((cfg) => {
      if (!cfg) return;
      const provider = cfg.default_provider;
      setSettings((s) => ({ ...s, provider, model: cfg.providers[provider].default_model, topK: cfg.top_k }));
    });
  }, []);

  return (
    <div className="layout">
      <aside className="sidebar">
        <h1>RAG System</h1>
        {error && <div className="error">{error}</div>}
        {config && (
          <>
            <ModelPicker config={config} settings={settings} onChange={setSettings} />
            <Documents config={config} onIndexChange={loadConfig} />
          </>
        )}
      </aside>
      <main className="main">
        <Chat settings={settings} />
      </main>
    </div>
  );
}
