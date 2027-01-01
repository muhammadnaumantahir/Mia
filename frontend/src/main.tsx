import { Models } from "./Tools";
import React, { useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  AudioLines,
  ArrowUp,
  Square,
  Paperclip,
  MessageSquare,
  Settings,
  Layers,
  PanelLeft,
  SquarePen,
  ListChecks,
  Notebook,
  Trash2,
  Orbit,
} from "lucide-react";
import { Core, Ribbon, Voice, Workspace, useSaved } from "./Panels";
import "./style.css";
type Msg = { role: "user" | "assistant"; content: string };
function Mia() {
  const [chats, set] = useSaved<Msg[][]>("history", []),
    [id, select] = useState(-1);
  const [draft, edit] = useState(""),
    [model, pick] = useSaved("model", "qwen3:4b");
  const [busy, wait] = useState(false),
    [error, warn] = useState(""),
    [page, go] = useState("Chat");
  const [query, search] = useState(""),
    [closed, collapse] = useState(innerWidth < 760),
    [name, rename] = useSaved("name", "");
  const abort = useRef<AbortController | null>(null);
  const [ready, finish] = useSaved("setup", false);
  const messages = chats[id] ?? [];
  function review(s: string) {
    if (busy) return alert("Wait for the current reply.");
    if (draft.length + s.length + (draft ? 1 : 0) > 16000)
      return alert("Make room in your draft first.");
    edit(draft ? draft + "\n" + s : s);
    open("Chat");
  }
  function open(p: string) {
    go(p);
    if (innerWidth < 760) collapse(true);
  }
  function chat(i: number) {
    select(i);
    edit("");
    warn("");
    open("Chat");
  }
  async function send() {
    if (busy || !draft.trim()) return;
    const next: Msg[] = [...messages, { role: "user", content: draft.trim() }];
    wait(true);
    warn("");
    abort.current = new AbortController();
    try {
      const response = await fetch("/api/chat", {
        signal: abort.current.signal,
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ model, messages: next.slice(-20) }),
      });
      if (!response.ok) throw Error();
      const { content } = await response.json();
      const updated: Msg[] = [...next, { role: "assistant", content }];
      if (id < 0) {
        set([updated, ...chats]);
        select(0);
      } else set(chats.map((c, i) => (i === id ? updated : c)));
      edit("");
    } catch {
      if (!abort.current.signal.aborted)
        warn("Check the backend, Ollama and installed model in Settings.");
    } finally {
      wait(false);
    }
  }
  const links = [
    ["Voice", AudioLines],
    ["Tasks", ListChecks],
    ["Notes", Notebook],
    ["Mia Core", Layers],
  ] as const;
  return (
    <>
      {!closed && (
        <aside>
          <h2>
            <Orbit /> Mia
          </h2>
          <button className="new" disabled={busy} onClick={() => chat(-1)}>
            <SquarePen />
            New chat
          </button>
          {links.map(([label, Icon]) => (
            <button
              key={label}
              aria-current={page === label}
              onClick={() => open(label)}
            >
              <Icon />
              {label}
            </button>
          ))}
          <small>Recent chats</small>
          {chats.length > 0 && (
            <input
              placeholder="Search chats"
              value={query}
              onChange={(e) => search(e.target.value)}
            />
          )}
          <div className="scroll">
            {chats.map(
              (c, i) =>
                c.some((m) =>
                  m.content.toLowerCase().includes(query.toLowerCase()),
                ) && (
                  <button
                    disabled={busy}
                    key={i}
                    aria-current={page === "Chat" && id === i}
                    onClick={() => chat(i)}
                  >
                    <MessageSquare />
                    <span>{c[0].content}</span>
                  </button>
                ),
            )}
          </div>
          <button onClick={() => open("Settings")}>
            <Settings />
            Settings
          </button>
        </aside>
      )}
      <main>
        {!ready && page === "Chat" && (
          <div className="row">
            <span>Welcome to Mia · Use a local Ollama model</span>
            <button
              onClick={() => {
                finish(true);
                open("Settings");
              }}
            >
              Set up
            </button>
            <button onClick={() => finish(true)}>Skip</button>
          </div>
        )}
        <header>
          <button aria-label="Sidebar" onClick={() => collapse(!closed)}>
            <PanelLeft />
          </button>
          {page}
          {page === "Chat" ? (
            <>
              <button className="model" onClick={() => open("Settings")}>
                {model || "Choose model"}
              </button>
              {id >= 0 && (
                <button
                  disabled={busy}
                  aria-label="Delete chat"
                  onClick={() => {
                    if (confirm("Delete this conversation?")) {
                      set(chats.filter((_, i) => i !== id));
                      chat(-1);
                    }
                  }}
                >
                  <Trash2 />
                </button>
              )}
            </>
          ) : (
            <button className="model" onClick={() => open("Chat")}>
              Back to chat
            </button>
          )}
        </header>
        <article key={page}>
          {page === "Chat" ? (
            <>
              {!messages.length && (
                <section className="hero">
                  <Ribbon />
                  <h1>{name ? "Hello, " + name : "How can I help?"}</h1>
                  <nav>
                    {links.slice(0, 3).map(([label, Icon]) => (
                      <button key={label} onClick={() => open(label)}>
                        <Icon />
                        {label}
                      </button>
                    ))}
                  </nav>
                </section>
              )}
              {messages.map((m, i) => (
                <div className="message" key={i}>
                  <b>{m.role === "user" ? "You" : "Mia"}</b>
                  {m.content}
                </div>
              ))}
              {busy && <p role="status">Thinking…</p>}
              {error && <p role="alert">{error}</p>}
              <div
                ref={(el) => {
                  if (messages.length || error)
                    el?.scrollIntoView({ block: "nearest" });
                }}
              />
            </>
          ) : page === "Voice" ? (
            <Voice review={review} />
          ) : page === "Mia Core" ? (
            <Core review={review} />
          ) : page === "Settings" ? (
            <>
              <h2>General</h2>
              <label>
                Display name
                <input
                  value={name}
                  maxLength={40}
                  onChange={(e) => rename(e.target.value)}
                />
              </label>
              <h2>Models & API</h2>
              <label>
                Local Ollama model
                <input
                  value={model}
                  onChange={(e) => pick(e.target.value.trim())}
                />
              </label>
              <Models pick={pick} />
              <button onClick={() => open("Voice")}>Voice & audio</button>
              <p>
                Use an installed model tag. Chats, tasks and notes are stored in
                this browser profile.
              </p>
              <button
                disabled={busy || !chats.length}
                onClick={() => {
                  if (confirm("Delete all saved chats?")) {
                    set([]);
                    select(-1);
                  }
                }}
              >
                <Trash2 />
                Clear chats
              </button>
            </>
          ) : (
            <Workspace kind={page} />
          )}
        </article>
        {page === "Chat" && (
          <form
            className="composer"
            onSubmit={(e) => {
              e.preventDefault();
              send();
            }}
          >
            <textarea
              disabled={busy}
              maxLength={16000}
              placeholder="Message Mia…"
              value={draft}
              onChange={(e) => edit(e.target.value)}
              onKeyDown={(e) => {
                if (
                  e.key === "Enter" &&
                  !e.shiftKey &&
                  !e.nativeEvent.isComposing
                ) {
                  e.preventDefault();
                  send();
                }
              }}
            />
            <div className="bar">
              <button
                type="button"
                aria-label="Attach text"
                disabled={busy}
                onClick={() => document.getElementById("file")?.click()}
              >
                <Paperclip />
              </button>
              <input
                hidden
                id="file"
                type="file"
                accept=".txt,.md,.csv"
                onChange={async (e) => {
                  const f = e.target.files?.[0];
                  e.target.value = "";
                  if (!f) return;
                  if (f.size > 16000)
                    return warn("Choose a smaller text file.");
                  const text = await f.text();
                  if (draft.length + text.length >= 16000)
                    return warn("Attachment exceeds message limit.");
                  warn("");
                  edit(draft + "\n" + text);
                }}
              />
              <button
                type="button"
                aria-label="Voice mode"
                onClick={() => open("Voice")}
              >
                <AudioLines />
              </button>
              {busy ? (
                <button
                  type="button"
                  aria-label="Cancel"
                  onClick={() => abort.current?.abort()}
                >
                  <Square />
                </button>
              ) : (
                <button
                  className="send"
                  aria-label="Send"
                  disabled={!draft.trim()}
                >
                  <ArrowUp />
                </button>
              )}
            </div>
          </form>
        )}
      </main>
    </>
  );
}
createRoot(document.getElementById("root")!).render(<Mia />);
