import React, { useEffect, useRef, useState } from "react";
import layers from "./layers";
import { Trash2, Mic, Square } from "lucide-react";
export function useSaved<T>(key: string, initial: T) {
  const [value, set] = useState<T>(
    () => JSON.parse(localStorage.getItem("mia." + key) ?? "null") ?? initial,
  );
  useEffect(() => {
    localStorage.setItem("mia." + key, JSON.stringify(value));
  }, [key, value]);
  return [value, set] as const;
}
export function Ribbon() {
  return (
    <svg className="ribbon" viewBox="0 0 800 164" aria-hidden>
      <defs>
        <linearGradient id="light">
          <stop stopColor="#408fff" stopOpacity="0" />
          <stop offset=".3" stopColor="#706fff" />
          <stop offset=".54" stopColor="#53faff" />
          <stop offset=".79" stopColor="#388cff" />
          <stop offset="1" stopColor="#567bff" stopOpacity="0" />
        </linearGradient>
      </defs>
      {Array.from({ length: 62 }, (_, i) => (
        <path
          key={i}
          d={`M0 90 C210 ${140 - i * 2} 230 ${-100 + i * 6} 404 ${92 - i * 0.35} S590 ${-42 + i * 4} 800 80`}
          fill="none"
          stroke="url(#light)"
          opacity=".46"
          strokeWidth=".85"
        />
      ))}
    </svg>
  );
}
export function Voice() {
  const [status, set] = useState("Ready for a microphone test"),
    [active, on] = useState(false);
  const meter = useRef<HTMLMeterElement>(null),
    session = useRef(0),
    cleanup = useRef(() => {});
  function stop() {
    session.current++;
    cleanup.current();
    on(false);
    set("Microphone off");
  }
  useEffect(
    () => () => {
      session.current++;
      cleanup.current();
    },
    [],
  );
  async function start() {
    const id = ++session.current;
    on(true);
    set("Waiting for permission");
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      if (id !== session.current) {
        stream.getTracks().forEach((t) => t.stop());
        return;
      }
      cleanup.current = () => stream.getTracks().forEach((t) => t.stop());
      const ctx = new AudioContext(),
        an = ctx.createAnalyser(),
        data = new Uint8Array(an.frequencyBinCount);
      let frame = 0;
      cleanup.current = () => {
        cancelAnimationFrame(frame);
        stream.getTracks().forEach((t) => t.stop());
        void ctx.close();
      };
      ctx.createMediaStreamSource(stream).connect(an);
      function tick() {
        an.getByteFrequencyData(data);
        if (meter.current) meter.current.value = Math.max(...data);
        frame = requestAnimationFrame(tick);
      }
      tick();
      set("Testing microphone · audio stays on device");
    } catch {
      if (id === session.current) {
        stop();
        set("Microphone unavailable. Check device permissions.");
      }
    }
  }
  return (
    <section className="hero">
      <Ribbon />
      <h1>Voice</h1>
      <p>{status}</p>
      {active && <meter aria-label="Input level" max="255" ref={meter} />}
      <button onClick={active ? stop : start}>
        {active ? <Square /> : <Mic />}
        {active ? "Stop" : "Test microphone"}
      </button>
      <p>Voice transcription is not connected yet.</p>
    </section>
  );
}
type Entry = { title: string; done: boolean };
export function Workspace({ kind }: { kind: string }) {
  const [rows, save] = useSaved<Entry[]>(kind, []);
  const [title, type] = useState("");
  return (
    <>
      <form
        className="bar"
        onSubmit={(e) => {
          e.preventDefault();
          if (title.trim()) {
            save([{ title: title.trim(), done: false }, ...rows]);
            type("");
          }
        }}
      >
        <input
          aria-label={kind}
          placeholder={kind === "Tasks" ? "Add a task" : "Write a private note"}
          value={title}
          onChange={(e) => type(e.target.value)}
        />
        <button disabled={!title.trim()}>Add</button>
      </form>
      {!rows.length && <p>No {kind.toLowerCase()} yet.</p>}
      {rows.map((r, i) => (
        <div className="row" key={i}>
          {kind === "Tasks" && (
            <input
              aria-label="Complete task"
              type="checkbox"
              checked={r.done}
              onChange={() =>
                save(
                  rows.map((x, j) => (i === j ? { ...x, done: !x.done } : x)),
                )
              }
            />
          )}
          <span style={{ textDecoration: r.done ? "line-through" : "" }}>
            {r.title}
          </span>
          <button
            aria-label="Remove"
            onClick={() => save(rows.filter((_, j) => i !== j))}
          >
            <Trash2 />
          </button>
        </div>
      ))}
    </>
  );
}
type Branch = { key: string; subcomponents: Branch[] };
function Tree({ nodes }: { nodes: Branch[] }) {
  return (
    <ul>
      {nodes.map((n) => (
        <li key={n.key}>
          {n.key.replaceAll("_", " ")}
          {!!n.subcomponents.length && <Tree nodes={n.subcomponents} />}
        </li>
      ))}
    </ul>
  );
}
export function Core() {
  const [tab, show] = useState("Capabilities");
  return (
    <>
      <nav>
        {[
          "Workspace",
          "Capabilities",
          "Code graph",
          "Evolution",
          "Experiments",
          "Text skills",
        ].map((t) => (
          <button key={t} aria-current={tab === t} onClick={() => show(t)}>
            {t}
          </button>
        ))}
      </nav>
      {tab === "Workspace" ? (
        <Workspace kind="Notes" />
      ) : tab === "Text skills" ? (
        <Skills />
      ) : tab === "Code graph" ? (
        <>
          <p>SPS component tree · source dependencies pending</p>
          {layers.map((l) => (
            <details key={l.key}>
              <summary>
                {l.layer_id}　{l.name}
              </summary>
              <p>{l.responsibility}</p>
              <Tree nodes={l.subcomponents} />
            </details>
          ))}
        </>
      ) : tab === "Capabilities" ? (
        [
          "Local Ollama chat",
          "Text attachments",
          "Local tasks and notes",
          "Microphone test",
        ].map((t) => (
          <div key={t} className="row">
            {t}
          </div>
        ))
      ) : (
        <p>{tab} will appear here when the SPS runtime is connected.</p>
      )}
    </>
  );
}
function Skills() {
  const [input, type] = useState("");
  const [mode, choose] = useState("Slug");
  const result =
    mode === "Slug"
      ? input
          .trim()
          .toLowerCase()
          .replace(/[^\p{L}\p{N}]+/gu, "-")
          .replace(/^-|-$/g, "")
      : mode === "Uppercase"
        ? input.toUpperCase()
        : input.trim().replace(/\s+/g, " ");
  return (
    <>
      <label>
        Text operation
        <select value={mode} onChange={(e) => choose(e.target.value)}>
          {["Slug", "Uppercase", "Normalize spaces"].map((x) => (
            <option key={x}>{x}</option>
          ))}
        </select>
      </label>
      <textarea
        rows={5}
        placeholder="Enter text"
        value={input}
        onChange={(e) => type(e.target.value)}
      />
      <output>{result}</output>
    </>
  );
}
