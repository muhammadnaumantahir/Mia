import { Observe } from "./Sensors";
import { Workflows, type Engine } from "./Workflows";
import { Handoff, type Board } from "./Handoff";
import { Studio } from "./Studio";
import { Desktop } from "./Desktop";
import { Vision } from "./Vision";
import { Knowledge, SourceMap } from "./Knowledge";
import { Audio, Lab, Desk } from "./Tools";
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
export function Voice({ review }: { review: (s: string) => void }) {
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
      {!active && <Audio review={review} />}
    </section>
  );
}
export function Workspace({ board }: { board: Board }) {
  const { Notes: rows, saveNotes: save } = board;
  const [title, type] = useState("");
  return (
    <>
      <form
        className="bar"
        onSubmit={(e) => {
          e.preventDefault();
          if (title.trim()) {
            save([
              { id: crypto.randomUUID(), title: title.trim(), done: false },
              ...rows,
            ]);
            board.trigger("Notes", title.trim());
            type("");
          }
        }}
      >
        <textarea
          rows={2}
          aria-label="Notes"
          placeholder="Write a private note"
          value={title}
          onChange={(e) => type(e.target.value)}
        />
        <button disabled={!title.trim()}>Add</button>
      </form>
      {!rows.length && <p>No notes yet.</p>}
      {rows.map((r, i) => (
        <div key={r.id ?? i}>
          <div className="row">
            <span style={{ whiteSpace: "pre-wrap", overflowWrap: "anywhere" }}>
              {r.title}
            </span>
            <button
              aria-label="Remove"
              onClick={() => save(rows.filter((_, j) => i !== j))}
            >
              <Trash2 />
            </button>
          </div>
          <Handoff board={board} text={r.title} to="Tasks" />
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
export function Core({
  engine,
  review,
}: {
  engine: Engine;
  review: (s: string) => void;
}) {
  const [filter, search] = useState("");
  const [tab, show] = useState("Capabilities");
  return (
    <>
      <nav>
        {[
          "Workspace",
          "Desktop",
          "Knowledge",
          "Developer",
          "Workflows",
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
      {tab === "Workflows" ? (
        <Workflows engine={engine} />
      ) : tab === "Developer" ? (
        <Studio />
      ) : tab === "Desktop" ? (
        <Desktop />
      ) : tab === "Knowledge" ? (
        <Knowledge review={review} />
      ) : tab === "Workspace" ? (
        <>
          <Desk review={review} />
          <Vision />
          <Observe />
        </>
      ) : tab === "Text skills" ? (
        <Lab key={tab} tab={tab} />
      ) : tab === "Code graph" ? (
        <>
          <input
            placeholder="Find component"
            value={filter}
            onChange={(e) => search(e.target.value)}
          />
          <SourceMap />
          <p>SPS component tree</p>
          {layers
            .filter((l) =>
              JSON.stringify(l)
                .toLowerCase()
                .includes(filter.toLowerCase().replaceAll(" ", "_")),
            )
            .map((l) => (
              <details key={l.key} open={!!filter}>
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
        <Lab key={tab} tab={tab} />
      )}
    </>
  );
}
