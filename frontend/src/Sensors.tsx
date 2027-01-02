import React, { useEffect, useRef, useState } from "react";
export function Speaker() {
  const [clips, save] = useState<string[]>([]),
    [busy, wait] = useState(false),
    [info, set] = useState("");
  const session = useRef(0),
    mic = useRef<MediaStream | undefined>(undefined);
  useEffect(() => {
    void sync();
    return () => {
      session.current++;
      mic.current?.getTracks().forEach((t) => t.stop());
    };
  }, []);
  async function sync(data?: string[]) {
    wait(true);
    try {
      const r = await fetch(
        "/api/speaker",
        data
          ? {
              method: "POST",
              headers: {
                "Content-Type": "application/json",
                "X-Mia-Voice": "1",
              },
              body: JSON.stringify(data),
            }
          : {},
      );
      const s = await r.json();
      if (!r.ok) throw Error(s.detail);
      set(
        (s.enabled ? "Voice filter on" : "Voice filter off") +
          (s.model ? "" : " · WeSpeaker model missing"),
      );
      if (data) save([]);
    } catch (e) {
      set(e instanceof Error ? e.message : "Unavailable");
    } finally {
      wait(false);
    }
  }
  async function record() {
    const token = session.current;
    wait(true);
    set("Speak for four seconds…");
    let stream: MediaStream | undefined;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      if (token !== session.current) return;
      mic.current = stream;
      const recorder = new MediaRecorder(stream, { mimeType: "audio/webm" });
      const clip = await new Promise<Blob>((resolve, reject) => {
        recorder.ondataavailable = (e) => resolve(e.data);
        recorder.onerror = reject;
        recorder.start();
        setTimeout(() => {
          if (recorder.state === "recording") recorder.stop();
        }, 4000);
      });
      const value = await new Promise<string>((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve(String(reader.result).split(",")[1]);
        reader.onerror = reject;
        reader.readAsDataURL(clip);
      });
      save([...clips, value]);
      set("Sample recorded");
    } catch {
      set("Check microphone access.");
    } finally {
      stream?.getTracks().forEach((t) => t.stop());
      wait(false);
    }
  }
  return (
    <details>
      <summary>Voice identification</summary>
      <p>
        Three clips create a local voiceprint for hands-free mode. Short phrases
        may be ignored. This is not a security lock.
      </p>
      <fieldset disabled={busy}>
        {clips.length < 3 ? (
          <button onClick={record}>Record sample {clips.length + 1}</button>
        ) : (
          <button onClick={() => sync(clips)}>Save voiceprint</button>
        )}
        <button
          onClick={() => {
            if (confirm("Remove voice filtering and clear samples?")) sync([]);
          }}
        >
          Forget voice
        </button>
      </fieldset>
      <p>{info}</p>
    </details>
  );
}
export function Observe() {
  const video = useRef<HTMLVideoElement>(null),
    control = useRef<AbortController | null>(null);
  const [active, on] = useState(false),
    [model, pick] = useState(""),
    [info, set] = useState(""),
    [gesture, toggle] = useState(false);
  function stop() {
    control.current?.abort();
    control.current = null;
    on(false);
  }
  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      if (e.key === "Escape") stop();
    };
    window.addEventListener("keydown", key);
    return () => {
      window.removeEventListener("keydown", key);
      stop();
    };
  }, []);
  async function start(camera: boolean) {
    const c = new AbortController();
    control.current = c;
    on(true);
    set("Waiting for permission…");
    try {
      const stream = camera
        ? await navigator.mediaDevices.getUserMedia({ video: true })
        : await navigator.mediaDevices.getDisplayMedia({ video: true });
      const release = () => stream.getTracks().forEach((t) => t.stop());
      if (c.signal.aborted) {
        release();
        return;
      }
      c.signal.addEventListener("abort", release);
      stream.getVideoTracks()[0].onended = () => {
        if (!c.signal.aborted) stop();
      };
      const v = video.current!;
      v.srcObject = stream;
      await v.play();
      if (c.signal.aborted) return;
      set("Live");
      async function loop(hand: boolean) {
        try {
          while (!c.signal.aborted) {
            const canvas = document.createElement("canvas");
            canvas.width = Math.min(hand ? 400 : 1024, v.videoWidth);
            canvas.height = Math.round(
              (canvas.width * v.videoHeight) / v.videoWidth,
            );
            canvas
              .getContext("2d")!
              .drawImage(v, 0, 0, canvas.width, canvas.height);
            const r = await fetch(hand ? "/api/gesture" : "/api/vision", {
              method: "POST",
              signal: c.signal,
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({
                image: canvas.toDataURL("image/jpeg", 0.78),
                model: model || "gesture",
                question:
                  "Briefly describe the current scene and any readable text.",
              }),
            });
            const result = await r.json();
            if (c.signal.aborted) return;
            if (!r.ok) throw Error();
            if (hand && result.palm) {
              window.speechSynthesis?.cancel();
              set("Open palm detected · stopped");
              stop();
              return;
            }
            if (!hand) set(result.answer);
            await new Promise((done) => setTimeout(done, hand ? 450 : 5000));
          }
        } catch {
          if (!c.signal.aborted) {
            set(
              hand
                ? "Check MediaPipe gesture model."
                : "Check local vision model.",
            );
            stop();
          }
        }
      }
      if (camera && gesture) void loop(true);
      if (model) void loop(false);
    } catch {
      if (!c.signal.aborted) {
        set("Capture unavailable.");
        stop();
      }
    }
  }
  return (
    <details
      onToggle={(e) => {
        if (!e.currentTarget.open) stop();
      }}
    >
      <summary>Live observation</summary>
      <p>
        Optional local Ollama analysis every five seconds after each reply. Esc
        stops capture.
      </p>
      <fieldset disabled={active}>
        <label>
          Observation model
          <input value={model} onChange={(e) => pick(e.target.value.trim())} />
        </label>
        <label>
          <input
            type="checkbox"
            checked={gesture}
            onChange={(e) => toggle(e.target.checked)}
          />
          Open palm stops webcam and speech
        </label>
        <button onClick={() => start(true)}>Start webcam</button>
        <button onClick={() => start(false)}>Watch screen</button>
      </fieldset>
      {active && <button onClick={stop}>Stop capture</button>}
      <video
        ref={video}
        hidden={!active}
        muted
        playsInline
        style={{ width: "100%" }}
      />
      <p>{info}</p>
    </details>
  );
}
