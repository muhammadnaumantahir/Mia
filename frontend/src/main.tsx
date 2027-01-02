import { Speaker } from "./Sensors";
import { useWorkflows } from "./Workflows";
import type { Item } from "./sps/evolution/handoff";
import { Agenda } from "./Agenda";
import { knowledge } from "./Knowledge";
import { Memory } from "./Memory";
import { HandsFree } from "./HandsFree";
import { Speech } from "./Speech";
import { Vault, readReply } from "./Gateway";
import { Models, Routing } from "./Tools";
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
  const [Tasks, saveTasks] = useSaved<Item[]>("Tasks", []);
  const [Notes, saveNotes] = useSaved<Item[]>("Notes", []);
  const engine = useWorkflows(saveTasks, saveNotes);
  const board = {
    trigger: engine.trigger,
    Tasks,
    Notes,
    saveTasks,
    saveNotes,
    review,
  };
  const [chats, set] = useSaved<Msg[][]>("history", []),
    [id, select] = useState(-1);
  const [draft, edit] = useState(""),
    [model, pick] = useSaved("model", "qwen3:4b");
  const [provider, choose] = useSaved("provider", "ollama");
  const [prefs, update] = useSaved("routing", {
    coding: "",
    urdu: "",
    backup: "",
    compact: false,
    style: "Balanced",
  });
  const local = ["ollama", "colibri"].includes(provider);
  const [extract, enable] = useSaved("extract", false),
    [pending, suggest] = useState<string[]>([]);
  const [recall, toggleRecall] = useSaved("recall", false);
  const [alternate, chooseAlt] = useState(""),
    [altModel, typeAlt] = useState(""),
    [partial, show] = useState("");
  const [route, report] = useState("");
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
    report("");
    select(i);
    edit("");
    warn("");
    open("Chat");
  }
  async function send() {
    if (busy || !draft.trim()) return;
    const next: Msg[] = [...messages, { role: "user", content: draft.trim() }];
    if (alternate && !altModel) {
      warn("Enter a fallback model or turn off fallback.");
      return;
    }
    if (!model) {
      warn("Choose a model in Settings.");
      return;
    }
    if (
      !local &&
      !confirm(
        "Send this message and recent conversation, including any pasted files, to " +
          provider +
          " / " +
          model +
          (alternate
            ? " and, on failure, " + alternate + " / " + altModel
            : "") +
          "? Provider charges may apply.",
      )
    )
      return;
    wait(true);
    report("");
    warn("");
    abort.current = new AbortController();
    try {
      const response = await fetch("/api/chat", {
        signal: abort.current.signal,
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          ...prefs,
          provider,
          stream: true,
          recall: local && recall,
          alternate,
          alternate_model: altModel,
          approved: local
            ? ""
            : provider +
              ":" +
              model +
              (alternate ? "|" + alternate + ":" + altModel : ""),
          model,
          messages: next.slice(-20),
        }),
      });
      if (!response.ok) {
        const data = await response.json();
        warn(
          typeof data.detail === "string"
            ? data.detail
            : "Check your model settings and message length.",
        );
        return;
      }
      const { content, route, error } = await readReply(response, show);
      if (error) {
        warn(error);
        return;
      }
      if (route)
        report(
          route.provider +
            " · " +
            route.model +
            " · " +
            route.ms +
            " ms" +
            (route.fallback ? " · fallback" : ""),
        );
      if (provider === "ollama" && extract)
        void knowledge("extract", draft, "", model)
          .then((facts: string[]) => {
            if (JSON.parse(localStorage.getItem("mia.extract") || "false"))
              suggest((old) =>
                Array.from(new Set([...old, ...facts])).slice(-12),
              );
          })
          .catch(() => warn("Memory suggestions unavailable."));
      const updated: Msg[] = [...next, { role: "assistant", content }];
      if (id < 0) {
        set([updated, ...chats]);
        select(0);
      } else set(chats.map((c, i) => (i === id ? updated : c)));
      edit("");
    } catch {
      if (!abort.current.signal.aborted)
        warn("Check Mia’s backend and provider settings.");
    } finally {
      show("");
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
                {provider} · {model || "Choose model"}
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
        <HandsFree
          key={provider + ":" + model}
          visible={page === "Voice"}
          provider={provider}
          model={model}
        />
        <Agenda board={board} visible={page === "Tasks"} />
        <article key={page} hidden={page === "Tasks"}>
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
                  {m.role === "assistant" &&
                    i === messages.length - 1 &&
                    !busy && <Speech key={id} text={m.content} />}
                </div>
              ))}
              {!!pending.length && (
                <button onClick={() => open("Settings")}>
                  Review suggested memories ({pending.length})
                </button>
              )}
              {route && <p>{route}</p>}
              {busy && (
                <div className="message" role="status">
                  {partial || "Thinking…"}
                </div>
              )}
              {error && <p role="alert">{error}</p>}
              <div
                ref={(el) => {
                  if (messages.length || error || partial)
                    el?.scrollIntoView({ block: "nearest" });
                }}
              />
            </>
          ) : page === "Voice" ? (
            <>
              <Voice review={review} />
              <Speaker />
            </>
          ) : page === "Mia Core" ? (
            <Core engine={engine} review={review} />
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
              <label>
                Suggest memories from Ollama chats
                <input
                  type="checkbox"
                  checked={extract}
                  onChange={(e) => {
                    enable(e.target.checked);
                    suggest([]);
                  }}
                />
              </label>
              {extract &&
                pending.map((f) => (
                  <div key={f} className="row">
                    <span>{f}</span>
                    <button
                      onClick={async () => {
                        const r = await fetch("/api/memory", {
                          method: "POST",
                          headers: {
                            "Content-Type": "application/json",
                            "X-Mia-Memory": "1",
                          },
                          body: JSON.stringify({ operation: "save", text: f }),
                        }).catch(() => null);
                        if (r?.ok) suggest((old) => old.filter((x) => x !== f));
                        else alert("Could not save fact.");
                      }}
                    >
                      Approve fact
                    </button>
                    <button
                      onClick={() =>
                        suggest((old) => old.filter((x) => x !== f))
                      }
                    >
                      Dismiss
                    </button>
                  </div>
                ))}
              <Memory
                key={pending.length}
                enabled={recall}
                toggle={toggleRecall}
              />
              <h2>Models & API</h2>
              <label>
                Provider
                <select
                  disabled={busy}
                  value={provider}
                  onChange={(e) => {
                    chooseAlt("");
                    typeAlt("");
                    choose(e.target.value);
                    pick("");
                    update({ ...prefs, coding: "", urdu: "", backup: "" });
                  }}
                >
                  {[
                    "ollama",
                    "colibri",
                    "openai",
                    "groq",
                    "openrouter",
                    "gemini",
                    "anthropic",
                    "mistral",
                    "deepseek",
                    "glm",
                    "nvidia",
                    "omniroute",
                    "freellmapi",
                    "custom",
                  ].map((v) => (
                    <option key={v}>{v}</option>
                  ))}
                </select>
              </label>
              {!local && (
                <>
                  <Vault key={provider} provider={provider} />
                  <label>
                    Automatic fallback
                    <select
                      value={alternate}
                      onChange={(e) => {
                        chooseAlt(e.target.value);
                        typeAlt("");
                      }}
                    >
                      <option value="">Off</option>
                      {[
                        "openai",
                        "groq",
                        "openrouter",
                        "gemini",
                        "anthropic",
                        "mistral",
                        "deepseek",
                        "glm",
                        "nvidia",
                        "omniroute",
                        "freellmapi",
                        "custom",
                      ]
                        .filter((p) => p !== provider)
                        .map((p) => (
                          <option key={p}>{p}</option>
                        ))}
                    </select>
                  </label>
                  {alternate && (
                    <>
                      <label>
                        Fallback model
                        <input
                          value={altModel}
                          onChange={(e) => typeAlt(e.target.value.trim())}
                        />
                      </label>
                      <Vault key={alternate} provider={alternate} />
                      {["freellmapi", "omniroute"].includes(alternate) && (
                        <Models
                          key={"alt-" + alternate}
                          provider={alternate}
                          pick={typeAlt}
                        />
                      )}
                    </>
                  )}
                </>
              )}
              <label>
                {provider === "ollama" ? "Local Ollama model" : "Model ID"}
                <input
                  value={model}
                  onChange={(e) => pick(e.target.value.trim())}
                />
              </label>
              <Models key={provider} provider={provider} pick={pick} />
              <Routing local={local} prefs={prefs} update={update} />
              <button onClick={() => open("Voice")}>Voice & audio</button>
              <p>Chats, tasks and notes are stored in this browser profile.</p>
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
          ) : page === "Tasks" ? null : (
            <Workspace board={board} />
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
