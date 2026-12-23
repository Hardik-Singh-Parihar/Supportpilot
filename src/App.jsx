import { useEffect, useState } from 'react';
import {
  getAgents,
  getRuns,
  getTickets,
  simulateEmail,
  toggleAgent,
} from './api/client';
import './App.css';

function App() {
  const [token, setToken] = useState(() => sessionStorage.getItem('sp_token') || '');
  const [tokenInput, setTokenInput] = useState('');
  const [tickets, setTickets] = useState([]);
  const [runs, setRuns] = useState([]);
  const [agents, setAgents] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const [sender, setSender] = useState('customer@example.com');
  const [subject, setSubject] = useState('');
  const [body, setBody] = useState('');

  async function loadAll(activeToken) {
    setLoading(true);
    setError('');
    try {
      const [t, r, a] = await Promise.all([
        getTickets(activeToken),
        getRuns(activeToken),
        getAgents(activeToken),
      ]);
      setTickets(t);
      setRuns(r);
      setAgents(a);
    } catch (err) {
      setError(err.message || 'Failed to load data');
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    if (token) {
      loadAll(token);
    }
  }, [token]);

  function handleLogin(e) {
    e.preventDefault();
    const trimmed = tokenInput.trim();
    if (!trimmed) return;
    sessionStorage.setItem('sp_token', trimmed);
    setToken(trimmed);
    setTokenInput('');
  }

  function handleLogout() {
    sessionStorage.removeItem('sp_token');
    setToken('');
    setTickets([]);
    setRuns([]);
    setAgents([]);
  }

  async function handleSimulate(e) {
    e.preventDefault();
    setLoading(true);
    setError('');
    try {
      await simulateEmail({ sender, subject, body }, token);
      setSubject('');
      setBody('');
      await loadAll(token);
    } catch (err) {
      setError(err.message || 'Simulation failed');
    } finally {
      setLoading(false);
    }
  }

  async function handleToggleAgent(name, enabled) {
    setError('');
    try {
      await toggleAgent(name, enabled, token);
      await loadAll(token);
    } catch (err) {
      setError(err.message || 'Failed to update agent');
    }
  }

  if (!token) {
    return (
      <main style={{ maxWidth: 420, margin: '4rem auto', padding: '1rem' }}>
        <h1>SupportPilot Login</h1>
        <form onSubmit={handleLogin} style={{ display: 'grid', gap: '0.75rem' }}>
          <input
            type="password"
            placeholder="Enter API_TOKEN"
            value={tokenInput}
            onChange={(e) => setTokenInput(e.target.value)}
            required
          />
          <button type="submit">Sign In</button>
        </form>
      </main>
    );
  }

  return (
    <main style={{ maxWidth: 960, margin: '2rem auto', padding: '1rem' }}>
      <header style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <h1>SupportPilot</h1>
        <div>
          <button type="button" onClick={() => loadAll(token)} disabled={loading}>
            Refresh
          </button>{' '}
          <button type="button" onClick={handleLogout}>
            Sign Out
          </button>
        </div>
      </header>

      {loading && <p>Loading...</p>}
      {error && <p style={{ color: 'crimson' }}>{error}</p>}

      <section style={{ marginTop: '1.5rem' }}>
        <h2>Simulate Email</h2>
        <form onSubmit={handleSimulate} style={{ display: 'grid', gap: '0.5rem', maxWidth: 500 }}>
          <input
            type="email"
            placeholder="Sender"
            value={sender}
            onChange={(e) => setSender(e.target.value)}
            required
          />
          <input
            type="text"
            placeholder="Subject"
            value={subject}
            onChange={(e) => setSubject(e.target.value)}
            required
          />
          <textarea
            placeholder="Body"
            rows={3}
            value={body}
            onChange={(e) => setBody(e.target.value)}
            required
          />
          <button type="submit" disabled={loading}>
            Send Test Message
          </button>
        </form>
      </section>

      <section style={{ marginTop: '1.5rem' }}>
        <h2>Agents</h2>
        {['classify', 'respond'].map((name) => {
          const found = agents.find((a) => a.agent === name);
          const enabled = found ? found.enabled : true;
          return (
            <label key={name} style={{ marginRight: '1rem' }}>
              <input
                type="checkbox"
                checked={enabled}
                onChange={(e) => handleToggleAgent(name, e.target.checked)}
              />{' '}
              {name}
            </label>
          );
        })}
      </section>

      <section style={{ marginTop: '1.5rem' }}>
        <h2>Tickets ({tickets.length})</h2>
        <ul>
          {tickets.map((t) => (
            <li key={t.id}>
              <strong>{t.subject || '(no subject)'}</strong> — {t.sender} [{t.status}]
              {t.escalation_reason ? ` (${t.escalation_reason})` : ''}
            </li>
          ))}
        </ul>
      </section>

      <section style={{ marginTop: '1.5rem' }}>
        <h2>Agent Runs ({runs.length})</h2>
        <ul>
          {runs.map((r) => (
            <li key={r.id}>
              {r.agent}: {r.status} ({r.decision}) — {r.duration_ms}ms
            </li>
          ))}
        </ul>
      </section>
    </main>
  );
}

export default App;
