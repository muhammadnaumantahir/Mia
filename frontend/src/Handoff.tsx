import React, { useState } from "react";
import { load } from "./sps/evolution/saved";
import { run } from "./sps/evolution/composition";
import { operations } from "./sps/evolution/text";
import { plan, type Item, type Target } from "./sps/evolution/handoff";

export type Board = {
  trigger: (source: "Tasks" | "Notes", text: string) => void;
  Tasks: Item[];
  Notes: Item[];
  saveTasks: (items: Item[]) => void;
  saveNotes: (items: Item[]) => void;
  review: (text: string) => void;
};
function choices() {
  try {
    return load();
  } catch {
    return null;
  }
}
function Preview({
  text,
  board,
  to,
}: {
  text: string;
  board: Board;
  to: "Tasks" | "Notes";
}) {
  const [skills] = useState(choices);
  const [index, pick] = useState(-1);
  const [target, set] = useState<Target>(to);
  const [message, status] = useState("");
  const skill = skills?.[index];
  const steps = skill?.versions[0];
  let lines: string[] = [];
  let error = "";
  try {
    const result = steps ? run(operations, steps, text) : text;
    lines = plan(result, target, target === "Draft" ? [] : board[target]);
  } catch (e) {
    error = e instanceof Error ? e.message : "Cannot prepare transfer.";
  }
  function apply() {
    try {
      if (
        skill &&
        !load().some(
          (s) =>
            s.name === skill.name &&
            JSON.stringify(s.versions[0]) === JSON.stringify(steps),
        )
      )
        throw Error("Skill changed. Reopen this preview.");
      if (target === "Draft") {
        board.review(lines[0]);
        return;
      }
      if (
        JSON.stringify(
          JSON.parse(localStorage.getItem("mia." + target) ?? "[]"),
        ) !== JSON.stringify(board[target])
      )
        throw Error(
          "Destination changed in another tab. Reload before saving.",
        );
      const save = target === "Tasks" ? board.saveTasks : board.saveNotes;
      save([
        ...lines.map((title) => ({
          id: crypto.randomUUID(),
          title,
          done: false,
        })),
        ...board[target],
      ]);
      status("Saved to " + target + ".");
    } catch (e) {
      status(e instanceof Error ? e.message : "Unable to save.");
    }
  }
  return (
    <>
      <label>
        Destination
        <select
          value={target}
          onChange={(e) => {
            set(e.target.value as Target);
            status("");
          }}
        >
          <option value={to}>{to}</option>
          <option value="Draft">Chat draft</option>
        </select>
      </label>
      {skills === null ? (
        <p>Custom skills unavailable.</p>
      ) : (
        skills.length > 0 && (
          <label>
            Apply skill
            <select
              value={index}
              onChange={(e) => {
                pick(Number(e.target.value));
                status("");
              }}
            >
              <option value={-1}>Original text</option>
              {skills.map((s, i) => (
                <option value={i} key={i}>
                  {s.name}
                </option>
              ))}
            </select>
          </label>
        )
      )}
      {steps && <p>{steps.join(" → ")}</p>}
      {target === "Tasks" && (
        <p>One task per line. Skips duplicates and open tasks.</p>
      )}
      {lines.length > 0 && (
        <>
          <ol aria-label="Transfer preview">
            {lines.map((s, i) => (
              <li
                key={i}
                style={{ whiteSpace: "pre-wrap", overflowWrap: "anywhere" }}
              >
                {s}
              </li>
            ))}
          </ol>
          <button onClick={apply}>
            {target === "Draft"
              ? "Add to draft"
              : target === "Notes"
                ? "Save note"
                : "Create tasks"}{" "}
          </button>
        </>
      )}
      <p role="status">{message || error}</p>
    </>
  );
}
export function Handoff(props: {
  text: string;
  board: Board;
  to: "Tasks" | "Notes";
}) {
  const [open, show] = useState(false);
  return (
    <details onToggle={(e) => show(e.currentTarget.open)}>
      <summary>Use text</summary>
      {open && <Preview key={props.text} {...props} />}
    </details>
  );
}
