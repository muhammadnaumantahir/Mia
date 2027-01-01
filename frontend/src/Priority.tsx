import React, { useEffect, useState } from "react";
export async function priority(op: string, data: object = {}) {
  const r = await fetch("/api/priority", {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-Mia-Studio": "1" },
    body: JSON.stringify({ op, ...data }),
  });
  const body = await r.json();
  if (!r.ok)
    throw Error(
      typeof body.detail === "string"
        ? body.detail
        : "Check the model and task inputs.",
    );
  return body;
}
type Review = {
  source: string;
  digest: string;
  checks: Record<string, boolean>;
  kind: string;
};
type State = {
  current?: string;
  rollback?: number;
  enabled: boolean;
  head: number;
  history: { id: number; kind: string; model: string; created: string }[];
};
export function Priority() {
  const [state, set] = useState<State>(),
    [pending, review] = useState<Review>(),
    [model, pick] = useState(""),
    [busy, wait] = useState(false),
    [error, warn] = useState("");
  async function run(op: string) {
    wait(true);
    warn("");
    try {
      const result =
        op === "status"
          ? null
          : await priority(op, {
              head: state?.head,
              digest: pending?.digest,
              model: model || "base",
            });
      const data = await priority("status");
      set(data);
      review(data.pending ?? (result?.kind === "failed" ? result : undefined));
    } catch (e) {
      warn(e instanceof Error ? e.message : "Backend unavailable.");
    } finally {
      wait(false);
    }
  }
  useEffect(() => {
    void run("status");
  }, []);
  return (
    <>
      <h2>Task priority</h2>
      <p>
        Classify tasks by deadline and completion. Local Ollama gets rules and
        classifier code only. Failed checks trigger one repair attempt.
      </p>
      <fieldset disabled={busy}>
        {state?.current && (
          <details>
            <summary>Active classifier</summary>
            <pre>{state.current}</pre>
          </details>
        )}
        {state?.enabled && pending?.kind !== "proposed" && (
          <>
            <button onClick={() => run("improve")}>Try simpler code</button>
            {state.rollback && (
              <button
                onClick={() => {
                  if (
                    confirm("Restore approved revision " + state.rollback + "?")
                  )
                    run("rollback");
                }}
              >
                Restore revision {state.rollback}
              </button>
            )}
          </>
        )}
        {state?.enabled ? (
          <button
            onClick={() => {
              if (confirm("Remove the active classifier?")) run("disable");
            }}
          >
            Disable priority
          </button>
        ) : (
          pending?.kind !== "proposed" && (
            <>
              <label>
                Ollama coding model
                <input
                  value={model}
                  onChange={(e) => pick(e.target.value.trim())}
                />
              </label>
              <button
                disabled={!state || !model}
                onClick={() => run("generate")}
              >
                Generate candidate
              </button>
            </>
          )
        )}
        {pending && (
          <>
            <pre>{pending.source}</pre>
            {Object.entries(pending.checks).map(([k, v]) => (
              <div key={k}>
                {v ? "Passed" : "Failed"} · {k}
              </div>
            ))}
            {pending.kind === "proposed" && (
              <div className="bar">
                <button onClick={() => run("approve")}>
                  Activate reviewed code
                </button>
                <button onClick={() => run("reject")}>Reject</button>
              </div>
            )}
          </>
        )}
        <button onClick={() => run("status")}>Refresh status</button>
      </fieldset>
      <p role="status">{busy ? "Checking…" : error}</p>
      {state?.history.map((e) => (
        <p key={e.id}>
          {e.created} UTC · {e.model} · {e.kind}
        </p>
      ))}
    </>
  );
}
