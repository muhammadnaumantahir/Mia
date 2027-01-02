import React, { useRef, useState } from "react";
import { plan, type Item } from "./sps/evolution/handoff";
import { useSaved } from "./Panels";

type Step = { op: string; arg?: string };
type Source = "Notes" | "Tasks" | "Manual";
type Flow = {
  name: string;
  steps: Step[];
  source: Source;
  enabled: boolean;
  id: string;
};
type Result = { output: string; trace: { op: string; rows: number }[] };
type Save = React.Dispatch<React.SetStateAction<Item[]>>;
async function request(action: string, data: object) {
  const response = await fetch("/api/workflows/" + action, {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-Mia-Studio": "1" },
    body: JSON.stringify(data),
    signal: AbortSignal.timeout(action === "run" ? 15000 : 190000),
  });
  const result = await response.json();
  if (!response.ok)
    throw Error(
      typeof result.detail === "string"
        ? result.detail
        : "Check steps and input limits.",
    );
  return result;
}
const run = (steps: Step[], text: string): Promise<Result> =>
  request("run", { steps, text });
export function useWorkflows(tasks: Save, notes: Save) {
  const [flows, set] = useSaved<Flow[]>("workflows", []);
  const [log, record] = useSaved<string[]>("workflowLog", []);
  const current = useRef(flows);
  current.current = flows;
  const queue = useRef(Promise.resolve());
  function trigger(source: Source, text: string) {
    for (const f of flows.filter((x) => x.enabled && x.source === source)) {
      queue.current = queue.current.then(async () => {
        const active = () =>
          current.current.some((x) => x.id === f.id && x.enabled);
        if (!active()) return;
        let status = "Finished";
        try {
          const { output } = await run(f.steps, text);
          if (!active()) return;
          const target = source === "Notes" ? "Tasks" : "Notes";
          if (output.trim()) {
            const titles = plan(output, target, []);
            const save = target === "Tasks" ? tasks : notes;
            const batch = titles.map((title) => ({
              title,
              id: crypto.randomUUID(),
              done: false,
            }));
            save((old) => {
              const seen = new Set(
                old.filter((i) => !i.done).map((i) => i.title.trim()),
              );
              return [...batch.filter((i) => !seen.has(i.title)), ...old];
            });
          } else status = "No matches";
        } catch (e) {
          status = e instanceof Error ? e.message : "Run failed";
        }
        record((old) =>
          [
            new Date().toLocaleString() + " · " + f.name + " · " + status,
            ...old,
          ].slice(0, 20),
        );
      });
    }
  }
  return { flows, set, trigger, log };
}
export type Engine = ReturnType<typeof useWorkflows>;
export function Workflows({ engine }: { engine: Engine }) {
  const { flows, set, log } = engine;
  const [name, title] = useState(""),
    [source, choose] = useState<Source>("Manual"),
    [sample, input] = useState(""),
    [goal, describe] = useState(""),
    [model, pick] = useState("");
  const [steps, edit] = useState<Step[]>([
    { op: "lines" },
    { op: "trim" },
    { op: "unique" },
  ]);
  const [trial, show] = useState<Result>(),
    [busy, wait] = useState(false),
    [message, warn] = useState("");
  const target = source === "Notes" ? "Tasks" : "Notes";
  async function test(generate: boolean) {
    wait(true);
    warn("");
    show(undefined);
    try {
      if (generate) edit((await request("create", { model, goal })).steps);
      else {
        const result = await run(steps, sample);
        if (source !== "Manual") plan(result.output, target, []);
        show(result);
      }
    } catch (e) {
      warn(e instanceof Error ? e.message : "Check backend.");
    } finally {
      wait(false);
    }
  }
  function save() {
    if (!trial || !name.trim()) return;
    if (flows.some((f) => f.name.toLowerCase() === name.trim().toLowerCase()))
      return warn("Use a new name for this version.");
    const flow = {
      name: name.trim(),
      id: crypto.randomUUID(),
      source,
      steps,
      enabled: source !== "Manual",
    };
    set([flow, ...flows]);
    warn("Saved " + flow.name);
    show(undefined);
    title("");
  }
  return (
    <>
      <h2>Workflows</h2>
      <fieldset disabled={busy}>
        {flows.map((f) => (
          <div key={f.id}>
            <b>{f.name}</b> · {f.source}
            <button
              onClick={() => {
                edit(f.steps);
                choose(f.source);
                title(f.name);
                show(undefined);
                warn("");
              }}
            >
              Load
            </button>
            <button
              disabled={steps.length + f.steps.length > 16}
              onClick={() => {
                edit([...steps, ...f.steps]);
                show(undefined);
              }}
            >
              Append steps
            </button>
            {f.source !== "Manual" && (
              <button
                onClick={() =>
                  set(
                    flows.map((x) =>
                      x === f ? { ...x, enabled: !x.enabled } : x,
                    ),
                  )
                }
              >
                {f.enabled ? "Pause" : "Enable"}
              </button>
            )}
            <button
              onClick={() => {
                if (confirm("Delete " + f.name + "?"))
                  set(flows.filter((x) => x !== f));
              }}
            >
              Delete
            </button>
          </div>
        ))}
        <details>
          <summary>Generate from a goal</summary>
          <p>Only the goal goes to Ollama.</p>
          <label>
            Local model
            <input value={model} onChange={(e) => pick(e.target.value)} />
          </label>
          <label>
            Goal
            <textarea
              value={goal}
              maxLength={1000}
              onChange={(e) => describe(e.target.value)}
            />
          </label>
          <button
            disabled={!goal.trim() || !model.trim()}
            onClick={() => test(true)}
          >
            Generate steps
          </button>
        </details>
        <label>
          Workflow name
          <input
            maxLength={60}
            value={name}
            onChange={(e) => title(e.target.value)}
          />
        </label>
        <label>
          Start
          <select
            value={source}
            onChange={(e) => {
              choose(e.target.value as Source);
              show(undefined);
            }}
          >
            <option value="Manual">Manual</option>
            <option value="Notes">New note → create tasks</option>
            <option value="Tasks">New task → save note</option>
          </select>
        </label>
        {source !== "Manual" && (
          <p>
            Runs on every new manually added entry while Mia is open. Writes to{" "}
            {target} without another prompt. Skips duplicates.
          </p>
        )}
        {steps.map((s, i) => (
          <div className="row" key={i}>
            <select
              aria-label={"Step " + (i + 1)}
              value={s.op}
              onChange={(e) => {
                edit(
                  steps.map((x, j) => (j === i ? { op: e.target.value } : x)),
                );
                show(undefined);
              }}
            >
              {"lines trim unique sort lower upper contains prefix suffix split join field sum count chunks take"
                .split(" ")
                .map((op) => (
                  <option key={op}>{op}</option>
                ))}
            </select>
            {[
              "contains",
              "prefix",
              "suffix",
              "split",
              "join",
              "field",
              "chunks",
              "take",
            ].includes(s.op) && (
              <input
                aria-label={"Argument " + (i + 1)}
                placeholder={
                  ["chunks", "take"].includes(s.op) ? "1–500" : "Argument"
                }
                maxLength={200}
                value={s.arg || ""}
                onChange={(e) => {
                  edit(
                    steps.map((x, j) =>
                      j === i ? { ...x, arg: e.target.value } : x,
                    ),
                  );
                  show(undefined);
                }}
              />
            )}
            <button
              disabled={steps.length === 1}
              onClick={() => {
                edit(steps.filter((_, j) => i !== j));
                show(undefined);
              }}
            >
              Remove
            </button>
          </div>
        ))}
        <button
          disabled={steps.length >= 16}
          onClick={() => {
            edit([...steps, { op: "trim" }]);
            show(undefined);
          }}
        >
          Add step
        </button>
        <label>
          Test input
          <textarea
            maxLength={16000}
            value={sample}
            onChange={(e) => {
              input(e.target.value);
              show(undefined);
            }}
          />
        </label>
        <button disabled={!sample} onClick={() => test(false)}>
          Run preview
        </button>
        {trial && (
          <>
            <p>
              {trial.trace.map((t) => t.op + " (" + t.rows + ")").join(" → ")}
            </p>
            <pre>{trial.output}</pre>
            <button disabled={!name.trim()} onClick={save}>
              {source === "Manual" ? "Save capability" : "Approve and enable"}
            </button>
          </>
        )}
      </fieldset>
      <p role="status">{busy ? "Working…" : message}</p>
      {log.map((line, i) => (
        <p key={i}>{line}</p>
      ))}
    </>
  );
}
