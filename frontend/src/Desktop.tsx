import React, { useEffect, useState } from "react";
type State = {
  enabled: boolean;
  windows: [number, number, string][];
  keys: string[];
  apps: string[];
};
type Review = { review: string; summary: string };
export function Desktop() {
  const [data, set] = useState<State>(),
    [action, choose] = useState("open app"),
    [pending, hold] = useState<Review>(),
    [status, say] = useState(""),
    [busy, wait] = useState(false);
  const [watch, monitor] = useState(false),
    [stats, report] = useState("");
  useEffect(() => {
    if (!watch) return;
    const c = new AbortController();
    async function measure() {
      try {
        const r = await fetch("/api/desktop/metrics", {
          headers: { "X-Mia-Desktop": "1" },
          signal: c.signal,
        });
        if (!r.ok) throw Error();
        report(
          Object.entries(await r.json())
            .map(([k, v]) => k + " " + v + "%")
            .join(" · "),
        );
      } catch {
        report("Check desktop dependencies.");
      }
    }
    void measure();
    const timer = setInterval(measure, 5000);
    return () => {
      c.abort();
      clearInterval(timer);
    };
  }, [watch]);
  const pointer = ["click", "move pointer", "scroll"].includes(action);
  const target =
    pointer || ["key", "focus", "type", "desktop pilot"].includes(action);
  const file = ["copy", "move"].includes(action);
  async function refresh() {
    try {
      const r = await fetch("/api/desktop");
      if (!r.ok) throw Error();
      set(await r.json());
      say("");
    } catch {
      set(undefined);
      say("Start Mia’s local backend.");
    }
  }
  useEffect(() => {
    void refresh();
  }, []);
  async function submit(step: string, body: object) {
    wait(true);
    say("");
    try {
      const r = await fetch("/api/desktop/" + step, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Mia-Desktop": "1" },
        body: JSON.stringify(body),
      });
      const result = await r.json();
      hold(r.ok && result.review ? result : undefined);
      say(
        r.ok
          ? result.status || ""
          : typeof result.detail === "string"
            ? result.detail
            : "Check the fields.",
      );
    } catch {
      hold(undefined);
      say("Connection lost. Check the target before retrying.");
    } finally {
      wait(false);
    }
  }
  const options =
    action === "open app"
      ? data?.apps
      : action === "key"
        ? data?.keys
        : action === "scroll"
          ? ["Up", "Down"]
          : null;
  return (
    <>
      <h2>Desktop</h2>
      {data?.enabled && (
        <>
          <button onClick={() => monitor(!watch)}>
            {watch ? "Stop monitoring" : "Monitor system"}
          </button>
          {watch && <p>{stats}</p>}
        </>
      )}
      <p role="status">{status}</p>
      {pending ? (
        <>
          <p>{pending.summary}</p>
          <p>Review expires in 60 seconds. Confirm again in Windows.</p>
          <div className="bar">
            <button
              disabled={busy}
              onClick={() =>
                submit("approve", { action: "confirm", value: pending.review })
              }
            >
              Approve
            </button>
            <button
              disabled={busy}
              onClick={() =>
                submit("cancel", { action: "cancel", value: pending.review })
              }
            >
              Cancel
            </button>
          </div>
        </>
      ) : (
        <>
          <button onClick={refresh} disabled={busy}>
            Refresh windows
          </button>
          {data?.enabled ? (
            <form
              onSubmit={(e) => {
                e.preventDefault();
                submit(
                  "review",
                  Object.fromEntries(new FormData(e.currentTarget)),
                );
              }}
            >
              <fieldset disabled={busy}>
                <label>
                  Action
                  <select
                    name="action"
                    value={action}
                    onChange={(e) => {
                      choose(e.target.value);
                      say("");
                    }}
                  >
                    {[
                      "open app",
                      "desktop pilot",
                      "browser pilot",
                      "volume",
                      "brightness",
                      "create folder",
                      "list folder",
                      "open website",
                      "open folder",
                      "copy",
                      "move",
                      "focus",
                      "move pointer",
                      "click",
                      "scroll",
                      "key",
                      "type",
                    ].map((a) => (
                      <option key={a}>{a}</option>
                    ))}
                  </select>
                </label>
                <div key={action}>
                  {target && (
                    <label>
                      Window
                      <select required name="hwnd" defaultValue="">
                        <option value="" disabled>
                          Choose window
                        </option>
                        {data.windows.map(([id, pid, title]) => (
                          <option value={id} key={id}>
                            {title} · {pid}
                          </option>
                        ))}
                      </select>
                    </label>
                  )}
                  {options ? (
                    <label>
                      Selection
                      <select name="value">
                        {options.map((v) => (
                          <option key={v}>{v}</option>
                        ))}
                      </select>
                    </label>
                  ) : (
                    (!target ||
                      action === "type" ||
                      action === "desktop pilot") && (
                      <label>
                        {action === "type"
                          ? "Text for Notepad"
                          : action === "desktop pilot"
                            ? "Steps · focus | move 20 30 | click 20 30 | key Tab | type Hello"
                            : action === "browser pilot"
                              ? "HTTPS URL | link About | find Contact | down"
                              : action === "volume"
                                ? "Volume 0–100"
                                : action === "brightness"
                                  ? "Brightness 5–100"
                                  : action === "open website"
                                    ? "HTTPS address"
                                    : "Source"}
                        <input
                          name="value"
                          required
                          placeholder={file ? "Documents/file.txt" : ""}
                        />
                      </label>
                    )
                  )}
                  {action.endsWith("pilot") && (
                    <label>
                      Optional local Ollama model · use the field above as a
                      goal
                      <input
                        name="destination"
                        placeholder="Blank for manual steps"
                      />
                    </label>
                  )}
                  {file && (
                    <label>
                      Destination
                      <input
                        name="destination"
                        required
                        placeholder="Desktop/copy.txt"
                      />
                    </label>
                  )}
                  {pointer && (
                    <>
                      <p>Coordinates relative to the window’s client area.</p>
                      {["x", "y"].map((k) => (
                        <label key={k}>
                          {k.toUpperCase()}
                          <input
                            name={k}
                            type="number"
                            min={0}
                            max={32767}
                            required
                          />
                        </label>
                      ))}
                    </>
                  )}
                  {target ? (
                    <p>
                      Input cannot be undone. Hold Escape to interrupt typing.
                    </p>
                  ) : (
                    (file || action === "open folder") && (
                      <p>
                        Use Desktop, Documents or Downloads relative to your
                        home folder.
                      </p>
                    )
                  )}
                  <button className="new">Review action</button>
                </div>
              </fieldset>
            </form>
          ) : (
            <p>
              Windows only. Set MIA_DESKTOP=1 before starting the local backend
              to enable reviewed actions.
            </p>
          )}
        </>
      )}
    </>
  );
}
