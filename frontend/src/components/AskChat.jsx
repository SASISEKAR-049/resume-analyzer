import { useState } from 'react';
import { askResume } from '../api.js';

const SUGGESTIONS = [
  'Which of my projects best fits this job?',
  'What should I learn first to qualify?',
  'How do I explain my experience in the interview?',
];

export default function AskChat({ sessionId }) {
  const [q, setQ] = useState('');
  const [chat, setChat] = useState([]);
  const [busy, setBusy] = useState(false);

  async function ask(question) {
    const text = (question ?? q).trim();
    if (text.length < 3 || busy) return;
    setQ('');
    setBusy(true);
    setChat((c) => [...c, { role: 'you', text }]);
    try {
      const res = await askResume(sessionId, text);
      setChat((c) => [...c, { role: 'ai', text: res.answer, sources: res.sources }]);
    } catch (e) {
      setChat((c) => [...c, { role: 'ai', text: `⚠️ ${e.message}`, sources: [] }]);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="card ask">
      <h3>💬 Ask about your resume <span className="muted small">answers are grounded in retrieved parts of your resume</span></h3>
      {chat.length === 0 && (
        <div className="chips">
          {SUGGESTIONS.map((s) => <button key={s} className="chip-btn" onClick={() => ask(s)}>{s}</button>)}
        </div>
      )}
      <div className="msgs">
        {chat.map((m, i) => (
          <div key={i} className={`msg ${m.role}`}>
            <div className="bubble">{m.text}</div>
            {m.sources?.length > 0 && (
              <details className="sources">
                <summary>{m.sources.length} sources from your resume</summary>
                {m.sources.map((s) => (
                  <div key={s.n} className="src"><b>[{s.n}]</b> <span className="ev-sec">{s.section}</span> {s.text}</div>
                ))}
              </details>
            )}
          </div>
        ))}
        {busy && <div className="msg ai"><div className="bubble"><span className="spinner sm" /></div></div>}
      </div>
      <form className="row" onSubmit={(e) => { e.preventDefault(); ask(); }}>
        <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="e.g. Do I have enough backend experience for this role?" maxLength={500} />
        <button className="primary" disabled={busy || q.trim().length < 3}>Ask</button>
      </form>
    </section>
  );
}
