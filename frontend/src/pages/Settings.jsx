import { useContext, useEffect, useState } from 'react'
import { api, AuthContext } from '../workspace'
import Shell from '../components/Shell'

export default function Settings() {
  const auth = useContext(AuthContext)
  const [status, setStatus] = useState(null)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [displayName, setDisplayName] = useState(auth.user.display_name)
  const [email, setEmail] = useState(auth.user.email)
  const [currentPassword, setCurrentPassword] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [deletePassword, setDeletePassword] = useState('')
  const [busy, setBusy] = useState(false)
  useEffect(() => {
    api('/settings/status').then(setStatus).catch(err => setError(err.message))
  }, [])
  async function saveProfile(event) {
    event.preventDefault()
    setBusy(true); setError(''); setNotice('')
    try {
      await api('/auth/profile', {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ display_name: displayName, email }),
      })
      await auth.refresh()
      setNotice('Profile updated.')
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }
  async function savePassword(event) {
    event.preventDefault()
    setBusy(true); setError(''); setNotice('')
    try {
      await api('/auth/password', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ current_password: currentPassword, new_password: newPassword }),
      })
      setCurrentPassword(''); setNewPassword('')
      setNotice('Password changed.')
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }
  async function deleteAccount(event) {
    event.preventDefault()
    if (!window.confirm(`Permanently delete the account ${auth.user.email}, its reports, and saved documents? This cannot be undone.`)) return
    setBusy(true); setError(''); setNotice('')
    try {
      await api('/auth/account', {
        method: 'DELETE',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ password: deletePassword }),
      })
      await auth.refresh()
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }
  return (
    <Shell title="Settings & privacy">
      <div className="page-header"><div><p className="kicker">WORKSPACE SETTINGS</p><h1>Settings & privacy</h1></div></div>
      {error && <p className="inline-error" role="alert">{error}</p>}
      {notice && <p className="form-notice" role="status">{notice}</p>}
      <div className="account-settings">
        <section className="account-settings-panel">
          <div className="account-section-heading"><div><p className="kicker">ACCOUNT PROFILE</p><h2>Personal details</h2></div></div>
          <form className="account-form settings-form" onSubmit={saveProfile}>
            <label>Name<input required maxLength={80} value={displayName} onChange={event => setDisplayName(event.target.value)} /></label>
            <label>Email<input type="email" required maxLength={254} value={email} onChange={event => setEmail(event.target.value)} /></label>
            <button className="button primary" type="submit" disabled={busy}>Save profile</button>
          </form>
        </section>
        <section className="account-settings-panel">
          <div className="account-section-heading"><div><p className="kicker">SECURITY</p><h2>Change password</h2></div></div>
          <form className="account-form settings-form" onSubmit={savePassword}>
            <label>Current password<input type="password" autoComplete="current-password" required value={currentPassword} onChange={event => setCurrentPassword(event.target.value)} /></label>
            <label>New password<input type="password" autoComplete="new-password" minLength={12} maxLength={256} required value={newPassword} onChange={event => setNewPassword(event.target.value)} /><small>Use at least 12 characters.</small></label>
            <button className="button secondary" type="submit" disabled={busy}>Update password</button>
          </form>
        </section>
        <section className="account-settings-panel danger-zone">
          <div className="account-section-heading"><div><p className="kicker">DATA CONTROL</p><h2>Delete account and data</h2></div></div>
          <p>Removes your reports, evidence indexes, saved documents, and account. This action is permanent.</p>
          <form className="account-form settings-form" onSubmit={deleteAccount}>
            <label>Confirm with your password<input type="password" autoComplete="current-password" required value={deletePassword} onChange={event => setDeletePassword(event.target.value)} /></label>
            <button className="button danger-button" type="submit" disabled={busy}>Delete account and data</button>
          </form>
        </section>
      </div>
      <div className="settings-grid">
        <section><p className="kicker">AI PROVIDER</p><h2>Gemini configuration</h2>{status ? <><div className={status.gemini_configured ? 'config-value configured' : 'config-value'}><span />{status.gemini_configured ? 'Key present · connection untested' : 'Local mode only'}</div><p>{status.gemini_configured ? `Using ${status.model}.` : 'Install the full backend requirements, set GEMINI_API_KEY in backend/.env and restart the server. If a request fails, the report uses local evidence matching.'}</p></> : !error && <p className="empty-copy" aria-live="polite">Checking provider configuration…</p>}</section>
        <section><p className="kicker">DOCUMENTS</p><h2>What gets saved</h2><p>Each report stores the text you compared, including pasted text. Uploaded files are kept separately. Gemini receives requirements and selected passages, including resume bullets for edits. Delete your account to remove its files and reports from this server.</p></section>
        <section><p className="kicker">EMBEDDINGS</p><h2>{status?.embedding_model || 'all-MiniLM-L6-v2'}</h2><p>The optional Gemini mode can use the cached model to find related passages. Local mode uses words and skill aliases.</p></section>
        <section><p className="kicker">SCORING</p><h2>Experimental coverage</h2><p>Each match earns one point. Partial matches earn half a point. Missing and uncertain criteria earn zero. Coverage describes resume evidence only.</p></section>
      </div>
    </Shell>
  )
}
