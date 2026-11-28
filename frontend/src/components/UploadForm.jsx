import { useEffect, useRef, useState } from 'react';
import { analyzeResume } from '../api.js';
import { SAMPLE_JDS } from '../sampleJds.js';

const STEPS = [
  'Reading your resume',
  'Embedding resume chunks into the vector database',
  'Extracting requirements from the job description',
  'Retrieving evidence for each requirement',
  'Generating feedback and bullet rewrites',
];
const ACCEPT = '.pdf,.docx,.txt';

export default function UploadForm({ demo, onResult }) {
  const [file, setFile] = useState(null);
  const [jd, setJd] = useState('');
  const [drag, setDrag] = useState(false);
  const [busy, setBusy] = useState(false);
  const [step, setStep] = useState(0);
  const [error, setError] = useState('');
  const inputRef = useRef(null);

  // Animate pipeline steps while waiting (the real work happens server-side)
  useEffect(() => {
    if (!busy) return;
    setStep(0);
    const t = setInterval(() => setStep((s) => Math.min(s + 1, STEPS.length - 1)), 1600);
    return () => clearInterval(t);
  }, [busy]);

  function pick(f) {
    setError('');
    if (!f) return;
    if (!/\.(pdf|docx|txt)$/i.test(f.name)) return setError('Please upload a PDF, DOCX or TXT file.');
    if (f.size > 5 * 1024 * 1024) return setError('File is larger than 5 MB.');
    setFile(f);
  }

  async function submit() {
    setBusy(true);
    setError('');
    try {
      onResult(await analyzeResume(file, jd));
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  const ready = file && jd.trim().length >= 50 && !busy;

  return (
    <div className="upload">
      <section className="hero">
        <h1>Will your resume pass the ATS?</h1>
        <p className="muted">
          Upload your resume and paste a job description. A RAG pipeline matches every job requirement against
          evidence in your resume, then AI suggests missing skills and stronger bullet points.
        </p>
        {demo && (
          <p className="note">
            Demo mode: no OpenRouter key on the server, so it uses offline embeddings and template feedback.
            Add <code>OPENROUTER_API_KEY</code> to <code>backend/.env</code> for full AI analysis.
          </p>
        )}
      </section>

      <div className="grid2">
        <section className="card">
          <h3>1. Your resume</h3>
          <div
            className={`drop ${drag ? 'drag' : ''} ${file ? 'has' : ''}`}
            onClick={() => inputRef.current?.click()}
            onDragOver={(e) => { e.preventDefault(); setDrag(true); }}
            onDragLeave={() => setDrag(false)}
            onDrop={(e) => { e.preventDefault(); setDrag(false); pick(e.dataTransfer.files[0]); }}
          >
            <input ref={inputRef} type="file" accept={ACCEPT} hidden onChange={(e) => pick(e.target.files[0])} />
            <div className="drop-icon">{file ? '✅' : '⬆️'}</div>
            {file ? (
              <>
                <b>{file.name}</b>
                <span className="muted small">{(file.size / 1024).toFixed(0)} KB · click to change</span>
              </>
            ) : (
              <>
                <b>Drop your resume here or click to browse</b>
                <span className="muted small">PDF, DOCX or TXT · max 5 MB</span>
              </>
            )}
          </div>
        </section>

        <section className="card">
          <h3>2. Job description</h3>
          <div className="samples">
            <span className="muted small">Try a sample:</span>
            {Object.keys(SAMPLE_JDS).map((k) => (
              <button key={k} className="chip-btn" onClick={() => setJd(SAMPLE_JDS[k])}>{k}</button>
            ))}
          </div>
          <textarea
            value={jd}
            onChange={(e) => setJd(e.target.value)}
            placeholder="Paste the full job description here…"
            rows={11}
          />
          <div className="muted small right">{jd.trim().length < 50 ? 'At least a few lines needed' : `${jd.trim().split(/\s+/).length} words`}</div>
        </section>
      </div>

      {error && <p className="error center-text">{error}</p>}

      {busy ? (
        <div className="card progress">
          {STEPS.map((s, i) => (
            <div key={s} className={`pstep ${i < step ? 'done' : i === step ? 'active' : ''}`}>
              <span className="pdot">{i < step ? '✓' : i === step ? <span className="spinner sm" /> : ''}</span>
              {s}
            </div>
          ))}
        </div>
      ) : (
        <button className="primary big" disabled={!ready} onClick={submit}>Analyse my resume →</button>
      )}
    </div>
  );
}
