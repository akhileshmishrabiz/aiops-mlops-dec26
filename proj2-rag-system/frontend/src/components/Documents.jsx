import { useEffect, useRef, useState } from "react";
import { deleteDocument, getDocuments, reindex, uploadDocuments } from "../api.js";

const ACCEPT = ".pdf,.txt,.md,.csv,.json,.log,.yaml,.yml";

export default function Documents({ config, onIndexChange }) {
  const [docs, setDocs] = useState([]);
  const [busy, setBusy] = useState("");
  const [message, setMessage] = useState("");
  const fileInput = useRef(null);

  const refresh = () => getDocuments().then(setDocs).catch((e) => setMessage(e.message));
  useEffect(() => {
    refresh();
  }, []);

  async function run(label, action) {
    setBusy(label);
    setMessage("");
    try {
      await action();
    } catch (e) {
      setMessage(e.message);
    } finally {
      setBusy("");
      refresh();
      onIndexChange();
    }
  }

  const upload = (files) =>
    run("Embedding documents…", async () => {
      const res = await uploadDocuments(files);
      if (res.errors.length) setMessage(res.errors.map((e) => `${e.file}: ${e.error}`).join("\n"));
    });

  const indexOutdated = config.index_embed_model && config.index_embed_model !== config.embed_model;

  return (
    <section className="panel">
      <h2>Documents</h2>

      <div
        className="dropzone"
        onClick={() => fileInput.current.click()}
        onDragOver={(e) => e.preventDefault()}
        onDrop={(e) => {
          e.preventDefault();
          upload(e.dataTransfer.files);
        }}
      >
        {busy || "Drop files here or click to upload"}
        <div className="hint">PDF, TXT, MD, CSV, JSON, YAML</div>
      </div>
      <input
        ref={fileInput}
        type="file"
        multiple
        accept={ACCEPT}
        hidden
        onChange={(e) => {
          upload(e.target.files);
          e.target.value = "";
        }}
      />

      {message && <div className="error small">{message}</div>}

      <ul className="doc-list">
        {docs.map((d) => (
          <li key={d.id}>
            <span title={d.name}>{d.name}</span>
            <small>{d.num_chunks} chunks</small>
            <button
              className="icon"
              title="Delete"
              onClick={() => run("Deleting…", () => deleteDocument(d.id))}
            >
              ×
            </button>
          </li>
        ))}
        {docs.length === 0 && <li className="muted">No documents yet</li>}
      </ul>

      <div className="embed-info">
        Embeddings: <code>{config.embed_model}</code>
        {indexOutdated && (
          <div className="error small">
            Index was built with <code>{config.index_embed_model}</code>. Re-index to search.
          </div>
        )}
        <button className="secondary" disabled={!!busy} onClick={() => run("Re-indexing…", reindex)}>
          Re-index all
        </button>
      </div>
    </section>
  );
}
