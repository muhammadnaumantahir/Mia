import React, { useState } from "react";
import { compose, run, type Example } from "./sps/evolution/composition";
import { operations } from "./sps/evolution/text";
type Skill = { name: string; versions: string[][] };
const key = "mia.compositions";
function load(): Skill[] {
  const skills: Skill[] = JSON.parse(localStorage.getItem(key) ?? "[]");
  if (
    !Array.isArray(skills) ||
    skills.some(
      (s) =>
        typeof s.name !== "string" ||
        !Array.isArray(s.versions) ||
        !s.versions.length,
    )
  )
    throw Error("Invalid skills");
  for (const skill of skills)
    for (const steps of skill.versions) {
      if (!Array.isArray(steps)) throw Error("Invalid steps");
      run(operations, steps, "");
    }
  return skills;
}
function blank() {
  return { input: "", expected: "" };
}
export function Composer({ input }: { input: string }) {
  const [skills, set] = useState<Skill[] | null>(() => {
    try {
      return load();
    } catch {
      return null;
    }
  });
  const [id, select] = useState(-1),
    [name, rename] = useState(""),
    [examples, edit] = useState<Example[]>([blank(), blank()]),
    [candidate, review] = useState<string[]>(),
    [error, warn] = useState("");
  if (!skills)
    return (
      <p role="alert">
        Saved skills could not be read. Built-in operations still work.
      </p>
    );
  const saved = skills[id];
  const current = saved?.versions[0];
  function reset(next: number) {
    select(next);
    rename("");
    edit([blank(), blank()]);
    review(undefined);
    warn("");
  }
  function save(next: Skill[], index: number) {
    try {
      if (JSON.stringify(load()) !== JSON.stringify(skills))
        throw Error("Skills changed in another tab. Reopen Text skills.");
      localStorage.setItem(key, JSON.stringify(next));
      set(next);
      reset(index);
    } catch (e) {
      warn(e instanceof Error ? e.message : "Could not save.");
    }
  }
  function propose() {
    try {
      warn("");
      if (
        !saved &&
        (!name.trim() ||
          skills?.some(
            (s) => s.name.toLowerCase() === name.trim().toLowerCase(),
          ))
      )
        throw Error("Choose a unique skill name.");
      const steps = compose(operations, examples);
      if (current && JSON.stringify(steps) === JSON.stringify(current))
        throw Error("The current steps already match these examples.");
      review(steps);
    } catch (e) {
      review(undefined);
      warn(e instanceof Error ? e.message : "Check examples.");
    }
  }
  function preview(steps: string[], value: string) {
    try {
      return run(operations, steps, value);
    } catch {
      return "Try shorter text.";
    }
  }
  return (
    <details>
      <summary>Custom skills</summary>
      <label>
        Saved skill
        <select value={id} onChange={(e) => reset(Number(e.target.value))}>
          <option value={-1}>Create new</option>
          {skills.map((s, i) => (
            <option key={i} value={i}>
              {s.name}
            </option>
          ))}
        </select>
      </label>
      {current ? (
        <>
          <p>{current.join(" → ")}</p>
          <output aria-label="Custom result">{preview(current, input)}</output>
          {saved.versions.length > 1 && (
            <button
              onClick={() => {
                if (confirm("Restore " + saved.versions[1].join(" → ") + "?"))
                  save(
                    skills.map((s, i) =>
                      i === id ? { ...s, versions: s.versions.slice(1) } : s,
                    ),
                    id,
                  );
              }}
            >
              Undo revision
            </button>
          )}
          <button
            onClick={() => {
              if (confirm("Delete " + saved.name + " and its revisions?"))
                save(
                  skills.filter((_, i) => i !== id),
                  -1,
                );
            }}
          >
            Delete skill
          </button>
        </>
      ) : (
        <label>
          Skill name
          <input
            value={name}
            maxLength={48}
            onChange={(e) => {
              rename(e.target.value);
              review(undefined);
            }}
          />
        </label>
      )}
      <details open={!current} key={id}>
        <summary>
          {current ? "Improve with examples" : "Teach by example"}
        </summary>
        <p>
          Try Hello World → HELLO-WORLD and Mia Core → MIA-CORE. Only the name
          and steps are saved on this device.
        </p>
        <p>{Object.keys(operations).join(" · ")}</p>
        {examples.map((pair, i) => (
          <div key={i} className="row">
            {(["input", "expected"] as const).map((k) => (
              <label key={k}>
                {k === "input" ? "Example" : "Expected"} {i + 1}
                <textarea
                  rows={2}
                  maxLength={256}
                  value={pair[k]}
                  onChange={(e) => {
                    edit(
                      examples.map((p, j) =>
                        i === j ? { ...p, [k]: e.target.value } : p,
                      ),
                    );
                    review(undefined);
                    warn("");
                  }}
                />
              </label>
            ))}
          </div>
        ))}
        {examples.length < 5 && (
          <button
            onClick={() => {
              edit([...examples, blank()]);
              review(undefined);
            }}
          >
            Add example
          </button>
        )}
        {examples.length > 2 && (
          <button
            onClick={() => {
              edit(examples.slice(0, -1));
              review(undefined);
            }}
          >
            Remove last
          </button>
        )}
        <button onClick={propose}>Find steps</button>
        {candidate && (
          <>
            <p>{candidate.join(" → ")}</p>
            {examples.map((e, i) => (
              <pre key={i}>
                {current && "Before · " + preview(current, e.input) + "\n"}After
                · {preview(candidate, e.input)}
              </pre>
            ))}
            {input && (
              <output aria-label="Trial result">
                {preview(candidate, input)}
              </output>
            )}
            <button
              onClick={() =>
                save(
                  saved
                    ? skills.map((s, i) =>
                        i === id
                          ? {
                              ...s,
                              versions: [candidate, ...s.versions].slice(0, 10),
                            }
                          : s,
                      )
                    : [...skills, { name: name.trim(), versions: [candidate] }],
                  saved ? id : skills.length,
                )
              }
            >
              Approve skill
            </button>
            <button onClick={() => review(undefined)}>Discard steps</button>
          </>
        )}
      </details>
      <p role="status">{error}</p>
    </details>
  );
}
