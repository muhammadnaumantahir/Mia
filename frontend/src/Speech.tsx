import React, { useEffect, useRef, useState } from "react";
import { Volume2 } from "lucide-react";

export function Speech({ text }: { text: string }) {
  const [mode, set] = useState("idle"),
    [error, warn] = useState("");
  const active = useRef<SpeechSynthesisUtterance | null>(null);
  function cancel() {
    if (active.current) {
      active.current = null;
      window.speechSynthesis.cancel();
    }
  }
  function stop() {
    cancel();
    set("idle");
  }
  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      if (e.key === "Escape") stop();
    };
    window.addEventListener("keydown", key);
    return () => {
      window.removeEventListener("keydown", key);
      cancel();
    };
  }, [text]);
  function play() {
    warn("");
    const synth = window.speechSynthesis;
    const voices = synth?.getVoices().filter((v) => v.localService) ?? [];
    const language = /[\u0600-\u06ff]/.test(text) ? "ur" : "en";
    const preferred = JSON.parse(localStorage.getItem("mia.speaker") ?? '""');
    const voice =
      voices.find(
        (v) => v.voiceURI === preferred && v.lang.startsWith(language),
      ) ?? voices.find((v) => v.lang.startsWith(language));
    if (!voice) {
      warn(
        "No local " +
          (language === "ur" ? "Urdu" : "English") +
          " voice available.",
      );
      return;
    }
    synth.cancel();
    const parts = text.match(/[\s\S]{1,200}(?:\s|$)|[\s\S]{1,200}/g) ?? [];
    function next() { if(!voice)return;
      const part = parts.shift();
      if (!part) {
        active.current = null;
        set("idle");
        return;
      }
      const line = new SpeechSynthesisUtterance(part);
      active.current = line;
      line.voice = voice;
      line.lang = voice.lang;
      line.onend = () => {
        if (active.current === line) next();
      };
      line.onerror = () => {
        if (active.current === line) {
          stop();
          warn("Playback interrupted.");
        }
      };
      synth.speak(line);
    }
    set("playing");
    next();
  }
  return (
    <div className="bar">
      {mode === "idle" ? (
        <button onClick={play}>
          <Volume2 />
          Read aloud
        </button>
      ) : (
        <>
          <button
            onClick={() => {
              if (mode === "playing") {
                speechSynthesis.pause();
                set("paused");
              } else {
                speechSynthesis.resume();
                set("playing");
              }
            }}
          >
            {mode === "playing" ? "Pause" : "Resume"}
          </button>
          <button onClick={stop}>Stop</button>
        </>
      )}
      {error && <span role="status">{error}</span>}
    </div>
  );
}
