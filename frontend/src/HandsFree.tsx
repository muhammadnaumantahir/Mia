import React, { useEffect, useRef, useState } from "react";
import { awake } from "./awake";
import { readReply } from "./Gateway";

export function HandsFree({
  visible,
  provider,
  model,
}: {
  visible: boolean;
  provider: string;
  model: string;
}) {
  const [language, choose] = useState("auto"),
    [state, set] = useState(""),
    [running, on] = useState(false),
    [question, ask] = useState(""),
    [answer, show] = useState("");
  const [background, allow] = useState(false);
  const bg = useRef(false);
  useEffect(() => {
    if (!visible && !bg.current) end.current();
  }, [visible]);
  const end = useRef<() => void>(() => {});
  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      if (e.key === "Escape") end.current();
    };
    const hide = () => {
      if (document.hidden && !bg.current) end.current();
    };
    document.addEventListener("visibilitychange", hide);
    window.addEventListener("keydown", key);
    return () => {
      end.current();
      document.removeEventListener("visibilitychange", hide);
      window.removeEventListener("keydown", key);
    };
  }, []);
  async function begin() {
    let closed = false,
      stream: MediaStream | undefined,
      ctx: AudioContext | undefined,
      timer = 0,
      rec: MediaRecorder | undefined,
      until = 0;
    const controller = new AbortController(),
      history: { role: string; content: string }[] = [];
    function stop(reason = "Microphone off") {
      if (closed) return;
      closed = true;
      controller.abort();
      clearInterval(timer);
      if (rec?.state === "recording") rec.stop();
      stream?.getTracks().forEach((t) => t.stop());
      void ctx?.close();
      window.speechSynthesis?.cancel();
      set(reason);
      on(false);
    }
    end.current = () => stop();
    on(true);
    set("Starting microphone…");
    ask("");
    show("");
    try {
      ctx = await awake(new AudioContext());
      if (closed) {
        void ctx.close();
        return;
      }
      if (
        ctx.state !== "running" ||
        !MediaRecorder.isTypeSupported("audio/webm")
      )
        throw Error();
      stream = await navigator.mediaDevices.getUserMedia({
        audio: { echoCancellation: true, noiseSuppression: true },
      });
      if (closed) {
        stream.getTracks().forEach((t) => t.stop());
        return;
      }
      stream.getAudioTracks()[0].onended = () => stop();
      const meter = ctx.createAnalyser(),
        samples = new Float32Array(meter.fftSize);
      ctx.createMediaStreamSource(stream).connect(meter);
      function listen(seconds = 0) {
        if (closed) return;
        until = seconds ? Date.now() + 1000 * seconds : 0;
        set(seconds ? "Listening for a follow-up…" : "Say “Hey Mia”");
        let start = 0,
          last = 0,
          follow = false;
        timer = window.setInterval(() => {
          const now = Date.now();
          if (!start && until && now > until) {
            until = 0;
            set("Say “Hey Mia”");
          }
          meter.getFloatTimeDomainData(samples);
          const loud =
            Math.sqrt(samples.reduce((a, b) => a + b * b, 0) / samples.length) >
            0.014;
          if (loud) last = now;
          if (!start && loud) {
            start = now;
            follow = until > now;
            try {
              rec = new MediaRecorder(stream!, { mimeType: "audio/webm" });
              rec.onerror = () => stop("Recording failed.");
              rec.ondataavailable = (e) => {
                if (!closed) void processClip(e.data, follow);
              };
              rec.start();
              set("Listening…");
            } catch {
              stop("Recording unavailable.");
            }
          }
          if (start && (now - last > 800 || now - start > 18000)) {
            clearInterval(timer);
            rec?.stop();
          }
        }, 40);
      }
      async function processClip(audio: Blob, follow: boolean) {
        try {
          set("Recognizing…");
          const signal = controller.signal;
          const r = await fetch(
            "/api/voice?language=" + language + "&follow=" + follow,
            { method: "POST", body: audio, signal },
          );
          if (!r.ok) return stop("Check local Whisper setup and microphone.");
          const { action, text } = await r.json();
          if (closed) return;
          if (action === "stop") return stop();
          if (action === "listen") return listen(8);
          if (action !== "ask") return listen();
          ask(text);
          show("");
          set("Thinking…");
          const next = [...history, { role: "user", content: text }].slice(-19);
          const response = await fetch("/api/chat", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              model,
              provider,
              stream: true,
              style: "Concise",
              messages: next,
            }),
            signal,
          });
          if (!response.ok) throw Error();
          const result = await readReply(response, (s) => {
            if (!closed) show(s);
          });
          if (closed) return;
          if (!result.content) throw Error();
          history.splice(0, history.length, ...next, {
            role: "assistant",
            content: result.content,
          });
          show(result.content);
          const lang = /[\u0600-\u06ff]/.test(result.content) ? "ur" : "en";
          const voices =
            window.speechSynthesis
              ?.getVoices()
              .filter((v) => v.localService && v.lang.startsWith(lang)) ?? [];
          const voice =
            voices.find(
              (v) =>
                v.voiceURI ===
                JSON.parse(localStorage.getItem("mia.speaker") || '""'),
            ) ?? voices[0];
          if (!voice) return listen(6);
          set("Speaking…");
          const line = new SpeechSynthesisUtterance(result.content);
          line.voice = voice;
          line.lang = voice.lang;
          line.onend = () => listen(6);
          line.onerror = () => stop("Playback interrupted.");
          speechSynthesis.speak(line);
        } catch {
          stop("Voice session interrupted. Check the local services.");
        }
      }
      listen();
    } catch {
      stop("Microphone or WebM recording unavailable.");
    }
  }
  if (!visible)
    return running ? (
      <button onClick={() => end.current()}>Stop background microphone</button>
    ) : null;
  if (!["ollama", "colibri"].includes(provider) || !model)
    return <p>Select a local model for hands-free mode.</p>;
  return (
    <details
      open={running || undefined}
      onToggle={(e) => {
        if (!e.currentTarget.open) end.current();
      }}
    >
      <summary>Hands-free conversation</summary>
      <p>
        Speech clips go to local Whisper while enabled. Say “Hey Mia” or follow
        up within six seconds. Esc stops the session.
      </p>
      <label>
        Recognition
        <select
          disabled={running}
          value={language}
          onChange={(e) => choose(e.target.value)}
        >
          <option value="auto">Automatic</option>
          <option value="en">English</option>
          <option value="ur">Urdu</option>
        </select>
      </label>
      <label>
        <input
          type="checkbox"
          disabled={running}
          checked={background}
          onChange={(e) => {
            bg.current = e.target.checked;
            allow(bg.current);
          }}
        />
        Keep listening across screens and hidden tabs while Mia is open
      </label>
      <button onClick={() => (running ? end.current() : begin())}>
        {running ? "Stop session" : "Enable hands-free"}
      </button>
      <p role="status">{state}</p>
      {question && <b>{question}</b>}
      {answer && <p>{answer}</p>}
    </details>
  );
}
