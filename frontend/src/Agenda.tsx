import { priority } from "./Priority";
import React, { useState, useEffect } from "react";
import { Trash2 } from "lucide-react";
import { Handoff, type Board } from "./Handoff";
import type { Item as Task } from "./sps/evolution/handoff";
export function Agenda({ visible, board }: { visible: boolean; board: Board }) {
  const [classification, classify] = useState<{
    list: Task[];
    labels: string[];
  }>();
  const { Tasks: tasks, saveTasks: save } = board;
  const [title, type] = useState(""),
    [due, date] = useState(""),
    [now, set] = useState(Date.now()),
    [error, warn] = useState("");
  useEffect(() => {
    if (tasks.some((t) => !t.id))
      save(tasks.map((t) => ({ ...t, id: t.id || crypto.randomUUID() })));
  }, []);
  useEffect(() => {
    const timer = setInterval(() => set(Date.now()), 5000);
    return () => clearInterval(timer);
  }, []);
  function update(i: number, values: Partial<Task>) {
    save(tasks.map((t, j) => (i === j ? { ...t, ...values } : t)));
  }
  useEffect(() => {
    classify(undefined);
  }, [visible]);
  const alarm = tasks.findIndex(
    (t) =>
      !t.done && !t.silent && t.due && now >= (t.until ?? Date.parse(t.due)),
  );
  async function exportTask(task: Task, kind: string, address = "", body = "") {
    warn("");
    try {
      const r = await fetch("/api/handoff", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          title: task.title,
          due: task.due,
          kind,
          address,
          body,
        }),
      });
      const result = await r.json();
      if (!r.ok)
        return warn(
          typeof result.detail === "string"
            ? result.detail
            : "Check task details.",
        );
      if (kind === "mail") {
        if (result.link.startsWith("mailto:"))
          window.location.href = result.link;
        return;
      }
      const a = document.createElement("a");
      a.href = URL.createObjectURL(
        new Blob([result.ics], { type: "text/calendar" }),
      );
      a.download = "Mia-event.ics";
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    } catch {
      warn("Start Mia’s backend and try again.");
    }
  }
  return (
    <>
      {alarm >= 0 && (
        <div className="row" role="alert">
          <span>Due · {tasks[alarm].title}</span>
          <button onClick={() => update(alarm, { until: Date.now() + 600000 })}>
            Snooze 10 min
          </button>
          <button onClick={() => update(alarm, { silent: true })}>
            Dismiss
          </button>
        </div>
      )}
      {visible && (
        <article>
          <h2>Tasks</h2>
          {tasks.length > 0 && (
            <button
              onClick={async () => {
                warn("");
                try {
                  const data = await priority("classify", {
                    rows: tasks.map(({ due, done }) => ({
                      due: due || "",
                      done,
                    })),
                  });
                  classify({ list: tasks, labels: data.labels });
                } catch (e) {
                  classify(undefined);
                  warn(
                    e instanceof Error ? e.message : "Priority unavailable.",
                  );
                }
              }}
            >
              Check priority
            </button>
          )}
          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (!title.trim()) return;
              save([
                {
                  id: crypto.randomUUID(),
                  title: title.trim(),
                  done: false,
                  due,
                },
                ...tasks,
              ]);
              board.trigger("Tasks", title.trim());
              type("");
              date("");
              set(Date.now());
            }}
          >
            <div className="bar">
              <input
                required
                maxLength={500}
                aria-label="Tasks"
                placeholder="Add a task"
                value={title}
                onChange={(e) => type(e.target.value)}
              />
              <button disabled={!title.trim()}>Add</button>
            </div>
            <label>
              Reminder
              <input
                aria-label="New reminder"
                type="datetime-local"
                value={due}
                onChange={(e) => date(e.target.value)}
              />
            </label>
          </form>
          <p>Reminders appear while Mia is open.</p>
          {error && <p role="alert">{error}</p>}
          {tasks.map((t, i) => (
            <div key={t.id || i}>
              <div className="row">
                <input
                  aria-label="Complete task"
                  type="checkbox"
                  checked={t.done}
                  onChange={() => update(i, { done: !t.done })}
                />
                <span style={{ textDecoration: t.done ? "line-through" : "" }}>
                  {classification?.list === tasks && (
                    <b>{classification.labels[i]}</b>
                  )}
                  {t.title}
                  {t.due && <p>{new Date(t.due).toLocaleString()}</p>}
                </span>
                <button
                  aria-label="Remove"
                  onClick={() => save(tasks.filter((_, j) => i !== j))}
                >
                  <Trash2 />
                </button>
              </div>
              <details>
                <summary>Edit or share</summary>
                <Handoff board={board} text={t.title} to="Notes" />
                <label>
                  Title
                  <input
                    maxLength={500}
                    value={t.title}
                    onChange={(e) => update(i, { title: e.target.value })}
                  />
                </label>
                <label>
                  Due
                  <input
                    type="datetime-local"
                    value={t.due ?? ""}
                    onChange={(e) =>
                      update(i, {
                        due: e.target.value,
                        silent: false,
                        until: undefined,
                      })
                    }
                  />
                </label>
                {t.due && (
                  <button onClick={() => exportTask(t, "calendar")}>
                    Download calendar event · 30 min
                  </button>
                )}
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    const values = new FormData(e.currentTarget);
                    void exportTask(
                      t,
                      "mail",
                      String(values.get("recipient")),
                      String(values.get("message")),
                    );
                  }}
                >
                  <label>
                    Recipient
                    <input name="recipient" type="email" required />
                  </label>
                  <textarea
                    aria-label="Message"
                    name="message"
                    maxLength={1500}
                  />
                  <button>Open email draft</button>
                </form>
              </details>
            </div>
          ))}
        </article>
      )}
    </>
  );
}
