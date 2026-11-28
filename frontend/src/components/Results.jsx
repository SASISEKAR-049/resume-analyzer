import { useState } from 'react';
import AskChat from './AskChat.jsx';

const color = (s) => (s >= 70 ? 'var(--good)' : s >= 45 ? 'var(--mid)' : 'var(--bad)');
const STATUS = { matched: { icon: '✓', label: 'Matched' }, partial: { icon: '~', label: 'Partial' }, missing: { icon: '✕', label: 'Missing' } };
const ATS_ICON = { pass: '✅', warn: '⚠️', fail: '❌' };

function Ring({ value }) {
  const r = 52;
  const c = 2 * Math.PI * r;
  return (
    <svg viewBox="0 0 120 120" className="ring-svg">
      <circle cx="60" cy="60" r={r} className="ring-bg" />
      <circle cx="60" cy="60" r={r} className="ring-fg" stroke={color(value)} strokeDasharray={c}
        strokeDashoffset={c * (1 - value / 100)} transform="rotate(-90 60 60)" />
      <text x="60" y="58" textAnchor="middle" className="ring-num">{value}</text>
      <text x="60" y="78" textAnchor="middle" className="ring-sub">ATS score</text>
    </svg>
  );
}

function Bar({ label, value, hint }) {
  return (
    <div className="subscore">
      <div className="sublabel"><span>{label}</span><b>{value}%</b></div>
      <div className="mbar"><span style={{ width: `${value}%`, background: color(value) }} /></div>
      <div className="muted small">{hint}</div>
    </div>
  );
}

function CopyBtn({ text }) {
  const [done, setDone] = useState(false);
  return (
    <button className="copy" onClick={() => {
      navigator.clipboard?.writeText(text).then(() => { setDone(true); setTimeout(() => setDone(false), 1500); });
    }}>{done ? 'Copied ✓' : 'Copy'}</button>
  );
}

function Requirement({ q }) {
  const [open, setOpen] = useState(false);
  const s = STATUS[q.status];
  return (
    <div className={`req ${q.status}`}>
      <div className="req-top" onClick={() => setOpen(!open)}>
        <span className="req-icon">{s.icon}</span>
        <div className="req-main">
          <div className="req-text">
            {q.text}
            {q.importance === 'must' && <span className="must">must-have</span>}
          </div>
          <div className="req-kw">
            {q.keywordsFound.map((k) => <span key={k} className="kw ok">{k}</span>)}
            {q.keywordsMissing.map((k) => <span key={k} className="kw no">{k}</span>)}
          </div>
        </div>
        <div className="req-score">
          <b style={{ color: color(q.score) }}>{q.score}%</b>
          <span className="muted small">{s.label}</span>
        </div>
      </div>
      {open && (
        <div className="evidence">
          {q.evidence.length ? (
            q.evidence.map((e, i) => (
              <div key={i} className="ev">
                <span className="ev-sec">{e.section}</span> “{e.text}” <span className="muted small">sim {e.score}</span>
              </div>
            ))
          ) : (
            <div className="muted small">No matching evidence was retrieved from your resume.</div>
          )}
        </div>
      )}
    </div>
  );
}

