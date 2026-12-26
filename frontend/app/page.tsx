'use client'

import { useCallback, useEffect, useRef, useState } from 'react'
import { DecisionModal, ModalAction } from './components/DecisionModal'
import { DocumentView } from './components/DocumentView'
import {
  BrandMark,
  IconAlertTriangle,
  IconChevronDown,
  IconFileText,
  IconLogOut,
  IconMoon,
  IconSun,
} from './components/Icons'
import { InvoiceEditor } from './components/InvoiceEditor'
import { LoginView } from './components/LoginView'
import { ReconciliationReport } from './components/ReconciliationReport'
import { FilterKey, Sidebar } from './components/Sidebar'
import { ApiError, apiRequest, consumeCaseStream } from './lib/api'
import { Fields, Invoice, Session, formatDate, labels, toolLabels, verbs } from './lib/types'

type ActionName = 'confirm' | 'run' | 'receive' | 'submit' | 'close' | 'return'

export default function HomePage() {
  const [theme, setTheme] = useState<'dark' | 'light'>('light')
  const [session, setSession] = useState<Session | null>(null)
  const [cases, setCases] = useState<Invoice[]>([])
  const [current, setCurrent] = useState<Invoice | null>(null)
  const [selectedRun, setSelectedRun] = useState(0)
  const [search, setSearch] = useState('')
  const [filter, setFilter] = useState<FilterKey>('all')
  const [editing, setEditing] = useState(false)
  const [showDoc, setShowDoc] = useState(false)
  const [busy, setBusy] = useState(false)
  const [liveTools, setLiveTools] = useState<{ slot: number; tool: string }[]>([])
  const [toastText, setToastText] = useState('')
  const [modalAction, setModalAction] = useState<ModalAction | null>(null)
  const toastTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null)

  useEffect(() => {
    document.documentElement.dataset.theme = theme
  }, [theme])

  const showToast = useCallback((message: string) => {
    if (toastTimerRef.current) clearTimeout(toastTimerRef.current)
    setToastText(message)
    toastTimerRef.current = setTimeout(() => setToastText(''), 4500)
  }, [])

  const resetSession = useCallback(() => {
    setSession(null)
    sessionStorage.removeItem('iq')
    setCases([])
    setCurrent(null)
    setEditing(false)
    setShowDoc(false)
    setModalAction(null)
  }, [])

  const request = useCallback(
    <T,>(path: string, options: RequestInit & { json?: unknown } = {}) =>
      apiRequest<T>(path, session, options, resetSession),
    [session, resetSession],
  )

  const selectCase = useCallback(
    async (id: string) => {
      const detail = await request<Invoice>('/cases/' + encodeURIComponent(id))
      setCases((prev) => {
        const idx = prev.findIndex((item) => item.id === id)
        if (idx === -1) return [detail, ...prev]
        const copy = [...prev]
        copy[idx] = detail
        return copy
      })
      setCurrent(detail)
      setSelectedRun(Math.max(0, detail.runs.length - 1))
      setEditing(false)
      return detail
    },
    [request],
  )

  const loadCases = useCallback(
    async (activeSession: Session, preferredId?: string) => {
      const list = await request<Invoice[]>('/cases')
      setCases(list)
      const nextId =
        preferredId ||
        (activeSession.role === 'reviewer'
          ? list.find((c) => c.state === 'submitted')?.id
          : undefined) ||
        list[0]?.id
      if (nextId) await selectCase(nextId)
      else setCurrent(null)
    },
    [request, selectCase],
  )

  useEffect(() => {
    const raw = sessionStorage.getItem('iq')
    if (!raw) return
    try {
      const parsed = JSON.parse(raw) as Session
      if (parsed?.token && parsed?.role) setSession(parsed)
    } catch {
      sessionStorage.removeItem('iq')
    }
  }, [])

  useEffect(() => {
    if (!session) return
    setBusy(true)
    loadCases(session)
      .catch((err) => showToast(err.message))
      .finally(() => setBusy(false))
  }, [session, loadCases, showToast])

  useEffect(() => {
    if (!session || current?.state !== 'processing') {
      setLiveTools([])
      return
    }
    const controller = new AbortController()
    let fallbackTimer: ReturnType<typeof setTimeout> | null = null

    consumeCaseStream(current.id, session.token, controller.signal, (tools, state) => {
      setLiveTools(tools)
      if (state !== 'processing') selectCase(current.id).catch(() => {})
    })
      .then(() => {
        if (!controller.signal.aborted) selectCase(current.id).catch(() => {})
      })
      .catch(() => {
        if (!controller.signal.aborted) {
          fallbackTimer = setTimeout(() => selectCase(current.id).catch(() => {}), 1200)
        }
      })

    return () => {
      controller.abort()
      if (fallbackTimer) clearTimeout(fallbackTimer)
    }
  }, [session, current, selectCase])

  async function handleLogout() {
    setBusy(true)
    try {
      await request('/logout', { method: 'POST' })
    } catch {
      // Ignore network errors on logout.
    } finally {
      resetSession()
      setBusy(false)
    }
  }

  async function uploadFile(file: Blob, filename: string) {
    setBusy(true)
    try {
      const form = new FormData()
      form.append('file', file, filename)
      const created = await request<Invoice>('/cases', { method: 'POST', body: form })
      setSearch('')
      setFilter('all')
      await selectCase(created.id)
      showToast(`Đã tiếp nhận ${filename}`)
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Không thể tải tệp')
    } finally {
      setBusy(false)
    }
  }

  async function useSample(kind: 'pdf' | 'xml') {
    setBusy(true)
    try {
      const blob = await request<Blob>(`/sample.${kind}`)
      await uploadFile(blob, `INV-125.${kind}`)
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Không thể tạo mẫu')
      setBusy(false)
    }
  }

  async function performAction(
    action: ActionName,
    extra: { fields?: Fields; reason?: string } = {},
  ) {
    if (!current) return
    setBusy(true)
    try {
      const updated = await request<Invoice>(`/cases/${current.id}/${action}`, {
        method: 'POST',
        json: { version: current.version, reason: extra.reason || '', fields: extra.fields },
      })
      setCurrent(updated)
      setCases((prev) => prev.map((c) => (c.id === updated.id ? updated : c)))
      setSelectedRun(Math.max(0, updated.runs.length - 1))
      setEditing(false)
      showToast(`${verbs[action] || action} · ${labels[updated.state] || updated.state}`)
    } catch (err) {
      const error = err as ApiError
      if (error.status === 409 && current) await selectCase(current.id).catch(() => {})
      showToast(error.message)
    } finally {
      setBusy(false)
    }
  }

  if (!session) {
    return (
      <LoginView
        theme={theme}
        onToggleTheme={() => setTheme((t) => (t === 'dark' ? 'light' : 'dark'))}
        onAuthenticated={(next) => {
          sessionStorage.setItem('iq', JSON.stringify(next))
          setSession(next)
        }}
      />
    )
  }

  const isAccountant = session.role === 'accountant'
  const run = current?.runs[selectedRun]
  const isCurrentRun = Boolean(run && current && run.id === current.current_run_id)
  const isEditing = Boolean(current && isAccountant && (editing || current.state === 'new'))
  const canEdit = Boolean(
    current && ['manual', 'review', 'waiting', 'returned'].includes(current.state),
  )
  const matched = Boolean(
    isCurrentRun && run?.status === 'done' && run?.result?.status === 'matched',
  )
  const canReceiveExtra = Boolean(
    current && isCurrentRun && current.fields.po === 'PO-1024' && !current.received_extra && !matched,
  )

  return (
    <div>
      <header className="topbar">
        <div className="brand-row">
          <BrandMark size={26} />
          <span>InvoiceIQ</span>
        </div>
        <span className="topbar-meta">Dữ liệu mô phỏng</span>

        <div className="topbar-right">
          <span className="role-pill">{labels[session.role]}</span>
          <button
            type="button"
            className="icon-btn"
            aria-label="Đổi giao diện sáng tối"
            onClick={() => setTheme((t) => (t === 'dark' ? 'light' : 'dark'))}
          >
            {theme === 'dark' ? <IconSun size={17} /> : <IconMoon size={17} />}
          </button>
          <button type="button" className="btn-ghost" onClick={handleLogout} disabled={busy}>
            <IconLogOut size={16} />
            <span>Đăng xuất</span>
          </button>
        </div>
      </header>

      <div className="app-shell">
        <Sidebar
          cases={cases}
          currentId={current?.id ?? null}
          isAccountant={isAccountant}
          busy={busy}
          search={search}
          filter={filter}
          onSearchChange={setSearch}
          onFilterChange={setFilter}
          onRefresh={() => loadCases(session, current?.id)}
          onSelect={selectCase}
          onUseSample={useSample}
          onUploadFile={(file) => uploadFile(file, file.name)}
        />

        <main className="workspace-main">
          {!current ? (
            <div className="empty-state animate-in">
              <BrandMark size={44} />
              <h2>Chưa có hồ sơ nào</h2>
              <p>
                {isAccountant
                  ? 'Bấm “Mẫu INV-125 (PDF)” hoặc “Mẫu XML” ở thanh bên để bắt đầu đối soát ngay.'
                  : 'Hãy đăng nhập bằng tài khoản Kế toán để tạo và trình duyệt hồ sơ đầu tiên.'}
              </p>
            </div>
          ) : (
            <>
              <div className="animate-in">
                <div className="kicker mono">
                  Hồ sơ {current.id.slice(0, 8)} · Phiên bản {current.version}
                </div>
                <div className="row" style={{ marginTop: '0.3rem' }}>
                  <h1 className="case-title mono">
                    {current.fields?.number || 'Chưa rõ số hóa đơn'}
                  </h1>
                  <span className={`badge ${current.state}`}>
                    {labels[current.state] || current.state}
                  </span>
                </div>
              </div>

              {(() => {
                const stage =
                  current.state === 'closed'
                    ? 6
                    : current.state === 'submitted'
                      ? 5
                      : matched
                        ? 4
                        : current.confirmed
                          ? 3
                          : 2
                const steps = [
                  'Tiếp nhận',
                  'Xác nhận',
                  'Đối soát',
                  'Trình duyệt',
                  'Phê duyệt',
                ]
                return (
                  <div className="stepper animate-in" aria-label="Tiến trình xử lý hồ sơ">
                    {steps.map((label, idx) => {
                      const numStep = idx + 1
                      const cls =
                        numStep < stage
                          ? 'done'
                          : numStep === stage
                            ? 'active'
                            : ''
                      return (
                        <div key={label} className={`step-item ${cls}`}>
                          <span className="step-dot">{numStep < stage ? '✓' : numStep}</span>
                          <span className="step-label">{label}</span>
                          {idx < steps.length - 1 && (
                            <span
                              className={`step-line ${numStep < stage ? 'done' : ''}`}
                              aria-hidden="true"
                            />
                          )}
                        </div>
                      )
                    })}
                  </div>
                )
              })()}

              {current.errors?.length > 0 && (
                <div className="banner warn animate-in">
                  <IconAlertTriangle size={20} />
                  <div>
                    {current.errors.map((err, i) => (
                      <div key={i}>{err}</div>
                    ))}
                    {current.duplicate_of && (
                      <button
                        type="button"
                        style={{ marginTop: '0.55rem' }}
                        onClick={() => selectCase(current.duplicate_of!)}
                      >
                        Mở hồ sơ gốc
                      </button>
                    )}
                  </div>
                </div>
              )}

              {current.reason && (
                <div className="banner warn animate-in">
                  <IconAlertTriangle size={20} />
                  <div>
                    <strong>Ghi chú từ người duyệt:</strong> {current.reason}
                  </div>
                </div>
              )}

              {isEditing ? (
                <InvoiceEditor
                  invoice={current}
                  token={session.token}
                  save={(fields, reason) => performAction('confirm', { fields, reason })}
                  cancel={() => setEditing(false)}
                />
              ) : (
                <>
                  <section className="card animate-in">
                    <div className="meta-grid">
                      <div>
                        <small>Nhà cung cấp</small>
                        <strong className="mono">{current.fields?.supplier || '—'}</strong>
                      </div>
                      <div>
                        <small>Đơn mua hàng (PO)</small>
                        <strong className="mono">{current.fields?.po || '—'}</strong>
                      </div>
                      <div>
                        <small>Ngày lập</small>
                        <strong className="mono">{formatDate(current.fields?.date)}</strong>
                      </div>
                      <div>
                        <small>Ký hiệu</small>
                        <strong className="mono">{current.fields?.series || '—'}</strong>
                      </div>
                    </div>

                    <div className="actions" style={{ marginTop: '1.1rem' }}>
                      {(!run || selectedRun === current.runs.length - 1) && isAccountant && (
                        <>
                          {canEdit && current.confirmed && current.errors.length === 0 && (
                            <>
                              {matched && (
                                <button
                                  type="button"
                                  className="btn-primary"
                                  disabled={busy}
                                  onClick={() => performAction('submit')}
                                >
                                  Trình duyệt
                                </button>
                              )}
                              {canReceiveExtra && (
                                <button
                                  type="button"
                                  className="btn-sim"
                                  disabled={busy}
                                  onClick={() => setModalAction('receive')}
                                >
                                  Mô phỏng: +50 chiếc GR-03
                                </button>
                              )}
                              <button
                                type="button"
                                className={!matched ? 'btn-primary' : ''}
                                disabled={busy}
                                onClick={() => performAction('run')}
                              >
                                {isCurrentRun ? 'Đối soát lại' : 'Chạy đối soát'}
                              </button>
                            </>
                          )}
                          {canEdit && (
                            <button
                              type="button"
                              className={!current.confirmed ? 'btn-primary' : ''}
                              disabled={busy}
                              onClick={() => setEditing(true)}
                            >
                              Kiểm tra & sửa trường
                            </button>
                          )}
                        </>
                      )}

                      {!isAccountant && current.state === 'submitted' && (
                        <>
                          <button
                            type="button"
                            className="btn-primary"
                            disabled={busy}
                            onClick={() => setModalAction('close')}
                          >
                            Đóng hồ sơ
                          </button>
                          <button
                            type="button"
                            className="btn-danger"
                            disabled={busy}
                            onClick={() => setModalAction('return')}
                          >
                            Trả lại kế toán
                          </button>
                        </>
                      )}

                      <button type="button" onClick={() => setShowDoc((v) => !v)}>
                        <IconFileText size={16} />
                        <span>{showDoc ? 'Ẩn chứng từ gốc' : 'Xem chứng từ gốc'}</span>
                      </button>
                    </div>

                    {showDoc && (
                      <div style={{ marginTop: '1rem' }}>
                        <DocumentView id={current.id} token={session.token} />
                      </div>
                    )}

                    {current.state === 'processing' && (
                      <div className="banner info" style={{ marginTop: '1rem' }} role="status">
                        <div>
                          <strong>Đang đối soát và kiểm tra chứng từ…</strong>
                          {liveTools.length > 0 && (
                            <div className="actions" style={{ marginTop: '0.5rem' }}>
                              {liveTools.map((t) => (
                                <span key={t.slot} className="badge matched">
                                  {t.slot}. {toolLabels[t.tool] || t.tool}
                                </span>
                              ))}
                            </div>
                          )}
                        </div>
                      </div>
                    )}

                    {current.state === 'closed' && (
                      <div className="banner ok" style={{ marginTop: '1rem' }}>
                        Đã kết thúc điều tra. Không có lệnh thanh toán nào được tự động tạo.
                      </div>
                    )}

                    {run && !isCurrentRun && (
                      <div className="banner warn" style={{ marginTop: '1rem' }}>
                        Đang xem báo cáo lịch sử. Chuyển về lần mới nhất để thao tác tiếp.
                      </div>
                    )}
                  </section>

                  <ReconciliationReport
                    runs={current.runs}
                    index={selectedRun}
                    caseState={current.state}
                    change={setSelectedRun}
                  />

                  <details className="disclosure">
                    <summary>
                      <span>Nhật ký kiểm toán ({current.audit.length})</span>
                      <IconChevronDown size={16} className="chevron" />
                    </summary>
                    <div className="disclosure-body">
                      {[...current.audit].reverse().map((item, idx) => (
                        <div className="flat-row" key={idx}>
                          <div>
                            <strong>{verbs[item.action] || item.action}</strong> ·{' '}
                            {labels[item.actor] || item.actor}
                            {item.reason ? (
                              <div style={{ fontSize: '0.8rem', color: 'var(--muted)' }}>
                                {item.reason}
                              </div>
                            ) : null}
                          </div>
                          <span className="mono" style={{ fontSize: '0.78rem', color: 'var(--muted)' }}>
                            {new Date(item.created_at).toLocaleString('vi-VN')}
                          </span>
                        </div>
                      ))}
                    </div>
                  </details>
                </>
              )}
            </>
          )}
        </main>
      </div>

      {modalAction && (
        <DecisionModal
          action={modalAction}
          busy={busy}
          onConfirm={(reason) => {
            const act = modalAction
            setModalAction(null)
            performAction(act, { reason })
          }}
          onCancel={() => setModalAction(null)}
        />
      )}

      {toastText && (
        <div className="toast" role="status">
          {toastText}
        </div>
      )}
    </div>
  )
}
