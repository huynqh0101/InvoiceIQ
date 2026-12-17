'use client'

import { useRef } from 'react'
import { IconCode, IconFileText, IconRefresh, IconSearch, IconUpload } from './Icons'
import { Invoice, labels } from '../lib/types'

export type FilterKey = 'all' | 'pending' | 'matched' | 'closed'

type Props = {
  cases: Invoice[]
  currentId: string | null
  isAccountant: boolean
  busy: boolean
  search: string
  filter: FilterKey
  onSearchChange: (v: string) => void
  onFilterChange: (f: FilterKey) => void
  onRefresh: () => void
  onSelect: (id: string) => void
  onUseSample: (kind: 'pdf' | 'xml') => void
  onUploadFile: (file: File) => void
}

export function Sidebar({
  cases,
  currentId,
  isAccountant,
  busy,
  search,
  filter,
  onSearchChange,
  onFilterChange,
  onRefresh,
  onSelect,
  onUseSample,
  onUploadFile,
}: Props) {
  const fileInputRef = useRef<HTMLInputElement>(null)

  const filtered = cases.filter((c) => {
    const queryOk = [c.fields?.number, c.fields?.supplier, c.fields?.po, c.id]
      .join(' ')
      .toLowerCase()
      .includes(search.trim().toLowerCase())
    if (!queryOk) return false
    if (filter === 'pending') {
      return ['new', 'manual', 'waiting', 'processing', 'returned'].includes(c.state)
    }
    if (filter === 'matched') return ['review', 'submitted'].includes(c.state)
    if (filter === 'closed') return c.state === 'closed'
    return true
  })

  return (
    <aside className="sidebar">
      <div className="row">
        <strong style={{ fontSize: '0.88rem' }}>
          Hồ sơ hóa đơn <span className="mono" style={{ color: 'var(--muted)' }}>({cases.length})</span>
        </strong>
        <button
          type="button"
          className="btn-ghost"
          disabled={busy}
          onClick={onRefresh}
          aria-label="Làm mới danh sách"
        >
          <IconRefresh size={15} />
        </button>
      </div>

      {isAccountant && (
        <div className="import-grid">
          <button
            type="button"
            className="btn-primary full"
            disabled={busy}
            onClick={() => fileInputRef.current?.click()}
          >
            <IconUpload size={15} />
            <span>Tải hóa đơn (PDF / XML)</span>
          </button>
          <button type="button" disabled={busy} onClick={() => onUseSample('pdf')}>
            <IconFileText size={14} />
            <span>Mẫu PDF</span>
          </button>
          <button type="button" disabled={busy} onClick={() => onUseSample('xml')}>
            <IconCode size={14} />
            <span>Mẫu XML</span>
          </button>
          <input
            ref={fileInputRef}
            type="file"
            accept=".pdf,.xml,application/pdf,application/xml,text/xml"
            hidden
            onChange={(e) => {
              const file = e.target.files?.[0]
              e.target.value = ''
              if (file) onUploadFile(file)
            }}
          />
        </div>
      )}

      <div className="search-box">
        <IconSearch size={15} />
        <input
          placeholder="Tìm số HĐ, PO, nhà cung cấp…"
          value={search}
          onChange={(e) => onSearchChange(e.target.value)}
        />
      </div>

      <div className="filter-bar" role="group" aria-label="Lọc trạng thái">
        {(
          [
            ['all', 'Tất cả'],
            ['pending', 'Xử lý'],
            ['matched', 'Duyệt'],
            ['closed', 'Đóng'],
          ] as const
        ).map(([key, label]) => (
          <button
            key={key}
            type="button"
            className="filter-tab"
            aria-pressed={filter === key}
            onClick={() => onFilterChange(key)}
          >
            {label}
          </button>
        ))}
      </div>

      <nav className="case-list" aria-label="Danh sách hồ sơ">
        {filtered.map((c) => (
          <button
            key={c.id}
            type="button"
            className="case-item"
            aria-current={currentId === c.id ? 'true' : undefined}
            onClick={() => onSelect(c.id)}
          >
            <div className="case-item-top">
              <strong className="mono">{c.fields?.number || 'Chưa rõ số HĐ'}</strong>
              <span className={`badge ${c.state}`}>{labels[c.state] || c.state}</span>
            </div>
            <small className="mono">
              {c.fields?.po || 'Thiếu PO'} · {c.fields?.supplier || '—'} · Bản {c.version}
            </small>
          </button>
        ))}
        {!filtered.length && (
          <p style={{ fontSize: '0.84rem', textAlign: 'center', padding: '1.25rem 0' }}>
            Không có hồ sơ phù hợp.
          </p>
        )}
      </nav>
    </aside>
  )
}
