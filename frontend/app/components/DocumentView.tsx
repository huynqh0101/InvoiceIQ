'use client'

import { useEffect, useState } from 'react'

export function DocumentView({ id, token }: { id: string; token: string }) {
  const [doc, setDoc] = useState({ url: '', pdf: false })
  const [error, setError] = useState('')

  useEffect(() => {
    let url = ''
    let active = true
    fetch('/api/cases/' + id + '/pdf', {
      headers: { Authorization: 'Bearer ' + token },
    })
      .then((res) => {
        if (!res.ok) throw new Error('Không thể tải chứng từ')
        return res.blob()
      })
      .then((blob) => {
        if (active) {
          url = URL.createObjectURL(blob)
          setDoc({ url, pdf: blob.type.startsWith('application/pdf') })
        }
      })
      .catch(() => setError('Không thể mở chứng từ gốc.'))
    return () => {
      active = false
      if (url) URL.revokeObjectURL(url)
    }
  }, [id, token])

  if (!doc.url) {
    return error ? <p className="error-text">{error}</p> : <div className="doc-skeleton" />
  }
  if (!doc.pdf) {
    return (
      <div className="doc-xml-box">
        <p>Chứng từ định dạng XML đã được trích xuất tự động.</p>
        <a className="btn-link" download="invoice.xml" href={doc.url}>
          Tải tệp XML gốc ↓
        </a>
      </div>
    )
  }
  return (
    <div className="doc-viewer">
      <div className="doc-toolbar">
        <span>Chứng từ PDF gốc</span>
        <a href={doc.url} target="_blank" rel="noopener" className="btn-link">
          Mở ở tab mới ↗
        </a>
      </div>
      <iframe className="doc-frame" src={doc.url} title="Hóa đơn gốc" />
    </div>
  )
}
