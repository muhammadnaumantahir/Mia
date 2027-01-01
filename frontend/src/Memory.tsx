import React, { useState } from "react";
export function Memory({
  enabled,
  toggle,
}: {
  enabled: boolean;
  toggle: (v: boolean) => void;
}) {
  const [facts, set] = useState<string[]>([]),
    [text, type] = useState(""),
    [error, warn] = useState(""),
    [busy, wait] = useState(false);
  async function change(operation: string, value = "") {
    wait(true);
    warn("");
    try {
      const r = await fetch("/api/memory", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Mia-Memory": "1" },
        body: JSON.stringify({ operation, text: value }),
      });
      if (!r.ok) throw Error();
      set(await r.json());
      if (operation === "save") type("");
    } catch {
      warn("Memory storage unavailable.");
    } finally {
      wait(false);
    }
  }
  return (
    <details
      onToggle={(e) => {
        if (e.currentTarget.open) void change("list");
      }}
    >
      <summary>Personal memory</summary>
      <label>
        Use matching facts in local chat
        <input
          type="checkbox"
          checked={enabled}
          onChange={(e) => toggle(e.target.checked)}
        />
      </label>
      <p>
        Saved in plain text on this computer. Avoid secrets. Replies may repeat
        facts in chat history.
      </p>
      <form
        className="bar"
        onSubmit={(e) => {
          e.preventDefault();
          void change("save", text);
        }}
      >
        <input
          disabled={busy}
          maxLength={300}
          value={text}
          onChange={(e) => type(e.target.value)}
          placeholder="Remember a preference"
        />
        <button disabled={busy || !text.trim()}>Save fact</button>
      </form>
      <p role="status">{error}</p>
      {facts.map((f) => (
        <div className="row" key={f}>
          <span>{f}</span>
          <button disabled={busy} onClick={() => change("forget", f)}>
            Forget
          </button>
        </div>
      ))}
    </details>
  );
}
