import React, { useState, useEffect } from "react";
import { useSaved } from "./Panels";
import layers from "./layers";
export function Models({
  pick,
  provider,
}: {
  provider: string;
  pick: (s: string) => void;
}) {
  const [names, set] = useState<string[]>([]),
    [info, status] = useState("");
  async function refresh() {
    status("Connecting…");
    set([]);
    try {
      const r = await fetch("/api/models?provider=" + provider, {
        signal: AbortSignal.timeout(7000),
      });
      if (!r.ok) throw Error();
      const list: string[] = await r.json();
      set(list);
      status(list.length ? "Choose an installed model" : "No installed models");
    } catch {
      status("Check Mia’s backend and provider configuration.");
    }
  }
  return (
    <>
      <button onClick={refresh}>Find models</button>
      <p role="status">{info}</p>
      {names.map((n) => (
        <button key={n} onClick={() => pick(n)}>
          {n}
        </button>
      ))}
    </>
  );
}
export function Audio({ review }: { review: (s: string) => void }) {
  const [voices, set] = useState<SpeechSynthesisVoice[]>([]),
    [selected, pick] = useSaved("speaker", "");
  const [note, status] = useState(""),
    [running, start] = useState(false);
  const session = React.useRef<any>(null);
  useEffect(() => {
    const s = window.speechSynthesis;
    function update() {
      set(s?.getVoices().filter((v) => v.localService) ?? []);
    }
    update();
    s?.addEventListener("voiceschanged", update);
    return () => {
      s?.removeEventListener("voiceschanged", update);
      s?.cancel();
      if (session.current) {
        session.current.onresult = null;
        session.current.abort();
      }
    };
  }, []);
  const voice = voices.find((v) => v.voiceURI === selected) ?? voices[0];
  function dictate() {
    if (running) {
      session.current?.stop();
      return;
    }
    const w = window as any,
      R = w.SpeechRecognition || w.webkitSpeechRecognition;
    if (!R || !("processLocally" in R.prototype)) {
      status("Offline dictation is unavailable on this device.");
      return;
    }
    const r = (session.current = new R());
    r.processLocally = true;
    r.lang = voice?.lang || "en-US";
    r.onresult = (e: any) => review(e.results[0][0].transcript);
    r.onend = () => start(false);
    r.onerror = () =>
      status("Check microphone access and installed speech languages.");
    try {
      r.start();
      start(true);
      status("");
    } catch {
      status("Could not start dictation.");
    }
  }
  return (
    <>
      <button onClick={dictate}>
        {running ? "Finish dictation" : "Dictate to chat"}
      </button>
      <p role="status">{note}</p>
      {voice ? (
        <>
          <label>
            Local voice
            <select
              value={voice.voiceURI}
              onChange={(e) => pick(e.target.value)}
            >
              {voices.map((v) => (
                <option key={v.voiceURI} value={v.voiceURI}>
                  {v.name}
                </option>
              ))}
            </select>
          </label>
          <button
            onClick={() => {
              const line = new SpeechSynthesisUtterance("Hi, I am Mia.");
              line.voice = voice;
              speechSynthesis.cancel();
              speechSynthesis.speak(line);
            }}
          >
            Preview voice
          </button>
        </>
      ) : (
        <p>No local playback voices detected.</p>
      )}
    </>
  );
}
export function Desk({ review }: { review: (s: string) => void }) {
  const [file, set] = useState(""),
    [text, edit] = useState(""),
    [query, search] = useState(""),
    [image, preview] = useState(""),
    [error, warn] = useState("");
  return (
    <>
      <h2>Inspect a file</h2>
      <p>Preview locally. Only text added to a draft can be sent.</p>
      <input
        aria-label="Choose file"
        type="file"
        accept=".txt,.md,.csv,.py,.json,.png,.jpg,.jpeg"
        onChange={async (e) => {
          const f = e.target.files?.[0];
          if (!f) return;
          edit("");
          preview("");
          warn("");
          search("");
          set(f.name);
          const img = ["image/jpeg", "image/png"].includes(f.type);
          if (f.size > (img ? 5000000 : 1000000))
            return warn("Choose a smaller file.");
          if (img) {
            const reader = new FileReader();
            reader.onload = () => preview(String(reader.result));
            reader.readAsDataURL(f);
          } else edit(await f.text());
        }}
      />
      <p>{error || file}</p>
      {image && <img src={image} alt={file} />}
      {text && (
        <>
          <input
            placeholder="Find lines"
            value={query}
            onChange={(e) => search(e.target.value)}
          />
          <pre>
            {text
              .split("\n")
              .filter((l) => l.toLowerCase().includes(query.toLowerCase()))
              .join("\n")}
          </pre>
          <button disabled={text.length > 16000} onClick={() => review(text)}>
            Add to chat
          </button>
          {text.length > 16000 && <p>Chat limit is 16,000 characters.</p>}
        </>
      )}
      <details>
        <summary>Device information</summary>
        <p>
          {navigator.platform} · {navigator.hardwareConcurrency} logical
          processors · {screen.width} × {screen.height}
        </p>
      </details>
    </>
  );
}
const ops = ["Slug", "Uppercase", "Normalize spaces"];
function transform(mode: string, input: string) {
  return mode === "Slug"
    ? input
        .trim()
        .toLowerCase()
        .replace(/[^\p{L}\p{N}]+/gu, "-")
        .replace(/^-|-$/g, "")
    : mode === "Uppercase"
      ? input.toUpperCase()
      : input.trim().replace(/\s+/g, " ");
}
type Revision = { mode: string; time: string };
export function Lab({ tab }: { tab: string }) {
  const [history, save] = useSaved<Revision[]>("skillHistory", []);
  const active = history[0]?.mode ?? ops[0];
  const [mode, pick] = useState(active),
    [input, type] = useState(""),
    [pending, ask] = useState(false);
  const [results, record] = useSaved<string[]>("checks", []);
  function activate(m: string) {
    save([
      { mode: m, time: new Date().toISOString() },
      ...(history.length
        ? history
        : [{ mode: active, time: new Date().toISOString() }]),
    ]);
    ask(false);
  }
  if (tab === "Evolution")
    return (
      <>
        <h2>Text skill history</h2>
        <p>Default operation · {active}</p>
        {!history.length && (
          <p>No changes yet. Review a new default in Text skills.</p>
        )}
        {history.map((r, i) => (
          <div className="row" key={i}>
            <span>
              {r.mode}
              <br />
              {new Date(r.time).toLocaleString()}
            </span>
            {i > 0 && r.mode !== active && (
              <button
                onClick={() => {
                  if (confirm("Restore " + r.mode + "?")) activate(r.mode);
                }}
              >
                Restore
              </button>
            )}
          </div>
        ))}
        <p>Generated code revisions require the SPS runtime.</p>
      </>
    );
  if (tab === "Experiments")
    return (
      <>
        <h2>Local checks</h2>
        <button
          onClick={() =>
            record(
              [
                ...ops.map(
                  (o, i) =>
                    [
                      o,
                      transform(o, "Hello  World") ===
                        ["hello-world", "HELLO  WORLD", "Hello World"][i],
                    ] as const,
                ),
                ["SPS layers", layers.length === 10] as const,
              ].map(([k, v]) => k + " · " + (v ? "Passed" : "Failed")),
            )
          }
        >
          Run checks
        </button>
        {results.map((r) => (
          <div className="row" key={r}>
            {r}
          </div>
        ))}
        <p>These checks cover built-in operations. No SPS trials connected.</p>
      </>
    );
  return (
    <>
      <label>
        Text operation
        <select
          value={mode}
          onChange={(e) => {
            pick(e.target.value);
            ask(false);
          }}
        >
          {ops.map((x) => (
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
      <output>{transform(mode, input)}</output>
      {mode !== active &&
        (!pending ? (
          <button onClick={() => ask(true)}>Review default</button>
        ) : (
          <div className="row">
            <span>
              {active} → {mode}
            </span>
            <button onClick={() => activate(mode)}>Approve</button>
            <button onClick={() => ask(false)}>Cancel</button>
          </div>
        ))}
    </>
  );
}
type Preferences = {
  coding: string;
  urdu: string;
  backup: string;
  compact: boolean;
  style: string;
};
type Route = {
  provider: string;
  model: string;
  task: string;
  ok: boolean;
  ms: number;
};
export function Routing({
  local,
  prefs,
  update,
}: {
  local: boolean;
  prefs: Preferences;
  update: (p: Preferences) => void;
}) {
  const [events, set] = useState<Route[]>([]),
    [note, say] = useState("");
  return (
    <details>
      <summary>Brain & routing</summary>
      <label>
        Response style
        <select
          value={prefs.style}
          onChange={(e) => update({ ...prefs, style: e.target.value })}
        >
          {["Balanced", "Concise", "Detailed"].map((v) => (
            <option key={v}>{v}</option>
          ))}
        </select>
      </label>
      <label>
        Low memory
        <input
          type="checkbox"
          checked={prefs.compact}
          onChange={(e) => update({ ...prefs, compact: e.target.checked })}
        />
      </label>
      {local &&
        (["coding", "urdu", "backup"] as const).map((k) => (
          <label key={k}>
            {k === "urdu" ? "Urdu" : k === "coding" ? "Coding" : "Backup"} model
            <input
              value={prefs[k]}
              placeholder="Optional"
              onChange={(e) => update({ ...prefs, [k]: e.target.value.trim() })}
            />
          </label>
        ))}
      <button
        onClick={async () => {
          try {
            const r = await fetch("/api/routes");
            if (!r.ok) throw Error();
            const rows = await r.json();
            set(rows);
            say(rows.length ? "" : "No requests this session.");
          } catch {
            say("History unavailable.");
          }
        }}
      >
        Recent requests
      </button>
      <p>{note}</p>
      {events.map((e, i) => (
        <div className="row" key={i}>
          {e.provider} · {e.model} · {e.task} · {e.ok ? "OK" : "Failed"} ·{" "}
          {e.ms} ms
        </div>
      ))}
    </details>
  );
}
