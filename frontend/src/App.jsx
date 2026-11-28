import { useEffect, useState } from 'react';
import { getHealth } from './api.js';
import Results from './components/Results.jsx';
import UploadForm from './components/UploadForm.jsx';

export default function App() {
  const [health, setHealth] = useState(null);
  const [offline, setOffline] = useState(false);
  const [result, setResult] = useState(null);

  useEffect(() => {
    getHealth().then(setHealth).catch(() => setOffline(true));
  }, []);

  return (
    <div className="app">
      <header className="topbar">
        <div className="brand" onClick={() => setResult(null)}>
          <span>📄</span> AI Resume <b>Analyzer</b>
        </div>
        {health && (
          <span className={`badge ${health.mode === 'demo' ? 'warn' : 'ok'}`}>
            {health.mode === 'demo' ? 'Demo mode' : `${health.llm} · ${health.vectorDb}`}
          </span>
        )}
      </header>

      <main>
        {offline && (
          <div className="card error-card">
            Can't reach the backend. Start it with <code>uvicorn app.main:app --reload --port 8000</code> inside the backend folder.
          </div>
        )}
        {!result ? (
          <UploadForm demo={health?.mode === 'demo'} onResult={setResult} />
        ) : (
          <Results r={result} onReset={() => setResult(null)} />
        )}
      </main>
      <footer className="muted small">Your resume is processed in memory and not stored on disk.</footer>
    </div>
  );
}