export default function Results({ r, onReset }) {
  const f = r.feedback;
  const counts = r.requirements.reduce((a, q) => ({ ...a, [q.status]: (a[q.status] || 0) + 1 }), {});

  function download() {
    const lines = [
      `AI Resume Analyzer report: ${r.role}`,
      `Overall ATS score: ${r.overall}/100 (${r.verdict})`,
      `Semantic match ${r.scores.semantic}% | Keyword match ${r.scores.keyword}% | Formatting ${r.scores.ats}%`,
      '',
      'REQUIREMENTS',
      ...r.requirements.map((q) => `[${q.status.toUpperCase()} ${q.score}%] ${q.text}`),
      '',
      `Matched skills: ${r.skills.matched.join(', ')}`,
      `Missing skills: ${r.skills.missing.map((m) => m.skill).join(', ')}`,
      '',
      'ATS CHECKS',
      ...r.atsChecks.map((c) => `[${c.status}] ${c.label}: ${c.detail}`),
    ];
    if (f) {
      lines.push('', 'SUMMARY', f.summary, '', 'BULLET REWRITES');
      f.bulletRewrites.forEach((b) => lines.push(`- Before: ${b.original}`, `  After:  ${b.improved}`));
      if (f.tailoredSummary) lines.push('', 'TAILORED SUMMARY', f.tailoredSummary);
    }
    const url = URL.createObjectURL(new Blob([lines.join('\n')], { type: 'text/plain' }));
    Object.assign(document.createElement('a'), { href: url, download: 'resume-report.txt' }).click();
    URL.revokeObjectURL(url);
  }

  return (
    <div className="results">
      <section className="card hero-score">
        <Ring value={r.overall} />
        <div className="hero-body">
          <div className="muted small">Target role: {r.role}</div>
          <h2>{r.verdict}</h2>
          {f?.summary && <p>{f.summary}</p>}
          <div className="subscores">
            <Bar label="Semantic match (RAG)" value={r.scores.semantic} hint="Meaning-level evidence for each requirement" />
            <Bar label="Keyword match" value={r.scores.keyword} hint="Exact skills an ATS scans for" />
            <Bar label="Formatting" value={r.scores.ats} hint="Sections, contact info, impact, verbs" />
          </div>
          <div className="row gap">
            <button className="primary" onClick={onReset}>Analyse another</button>
            <button className="ghost" onClick={download}>Download report</button>
          </div>
        </div>
      </section>

      <div className="grid2">
        <section className="card">
          <h3>Job requirements <span className="muted small">✓ {counts.matched || 0} · ~ {counts.partial || 0} · ✕ {counts.missing || 0} · tap to see evidence</span></h3>
          {r.requirements.map((q, i) => <Requirement key={i} q={q} />)}
        </section>

        <section className="card">
          <h3>Skills</h3>
          <div className="skill-group">
            <div className="muted small">In your resume ({r.skills.matched.length})</div>
            <div className="chips">{r.skills.matched.map((s) => <span key={s} className="chip ok">{s}</span>)}</div>
          </div>
          <div className="skill-group">
            <div className="muted small">Missing from your resume ({r.skills.missing.length})</div>
            <div className="chips">
              {r.skills.missing.map((m) => <span key={m.skill} className="chip no">{m.skill}{m.important && ' ★'}</span>)}
              {!r.skills.missing.length && <span className="muted">None 🎉</span>}
            </div>
          </div>
          {r.skills.extra.length > 0 && (
            <div className="skill-group">
              <div className="muted small">Your other skills (not asked for)</div>
              <div className="chips">{r.skills.extra.map((s) => <span key={s} className="chip">{s}</span>)}</div>
            </div>
          )}

          <h3>ATS formatting checks</h3>
          <div className="checks">
            {r.atsChecks.map((c) => (
              <div key={c.id} className="check-row">
                <span>{ATS_ICON[c.status]}</span>
                <div><b>{c.label}</b><div className="muted small">{c.detail}</div></div>
              </div>
            ))}
          </div>
        </section>
      </div>

      {r.feedbackError && <div className="card error-card">AI feedback failed: {r.feedbackError}</div>}

      {f && (
        <>
          {f.bulletRewrites.length > 0 && (
            <section className="card">
              <h3>✍️ Stronger bullet points</h3>
              <p className="muted small">Replace any [placeholders] with your real numbers. Never claim what you didn&apos;t do.</p>
              {f.bulletRewrites.map((b, i) => (
                <div key={i} className="rewrite">
                  <div className="before"><span className="tag">Before</span>{b.original}</div>
                  <div className="after"><span className="tag">After</span>{b.improved}<CopyBtn text={b.improved} /></div>
                  {b.why && <div className="muted small why">{b.why}</div>}
                </div>
              ))}
            </section>
          )}

          <div className="grid2">
            <section className="card">
              {f.strengths.length > 0 && (<><h3>✅ Strengths for this role</h3><ul>{f.strengths.map((s, i) => <li key={i}>{s}</li>)}</ul></>)}
              {f.tailoredSummary && (
                <>
                  <h3>📝 Tailored summary <CopyBtn text={f.tailoredSummary} /></h3>
                  <blockquote>{f.tailoredSummary}</blockquote>
                </>
              )}
              {f.keywordsToAdd.length > 0 && (
                <>
                  <h3>🔑 Keywords to weave in (only if true)</h3>
                  <div className="chips">{f.keywordsToAdd.map((k) => <span key={k} className="chip">{k}</span>)}</div>
                </>
              )}
            </section>
            <section className="card">
              <h3>🎯 Close the skill gaps</h3>
              {f.missingSkills.length === 0 && <p className="muted">No major gaps found.</p>}
              {f.missingSkills.map((m, i) => (
                <div key={i} className="gap-item">
                  <b>{m.skill}</b>
                  {m.why && <div className="muted small">{m.why}</div>}
                  {m.howToAdd && <div className="how">→ {m.howToAdd}</div>}
                </div>
              ))}
            </section>
          </div>
        </>
      )}

      <AskChat sessionId={r.id} />

      <p className="muted small center-text">
        Analysed {r.stats.chunks} resume chunks · {r.stats.words} words · vector DB: {r.vectorBackend} · {(r.elapsedMs / 1000).toFixed(1)}s
      </p>
    </div>
  );
}
