import React, { useEffect, useState } from "react";
export async function knowledge(
  op: string,
  data = "",
  name = "",
  model = "base",
) {
  const r = await fetch("/api/knowledge", {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-Mia-Memory": "1" },
    body: JSON.stringify({ op, data, name, model }),
  });
  if (!r.ok) throw Error("Check the file format, size and backend.");
  return r.json();
}
type Doc = { name: string; chunks: number; semantic: boolean };
type Hit = { name: string; page: number; chunk: number; text: string };
type Topic = { topic: string; sources: string[] };
export function Knowledge({ review }: { review: (s: string) => void }) {
  const [docs, list] = useState<Doc[]>([]),
    [hits, results] = useState<Hit[]>([]),
    [topics, graph] = useState<Topic[]>([]);
  const [query, type] = useState(""),
    [status, say] = useState(""),
    [busy, wait] = useState(false);
  async function run(op: string, file?: File, name = "") {
    wait(true);
    say("");
    results([]);
    graph([]);
    try {
      if (op === "index" && file) {
        if (file.size > 8000000) throw Error("File exceeds 8 MB.");
        if (
          docs.some((d) => d.name === file.name) &&
          !confirm("Replace the indexed copy?")
        )
          return;
        const encoded = await new Promise<string>((resolve, reject) => {
          const r = new FileReader();
          r.onload = () => resolve(String(r.result).split(",")[1]);
          r.onerror = reject;
          r.readAsDataURL(file);
        });
        const info = await knowledge("index", encoded, file.name);
        say(
          info.semantic
            ? "Semantic index ready"
            : "Keyword index ready. Re-index with nomic-embed-text for semantic search.",
        );
      }
      if (op === "search") {
        const data = await knowledge(op, query);
        results(data.hits);
        say(data.mode + " · " + data.hits.length + " matches");
      } else if (op === "graph") {
        const data = await knowledge(op);
        graph(data);
        say(
          data.length
            ? "Sources grouped by shared terms."
            : "Add documents or approved facts first.",
        );
      } else list(await knowledge(op === "remove" ? op : "list", "", name));
    } catch (e) {
      say(e instanceof Error ? e.message : "Could not load library.");
    } finally {
      wait(false);
    }
  }
  useEffect(() => {
    void run("list");
  }, []);
  return (
    <>
      <h2>Knowledge</h2>
      <form
        className="bar"
        onSubmit={(e) => {
          e.preventDefault();
          void run("search");
        }}
      >
        <input
          placeholder="Search documents"
          maxLength={500}
          value={query}
          onChange={(e) => type(e.target.value)}
        />
        <button disabled={busy || !query.trim()}>Search</button>
      </form>
      <button disabled={busy} onClick={() => run("graph")}>
        Knowledge graph
      </button>
      <p role="status">{busy ? "Working…" : status}</p>
      {hits.map((h, i) => (
        <details key={i}>
          <summary>
            {h.name} · p. {h.page} · passage {h.chunk}
          </summary>
          <p>{h.text}</p>
          <button
            onClick={() =>
              review(query + "\n[" + h.name + ", p. " + h.page + "] " + h.text)
            }
          >
            Add to draft
          </button>
        </details>
      ))}
      {topics.map((t) => (
        <details key={t.topic}>
          <summary>
            {t.topic} · {t.sources.length}
          </summary>
          {t.sources.map((s) => (
            <p key={s}>↳ {s}</p>
          ))}
        </details>
      ))}
      <h2>Local documents</h2>
      <p>
        Text, Markdown, CSV, Python, JSON or text PDF · stored locally in plain
        text
      </p>
      <input
        type="file"
        disabled={busy}
        aria-label="Index document"
        accept=".txt,.md,.csv,.json,.py,.pdf"
        onChange={(e) => {
          const f = e.target.files?.[0];
          if (f) void run("index", f);
          e.target.value = "";
        }}
      />
      {docs.map((d) => (
        <div className="row" key={d.name}>
          <span>
            {d.name} · {d.chunks} passages · {d.semantic ? "Hybrid" : "Keyword"}
          </span>
          <button
            disabled={busy}
            onClick={() => {
              if (confirm("Remove indexed copy?"))
                void run("remove", undefined, d.name);
            }}
          >
            Remove index
          </button>
        </div>
      ))}
    </>
  );
}

type ModuleInfo = {
  module: string;
  symbols: string[];
  imports: string[];
  usedBy: string[];
};
export function SourceMap() {
  const [nodes, set] = useState<ModuleInfo[]>([]),
    [selected, pick] = useState("mia.app"),
    [error, warn] = useState("");
  const node = nodes.find((n) => n.module === selected);
  async function load() {
    try {
      const r = await fetch("/api/source-map");
      if (!r.ok) throw Error();
      set(await r.json());
      warn("");
    } catch {
      warn("Start Mia’s backend to inspect Python modules.");
    }
  }
  return (
    <>
      <button onClick={load}>Inspect Python dependencies</button>
      {error && <p>{error}</p>}
      {node && (
        <>
          <label>
            Module
            <select value={selected} onChange={(e) => pick(e.target.value)}>
              {nodes.map((n) => (
                <option key={n.module}>{n.module}</option>
              ))}
            </select>
          </label>
          {(["imports", "usedBy"] as const).map((k) => (
            <section key={k}>
              <b>{k === "imports" ? "Imports" : "Used by"}</b>
              {node[k].map((n) => (
                <button
                  key={n}
                  disabled={!nodes.some((x) => x.module === n)}
                  onClick={() => pick(n)}
                >
                  {n}
                </button>
              ))}
            </section>
          ))}
          <p>{node.symbols.join(" · ")}</p>
        </>
      )}
    </>
  );
}
