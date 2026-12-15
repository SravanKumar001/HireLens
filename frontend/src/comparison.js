export const emptyDocument = { text: '', name: '', id: '' }

export const example = {
  title: 'Backend developer intern',
  resume: {
    text: [
      'Projects',
      'Built a Python service with FastAPI in order to track server health.',
      'Designed SQL queries and stored monitoring history in PostgreSQL.',
      'Used Git for code reviews. Currently learning Docker.',
      'Education',
      'B.Tech in Computer Science',
    ].join('\n'),
    name: 'Sample resume',
  },
  job: {
    text: [
      'Backend developer intern',
      'Required skills:',
      'Python, FastAPI, SQL, Git',
      'Experience with Docker',
      'Preferred skills:',
      'PostgreSQL, Redis',
      '2+ years of Python experience',
    ].join('\n'),
    name: 'Sample job description',
  },
}

export function buildPayload(resume, job, title, mode) {
  if (!resume.text.trim() || !job.text.trim()) {
    throw new Error('Add both a resume and a job description to continue.')
  }
  if (resume.text.length > 150000 || job.text.length > 40000) {
    throw new Error('Shorten the resume to 150,000 characters and the job description to 40,000.')
  }
  return {
    mode, role_title: title.trim(),
    resume_text: resume.text, resume_filename: resume.name || 'Pasted resume',
    resume_document_id: resume.id || '',
    jd_text: job.text, jd_filename: job.name || 'Pasted job description',
    jd_document_id: job.id || '',
  }
}

export const STATUS_SERIES = [
  { key: 'supported', label: 'Supported', color: '#397f63' },
  { key: 'partial', label: 'Partial', color: '#b38239' },
  { key: 'not_found', label: 'No evidence', color: '#b35f65' },
  { key: 'uncertain', label: 'Uncertain', color: '#7d8ba0' },
]
