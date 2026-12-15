import { createContext } from 'react'

export const API = (import.meta.env.VITE_API_URL || '/api').replace(/\/$/, '')
export const AuthContext = createContext(null)

export async function api(path, options = {}) {
  let response
  try {
    response = await fetch(API + path, { credentials: 'include', ...options })
  } catch (error) {
    if (error.name === 'AbortError') throw error
    throw new Error('Cannot reach HireLens. Check that the backend is running, then retry.')
  }
  const data = await response.json().catch(() => null)
  if (!data) throw new Error('The server is still starting or unavailable. Retry in a moment.')
  if (!response.ok) {
    if (response.status === 401 && !path.startsWith('/auth/')) {
      window.location.reload()
    }
    const message = Array.isArray(data.detail)
      ? data.detail.map(item => item.msg).join('. ') : data.detail
    throw new Error(message || 'Something went wrong. Please try again.')
  }
  return data
}

export function post(path, body, signal) {
  return api(path, {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body), signal,
  })
}
