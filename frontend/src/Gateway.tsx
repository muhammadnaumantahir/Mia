import React, { useState, useEffect } from "react";
export async function readReply(response: Response, show: (v: string) => void) {
  if (!response.headers.get("content-type")?.includes("ndjson"))
    return response.json();
  const reader = response
    .body!.pipeThrough(new TextDecoderStream())
    .getReader();
  let pending = "",
    content = "";
  while (true) {
    const { value, done } = await reader.read();
    if (done) throw Error("Incomplete reply");
    const lines = (pending + value).split("\n");
    pending = lines.pop()!;
    for (const line of lines) {
      const item = JSON.parse(line);
      if (item.error) return { error: item.error };
      if (item.route) return { content, route: item.route };
      content += item.delta;
      show(content);
    }
  }
}
export function Vault({ provider }: { provider: string }) {
  const [key, type] = useState(""),
    [info, set] = useState(""),
    [busy, wait] = useState(false);
  async function call(method: string) {
    wait(true);
    try {
      const r = await fetch("/api/keys/" + provider, {
        method,
        headers: { "X-Mia-Vault": "1" },
        body: method === "PUT" ? key : undefined,
      });
      const result = await r.json();
      if (!r.ok) {
        set(result.detail);
        return;
      }
      set(
        (result.saved ? "Saved in system vault." : "No stored key.") +
          (result.environment ? " Environment key takes priority." : ""),
      );
    } catch {
      set("Vault unavailable.");
    } finally {
      wait(false);
      type("");
    }
  }
  useEffect(() => {
    void call("GET");
  }, [provider]);
  return (
    <details>
      <summary>API key · {provider}</summary>
      <p role="status">{info}</p>
      <input
        aria-label="API key"
        autoComplete="off"
        type="password"
        disabled={busy}
        value={key}
        onChange={(e) => type(e.target.value)}
      />
      <button disabled={busy || !key} onClick={() => call("PUT")}>
        Save key
      </button>
      <button
        disabled={busy}
        onClick={() => {
          if (confirm("Delete stored key for " + provider + "?"))
            call("DELETE");
        }}
      >
        Delete key
      </button>
    </details>
  );
}
