import { useRef, useState } from 'react'
import { Check, FileText, FileUp, FolderOpen, Trash2 } from 'lucide-react'
import { api } from '../workspace'
import { emptyDocument } from '../comparison'

export default function DocumentInput({ kind, value, onChange, disabled, busy, setBusy, library = [] }) {
  const isResume = kind === 'resume'
  const label = isResume ? 'Resume' : 'Job description'
  const [drag, setDrag] = useState(false)
  const [error, setError] = useState('')
  const input = useRef(null)
  const ready = Boolean(value.text.trim())

  async function upload(file) {
    if (!file || disabled) return
    setError('')
    if (file.size > 10 * 1024 * 1024) {
      setError('Choose a file smaller than 10 MB.')
      return
    }
    const form = new FormData()
    form.append('file', file)
    form.append('document_type', kind)
    setBusy(kind)
    try {
      const data = await api('/documents/upload', { method: 'POST', body: form })
      onChange({ text: data.text, name: data.filename, id: data.document_id })
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy('')
    }
  }

  async function chooseResume(id) {
    if (!id || disabled) return
    setError('')
    setBusy(kind)
    try {
      const item = await api('/resumes/' + encodeURIComponent(id))
      onChange({ text: item.extracted_text, name: item.filename, id: item.id })
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy('')
    }
  }

  return (
    <section className={'document' + (drag ? ' drag' : '')}
      onDragOver={event => { event.preventDefault(); if (!disabled) setDrag(true) }}
      onDragLeave={event => { if (!event.currentTarget.contains(event.relatedTarget)) setDrag(false) }}
      onDrop={event => { event.preventDefault(); setDrag(false); upload(event.dataTransfer.files[0]) }}>
      <div className="document-title">
        <h2><span>{isResume ? '01' : '02'}</span>{label}</h2>
        <input ref={input} hidden type="file" accept=".pdf,.docx,.txt" disabled={disabled}
          onChange={event => { upload(event.target.files?.[0]); event.target.value = '' }} />
        {ready && <button type="button" className="square" disabled={disabled}
          aria-label={'Clear ' + label} title="Clear input" onClick={() => { setError(''); onChange(emptyDocument) }}><Trash2 /></button>}
        <button type="button" className="upload-link" disabled={disabled} onClick={() => input.current.click()}>
          <FileUp />{busy === kind ? 'Reading…' : 'Upload'}
        </button>
      </div>
      <textarea aria-label={label} disabled={disabled} value={value.text} spellCheck="false"
        placeholder={isResume ? 'Paste your resume or drop a file here…' : 'Paste a job description, including the required and preferred skills…'}
        onChange={event => { setError(''); onChange({ ...emptyDocument, text: event.target.value }) }} />
      <div className="document-foot">
        {value.name ? <span title={value.name}><FileText />{value.name}</span>
          : isResume && library.length ? <label className="choose-saved"><FolderOpen />
            <select disabled={disabled} aria-label="Choose a saved resume" value="" onChange={event => chooseResume(event.target.value)}>
              <option value="">Saved resumes</option>
              {library.map(item => <option key={item.id} value={item.id}>{item.filename}</option>)}
            </select>
          </label> : <span>PDF, DOCX or TXT · 10 MB</span>}
        {ready && <span><Check />{value.text.length.toLocaleString()} characters</span>}
      </div>
      {drag && <strong className="drop-overlay">Drop your {label.toLowerCase()} here</strong>}
      {error && <p className="inline-error" role="alert">{error}</p>}
    </section>
  )
}
