import React, { useState, useRef } from "react";
import { useSaved } from "./Panels";

export function Vision() {
  const [image, set] = useState(""),
    [pdf, doc] = useState(""),
    [page, go] = useState(1),
    [pages, count] = useState(0);
  const [model, pick] = useSaved("visionModel", ""),
    [question, type] = useState("Describe this image.");
  const [busy, wait] = useState(false),
    [answer, show] = useState(""),
    [error, warn] = useState("");
  const picture = useRef<HTMLImageElement>(null),
    start = useRef<number[]>([]);
  function draw(
    source: CanvasImageSource,
    x: number,
    y: number,
    w: number,
    h: number,
  ) {
    const c = document.createElement("canvas"),
      scale = Math.min(1, 1800 / Math.max(w, h));
    c.width = Math.max(1, Math.round(w * scale));
    c.height = Math.max(1, Math.round(h * scale));
    c.getContext("2d")!.drawImage(source, x, y, w, h, 0, 0, c.width, c.height);
    set(c.toDataURL("image/jpeg", 0.91));
    show("");
  }
  async function run(work: () => Promise<void>) {
    wait(true);
    warn("");
    show("");
    try {
      await work();
    } catch (e) {
      warn(e instanceof Error ? e.message : "Preview unavailable");
    } finally {
      wait(false);
    }
  }
  async function post(endpoint: string, data: object) {
    const r = await fetch("/api/" + endpoint, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });
    const body = await r.json();
    if (!r.ok)
      throw Error(
        typeof body.detail === "string"
          ? body.detail
          : "Check the selected file and model.",
      );
    return body;
  }
  async function render(data: string, n: number) {
    const r = await post("page", { data, page: n });
    doc(data);
    set(r.image);
    go(n);
    count(r.pages);
  }
  async function capture() {
    const stream = await navigator.mediaDevices.getDisplayMedia({
      video: true,
      audio: false,
    });
    try {
      const v = document.createElement("video");
      v.srcObject = stream;
      v.muted = true;
      await v.play();
      draw(v, 0, 0, v.videoWidth, v.videoHeight);
      doc("");
    } finally {
      stream.getTracks().forEach((t) => t.stop());
    }
  }
  return (
    <>
      <h2>Vision</h2>
      <p>Preview locally. Drag across the image to crop before analysis.</p>
      <fieldset disabled={busy}>
        <input
          type="file"
          aria-label="Choose image or PDF"
          accept=".jpg,.jpeg,.png,.pdf"
          onChange={(e) => {
            const f = e.target.files?.[0];
            e.target.value = "";
            if (f)
              void run(async () => {
                set("");
                doc("");
                if (f.size > 8000000) throw Error("File exceeds 8 MB.");
                if (/\.pdf$/i.test(f.name)) {
                  const data = await new Promise<string>((resolve, reject) => {
                    const reader = new FileReader();
                    reader.onload = () =>
                      resolve(String(reader.result).split(",")[1]);
                    reader.onerror = reject;
                    reader.readAsDataURL(f);
                  });
                  await render(data, 1);
                } else {
                  const bitmap = await createImageBitmap(f);
                  try {
                    draw(bitmap, 0, 0, bitmap.width, bitmap.height);
                  } finally {
                    bitmap.close();
                  }
                }
              });
          }}
        />
        <button onClick={() => run(capture)}>Capture screen</button>
        {pdf && (
          <div className="bar">
            <button
              disabled={page <= 1}
              onClick={() => run(() => render(pdf, page - 1))}
            >
              Previous
            </button>
            {page} / {pages}
            <button
              disabled={page >= pages}
              onClick={() => run(() => render(pdf, page + 1))}
            >
              Next
            </button>
          </div>
        )}
        {image && (
          <>
            <img
              ref={picture}
              alt="Analysis preview"
              style={{ touchAction: "none", cursor: "crosshair" }}
              draggable={false}
              src={image}
              onPointerDown={(e) => {
                if (busy) return;
                e.currentTarget.setPointerCapture(e.pointerId);
                start.current = [e.clientX, e.clientY];
              }}
              onPointerUp={(e) => {
                const el = picture.current;
                if (!el || !start.current.length || busy) return;
                const [x, y] = start.current;
                start.current = [];
                const r = el.getBoundingClientRect(),
                  sx = el.naturalWidth / r.width,
                  sy = el.naturalHeight / r.height;
                const a = Math.max(r.left, Math.min(x, e.clientX)),
                  b = Math.max(r.top, Math.min(y, e.clientY)),
                  w = Math.min(r.right, Math.max(x, e.clientX)) - a,
                  h = Math.min(r.bottom, Math.max(y, e.clientY)) - b;
                if (w > 8 && h > 8)
                  draw(el, (a - r.left) * sx, (b - r.top) * sy, w * sx, h * sy);
              }}
            />
            <button
              onClick={() => {
                set("");
                doc("");
                show("");
                warn("");
              }}
            >
              Clear preview
            </button>
            <label>
              Ollama vision model
              <input
                value={model}
                onChange={(e) => pick(e.target.value.trim())}
              />
            </label>
            <textarea
              aria-label="Question about image"
              maxLength={1000}
              value={question}
              onChange={(e) => type(e.target.value)}
            />
            <button
              disabled={!model || !question.trim()}
              onClick={() =>
                run(async () =>
                  show(
                    (await post("vision", { image, model, question })).answer,
                  ),
                )
              }
            >
              Analyze locally
            </button>
          </>
        )}
      </fieldset>
      <p role="status">{busy ? "Working…" : error || answer}</p>
    </>
  );
}
