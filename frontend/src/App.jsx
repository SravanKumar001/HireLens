import { useCallback, useEffect, useMemo, useState } from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { ArrowRight, Check, Eye, EyeOff, LockKeyhole } from 'lucide-react'
import { api, AuthContext } from './workspace'
import { Brand } from './components/Shell'
import Compare from './pages/Compare'
import { History, ResumeLibrary } from './pages/Library'
import Settings from './pages/Settings'
import Results from './pages/Results'
import './App.css'
import './workspace.css'

function AuthGate({ children }) {
  const [status, setStatus] = useState(null)
  const [error, setError] = useState('')
  const refresh = useCallback(async () => {
    const result = await api('/auth/status')
    setStatus(result)
    setError('')
    return result
  }, [])
  const logout = useCallback(async () => {
    await api('/auth/logout', { method: 'POST' })
    setStatus(current => ({ ...current, authenticated: false, user: null }))
  }, [])
  useEffect(() => {
    let active = true
    let retry
    async function check(attempt) {
      try {
        await refresh()
      } catch (err) {
        if (!active) return
        if (attempt < 6) retry = setTimeout(() => check(attempt + 1), 1500)
        else setError(err.message)
      }
    }
    check(0)
    return () => { active = false; clearTimeout(retry) }
  }, [refresh])
  const context = useMemo(() => ({
    user: status?.user,
    logout,
    refresh,
  }), [status?.user, logout, refresh])
  if (error && !status) {
    return <main className="auth-page"><section className="auth-card"><h1>Workspace unavailable</h1><p>{error}</p><button className="button primary" onClick={() => refresh().catch(err => setError(err.message))}>Try again</button></section></main>
  }
  if (!status) {
    return <main className="auth-page"><div className="loading-state"><span className="loader" />Checking workspace…</div></main>
  }
  if (!status.authenticated) {
    return <AuthPage setupComplete={status.setup_complete} onAuthenticated={refresh} />
  }
  return <AuthContext.Provider value={context}>{children}</AuthContext.Provider>
}

export function AuthPage({ setupComplete, onAuthenticated }) {
  const [mode, setMode] = useState(setupComplete ? 'login' : 'register')
  const [displayName, setDisplayName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [show, setShow] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  async function submit(event) {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      await api(`/auth/${mode}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(mode === 'register'
          ? { display_name: displayName, email, password }
          : { email, password }),
      })
      await onAuthenticated()
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }
  return (
    <main className="entry">
      <div className="entry-panel">
        <Brand />
        <section className="entry-form">
          <h1>{mode === 'register' ? 'Create your workspace' : 'Welcome back'}</h1>
          <p>{mode === 'register' ? 'Save your resumes and compare them with job requirements.' : 'Sign in to review your resumes and past reports.'}</p>
        <form className="account-form" onSubmit={submit}>
          {mode === 'register' && <label>Your name<input autoComplete="name" required maxLength={80} value={displayName} onChange={event => setDisplayName(event.target.value)} /></label>}
          <label>Email<input type="email" autoComplete="email" required maxLength={254} value={email} onChange={event => setEmail(event.target.value)} /></label>
          <label htmlFor="password">Password</label>
          <div className="password-input">
            <input id="password" type={show ? 'text' : 'password'} autoComplete={mode === 'register' ? 'new-password' : 'current-password'} required minLength={mode === 'register' ? 12 : 1} maxLength={256} value={password} onChange={event => setPassword(event.target.value)} />
            <button type="button" aria-label={show ? 'Hide password' : 'Show password'} onClick={() => setShow(!show)}>{show ? <EyeOff /> : <Eye />}</button>
          </div>
          {mode === 'register' && <small>Use at least 12 characters.</small>}
          {!setupComplete && <small>As the first account, you’ll inherit any existing local reports and uploads.</small>}
          {error && <p className="inline-error" role="alert">{error}</p>}
          <button className="button primary" type="submit" disabled={busy}>{busy ? 'Please wait…' : mode === 'register' ? 'Create account' : 'Sign in'}<ArrowRight /></button>
        </form>
        <button className="auth-mode-toggle" type="button" onClick={() => { setError(''); setShow(false); setPassword(''); setMode(mode === 'register' ? 'login' : 'register') }}>
          {mode === 'register' ? 'Already have an account? Sign in' : 'New to HireLens? Create an account'}
        </button>
        </section>
        <small className="entry-privacy"><LockKeyhole /> Local analysis keeps documents on this server.</small>
      </div>
      <aside className="entry-preview">
        <div className="entry-caption">
          <p>Inside a report</p>
          <h2>See what your resume<br /> <em>can prove.</em></h2>
        </div>
        <article className="paper">
          <div className="paper-head"><strong>Backend developer</strong><small>Example</small></div>
          <p>Job requirement</p>
          <h3>Build web services with Python</h3>
          <blockquote>“Built a <mark>Python API</mark> that tracks the health of five servers.”</blockquote>
          <footer><span><Check /> Evidence found</span>Resume, page 1</footer>
        </article>
      </aside>
    </main>
  )
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthGate>
        <Routes>
          <Route path="/" element={<Compare />} />
          <Route path="/analyze" element={<Compare />} />
          <Route path="/resumes" element={<ResumeLibrary />} />
          <Route path="/results/:id" element={<Results />} />
          <Route path="/history" element={<History />} />
          <Route path="/settings" element={<Settings />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </AuthGate>
    </BrowserRouter>
  )
}
