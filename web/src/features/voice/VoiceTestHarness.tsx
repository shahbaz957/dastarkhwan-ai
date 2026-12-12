"use client";

import { useState } from "react";
import { TEST_SENTENCES } from "./sentences";
import { useVoice } from "./useVoice";
import VoiceButton from "./VoiceButton";

const nowMs = () => Date.now();

type Mark = { heard: string; ok: boolean };

export default function VoiceTestHarness() {
  const [api, setApi] = useState("http://localhost:8000");
  const [sttLang, setSttLang] = useState("ur-PK");
  const [ttsLang, setTtsLang] = useState("en-IN");
  const [engine, setEngine] = useState<"auto" | "deepgram" | "browser">("auto");
  const [log, setLog] = useState<string[]>([]);
  const [idx, setIdx] = useState(0);
  const [marks, setMarks] = useState<Record<number, Mark>>({});
  const [lastHeard, setLastHeard] = useState("");
  const [session] = useState(() => "test-" + Math.random().toString(36).slice(2, 8));
  const add = (s: string) => setLog((p) => [s, ...p].slice(0, 30));

  const voice = useVoice({
    sttLang,
    ttsLang,
    engine,
    onTranscript: async (text, { interrupted }) => {
      setLastHeard(text);
      add(`HEARD${interrupted ? " (interrupted)" : ""}: ${text}`);
      const t0 = nowMs();
      try {
        const res = await fetch(`${api}/chat`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ session_id: session, message: text, channel: "voice", interrupted }),
        });
        const data = await res.json();
        add(`REPLY (${nowMs() - t0} ms): ${data.reply_text}`);
        voice.speak(data.reply_text);
      } catch {
        add("Backend not reachable. Is `python3 mock_server.py` running?");
      }
    },
  });

  const done = Object.values(marks);
  const correct = done.filter((m) => m.ok).length;
  const mark = (ok: boolean) => {
    setMarks((p) => ({ ...p, [idx]: { heard: lastHeard, ok } }));
    setIdx((i) => Math.min(i + 1, TEST_SENTENCES.length - 1));
    setLastHeard("");
  };
  const report = () => {
    const lines = TEST_SENTENCES.map((s, i) => {
      const m = marks[i];
      return `${i + 1}. [${m ? (m.ok ? "OK" : "WRONG") : "-"}] said: "${s}" | heard: "${m?.heard ?? ""}"`;
    });
    const text = `STT test: engine=${engine}, sttLang=${sttLang}, ${correct}/${done.length} heard correctly, ${voice.failures.length} STT failures\n${lines.join("\n")}`;
    navigator.clipboard?.writeText(text);
    add("Report copied to clipboard.");
  };

  return (
    <main className="mx-auto max-w-2xl space-y-4 p-4 text-sm">
      <h1 className="text-xl font-semibold">Voice test page</h1>
      <div className="grid grid-cols-4 gap-2">
        <label>Backend<input className="w-full border p-1" value={api} onChange={(e) => setApi(e.target.value)} /></label>
        <label>STT lang
          <select className="w-full border p-1" value={sttLang} onChange={(e) => setSttLang(e.target.value)}>
            {["ur-PK", "en-IN", "en-PK", "en-US", "hi-IN"].map((l) => <option key={l}>{l}</option>)}
          </select>
        </label>
        <label>Engine
          <select className="w-full border p-1" value={engine} onChange={(e) => setEngine(e.target.value as "auto" | "deepgram" | "browser")}>
            {["auto", "deepgram", "browser"].map((l) => <option key={l}>{l}</option>)}
          </select>
        </label>
        <label>TTS lang
          <select className="w-full border p-1" value={ttsLang} onChange={(e) => setTtsLang(e.target.value)}>
            {["en-IN", "en-US", "en-GB", "ur-PK", "hi-IN"].map((l) => <option key={l}>{l}</option>)}
          </select>
        </label>
      </div>
      <p className="text-zinc-500">Changing STT lang or engine: tap the mic off and on. Use headphones to avoid the mic hearing the agent.</p>
      <VoiceButton voice={voice} />

      <section className="rounded border p-3">
        <h2 className="font-medium">20-sentence test ({correct}/{done.length} correct)</h2>
        <p className="my-2 text-base">Say ({idx + 1}/20): <b>{TEST_SENTENCES[idx]}</b></p>
        <p>Heard: <i>{lastHeard || "…"}</i></p>
        <div className="mt-2 flex gap-2">
          <button className="rounded border px-3 py-1" onClick={() => mark(true)}>✓ Correct</button>
          <button className="rounded border px-3 py-1" onClick={() => mark(false)}>✗ Wrong</button>
          <button className="rounded border px-3 py-1" onClick={() => setIdx((i) => Math.max(0, i - 1))}>Back</button>
          <button className="rounded border px-3 py-1" onClick={report}>Copy report</button>
        </div>
      </section>

      <section>
        <h2 className="font-medium">Log (STT failures: {voice.failures.length})</h2>
        <ul className="space-y-1">{log.map((l, i) => <li key={i} className="border-b py-1">{l}</li>)}</ul>
      </section>
    </main>
  );
}
