import { useContext, useEffect, useState } from 'react'
import { Link, NavLink, useLocation } from 'react-router-dom'
import { FileSearch, FolderOpen, History, LogOut, Moon, Settings2, Sun } from 'lucide-react'
import { AuthContext } from '../workspace'

export function Brand() {
  return <Link className="wordmark" to="/"><img src="/favicon.svg" width="36" height="36" alt="" />HireLens</Link>
}

export default function Shell({ children, title }) {
  const auth = useContext(AuthContext)
  const [error, setError] = useState('')
  const [dark, setDark] = useState(() => typeof window !== 'undefined' && window.localStorage.getItem('hirelens-theme') === 'dark')
  const { pathname } = useLocation()
  useEffect(() => {
    const theme = dark ? 'dark' : 'light'
    document.documentElement.dataset.theme = theme
    localStorage.setItem('hirelens-theme', theme)
  }, [dark])
  useEffect(() => {
    document.title = (title || 'Compare') + ' · HireLens'
    window.scrollTo(0, 0)
  }, [title, pathname])
  return (
    <div className="shell">
      <header className="masthead">
        <div className="nav-inner">
          <Brand />
          <nav aria-label="Workspace">
            <NavLink to="/analyze" className={state => state.isActive || pathname === '/' ? 'active' : ''}><FileSearch />Compare</NavLink>
            <NavLink to="/resumes"><FolderOpen />Resumes</NavLink>
            <NavLink to="/history" className={state => state.isActive || pathname.startsWith('/results/') ? 'active' : ''}><History />Reports</NavLink>
          </nav>
          <div className="profile-tools">
            <button type="button" aria-label="Toggle dark theme" aria-pressed={dark} onClick={() => setDark(!dark)}>{dark ? <Sun /> : <Moon />}</button>
            <NavLink to="/settings" aria-label="Account settings" title="Account settings"><Settings2 /></NavLink>
            <Link className="initials" to="/settings" title={auth.user.display_name}>{auth.user.display_name.split(/\s+/).slice(0, 2).map(part => part[0]).join('').toUpperCase()}</Link>
            <button type="button" aria-label="Sign out" title="Sign out" onClick={() => auth.logout().catch(err => setError(err.message))}><LogOut /></button>
          </div>
        </div>
      </header>
      <main className="content">
        {error && <p className="inline-error" role="alert">{error}</p>}
        {children}
      </main>
    </div>
  )
}
