import React, { useState } from "react";

type Result = {
  candidate: string;
  report: string;
  diff: string;
  valid: boolean;
};
type Handle = {
  getFile: () => Promise<File>;
  createWritable: () => Promise<FileSystemWritableFileStream>;
};
const picker = (
  window as Window & { showOpenFilePicker?: (o: object) => Promise<Handle[]> }
).showOpenFilePicker;
async function read(file: File) {
  if (!file.name.endsWith(".py") || file.size > 32000)
    throw Error("Choose a UTF-8 .py file up to 32 KB.");
  return new TextDecoder("utf-8", { fatal: true, ignoreBOM: true }).decode(
    await file.arrayBuffer(),
  );
}
export function Studio() {
  const [name, setName] = useState("example.py"),
    [base, setBase] = useState(""),
    [draft, edit] = useState(""),
    [patch, change] = useState("");
  const [handle, setHandle] = useState<Handle>(),
    [undo, remember] = useState<string>(),
    [result, review] = useState<Result>();
  const [status, say] = useState(""),
    [busy, wait] = useState(false),
    [repo, type] = useState(""),
    [view, choose] = useState("Code");
  async function run(fn: () => Promise<void>) {
    wait(true);
    say("");
    try {
      await fn();
    } catch (e) {
      say(e instanceof Error ? e.message : "Operation failed.");
    } finally {
      wait(false);
    }
  }
  async function request(op: string, source: string, change = "") {
    const r = await fetch("/api/studio", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-Mia-Studio": "1" },
      body: JSON.stringify({ op, source, change, name }),
    });
    const data = await r.json();
    if (!r.ok)
      throw Error(
        typeof data.detail === "string"
          ? data.detail
          : "Check the source and size limits.",
      );
    return data;
  }
  async function load(file: File, h?: Handle) {
    const text = await read(file);
    setHandle(h);
    setName(file.name);
    setBase(text);
    edit(text);
    change("");
    review(undefined);
    remember(undefined);
  }
  async function check(op: string) {
    review(undefined);
    if (op === "test") {
      if (
        !confirm(
          "Run the current editor contents in local Docker? Use only trusted tests.",
        )
      )
        return;
      const data = await request(op, draft);
      say("Container exit " + data.exit + "\n" + data.report);
      return;
    }
    const data = await request(
      op,
      op === "inspect" ? draft : base,
      op === "patch" ? patch : draft,
    );
    review(data);
  }
  async function save(text: string, revert = false) {
    if (
      !confirm(
        (revert
          ? "Restore previous contents of "
          : "Apply reviewed changes to ") +
          name +
          "?",
      )
    )
      return;
    if (handle) {
      const stream = await handle.createWritable();
      try {
        if ((await read(await handle.getFile())) !== base)
          throw Error("File changed. Reopen and review.");
        await stream.write(text);
        await stream.close();
      } catch (e) {
        await stream.abort().catch(() => {});
        throw e;
      }
    }
    remember(revert ? undefined : base);
    setBase(text);
    edit(text);
    review(undefined);
    change("");
    say(handle ? "File saved." : "Editor updated. Download a copy to keep it.");
  }
  function download() {
    const a = document.createElement("a");
    a.download = name;
    a.href = URL.createObjectURL(new Blob([base], { type: "text/plain" }));
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1500);
  }
  return (
    <>
      <h2>Developer</h2>
      <fieldset disabled={busy}>
        <p>
          Inspect Python locally. Updates apply to the editor unless you open a
          file for editing.
        </p>
        <input
          aria-label="Import Python copy"
          type="file"
          accept=".py"
          onChange={(e) => {
            const f = e.target.files?.[0];
            e.target.value = "";
            if (f) void run(() => load(f));
          }}
        />
        {picker && (
          <button
            onClick={() =>
              run(async () => {
                const [h] = await picker.call(window, { multiple: false });
                await load(await h.getFile(), h);
              })
            }
          >
            Open for editing
          </button>
        )}
        <p>
          {name} · {handle ? "File editing" : "Working copy"}
        </p>
        <textarea
          className="source"
          rows={9}
          aria-label="Python source"
          spellCheck={false}
          value={draft}
          onChange={(e) => {
            edit(e.target.value);
            review(undefined);
            say("");
          }}
        />
        <div className="bar" style={{ flexWrap: "wrap" }}>
          <button
            disabled={!draft.trim()}
            onClick={() => run(() => check("inspect"))}
          >
            Inspect source
          </button>
          <button
            disabled={!base || draft === base}
            onClick={() => run(() => check("edit"))}
          >
            Review edit
          </button>
          <button
            disabled={!draft.trim()}
            onClick={() => run(() => check("test"))}
          >
            Run unittest
          </button>
          {undo !== undefined && (
            <button onClick={() => run(() => save(undo, true))}>
              Undo update
            </button>
          )}
          {base && <button onClick={download}>Download saved copy</button>}
        </div>
        <details>
          <summary>Unified patch</summary>
          <textarea
            className="source"
            rows={6}
            aria-label="Unified diff"
            value={patch}
            onChange={(e) => {
              change(e.target.value);
              review(undefined);
              say("");
            }}
          />
          <button
            disabled={!patch || !base || base !== draft}
            onClick={() => run(() => check("patch"))}
          >
            Review patch
          </button>
        </details>
        {result && (
          <>
            <pre>{result.report}</pre>
            {result.diff && (
              <>
                <pre>{result.diff}</pre>
                <button
                  disabled={!result.valid}
                  onClick={() => run(() => save(result.candidate))}
                >
                  Apply reviewed changes
                </button>
              </>
            )}
          </>
        )}
        <details>
          <summary>GitHub</summary>
          <label>
            Repository
            <input
              placeholder="owner/repository"
              value={repo}
              onChange={(e) => type(e.target.value)}
            />
          </label>
          <label>
            View
            <select value={view} onChange={(e) => choose(e.target.value)}>
              {["Code", "Issues", "Pull requests", "Actions"].map((v) => (
                <option key={v}>{v}</option>
              ))}
            </select>
          </label>
          <button
            onClick={() =>
              run(async () => {
                const data = await request("github", repo, view);
                if (data.url.startsWith("https://github.com/"))
                  window.open(data.url, "_blank", "noopener,noreferrer");
              })
            }
          >
            Open GitHub
          </button>
        </details>
      </fieldset>
      {(busy || status) && (
        <pre role="status">{busy ? "Working…" : status}</pre>
      )}
    </>
  );
}
