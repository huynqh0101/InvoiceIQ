'use client'

import {
  IconAlertTriangle,
  IconCheckCircle,
  IconChevronDown,
  IconClock,
  IconFileText,
} from './Icons'
import {
  Run,
  grMatchLabels,
  labels,
  num,
  poMatchLabels,
  toolLabels,
} from '../lib/types'

export function ReconciliationReport({
  runs,
  index,
  caseState,
  change,
}: {
  runs: Run[]
  index: number
  caseState: string
  change: (i: number) => void
}) {
  const run = runs[index]
  if (!run) return null
  const r = run.result
  const inv = r?.investigation
  const s = run.snapshot
  const previous = runs[index - 1]

  const invoiceTotal = (s.lines || []).reduce(
    (sum, item) => sum + item.quantity * item.unit_price,
    0,
  )
  const diffTotal = r?.lines.every((l) => typeof l.difference_vnd === 'number')
    ? r.lines.reduce((sum, l) => sum + (l.difference_vnd || 0), 0)
    : null
  const totalOrdered = (s.lines || []).reduce((sum, item) => sum + (item.ordered || 0), 0)
  const totalReceived = r?.lines.every((l) => typeof l.received === 'number')
    ? r.lines.reduce((sum, l) => sum + (l.received || 0), 0)
    : null
  const receivedPct =
    totalOrdered > 0 && totalReceived != null
      ? Math.min(100, Math.round((totalReceived / totalOrdered) * 100))
      : 0

  return (
    <div className="report-stack">
      {/* 3 Financial KPIs — no developer/internal step metrics */}
      <div className="kpi-strip">
        <div className="kpi-card">
          <span className="kpi-label">Giá trị hóa đơn</span>
          <span className="kpi-value mono">{num(invoiceTotal)} đ</span>
          <span className="kpi-sub">Trước thuế · {s.lines.length} dòng hàng</span>
        </div>

        <div className="kpi-card">
          <span className="kpi-label">Chênh lệch với kho</span>
          <span
            className="kpi-value mono"
            style={{
              color:
                diffTotal === 0
                  ? 'var(--accent)'
                  : diffTotal != null
                    ? 'var(--amber)'
                    : 'var(--muted)',
            }}
          >
            {diffTotal == null ? 'Chưa xác định' : `${num(diffTotal)} đ`}
          </span>
          <span className="kpi-sub">{labels[caseState] || caseState}</span>
        </div>

        <div className="kpi-card">
          <div className="row" style={{ gap: '0.4rem' }}>
            <span className="kpi-label">Tiến độ nhập kho</span>
            <span className="mono" style={{ fontSize: '0.78rem', color: 'var(--muted)' }}>
              {totalReceived == null ? '—' : `${receivedPct}%`}
            </span>
          </div>
          <span className="kpi-value mono">
            {totalReceived == null ? '—' : `${num(totalReceived)} / ${num(totalOrdered)}`}
          </span>
          <div className="progress-track">
            <div
              className={`progress-fill ${receivedPct >= 100 ? 'full' : 'warn'}`}
              style={{ width: `${receivedPct}%` }}
            />
          </div>
        </div>
      </div>

      {/* Main Reconciliation Card — flat, clean hairlines, zero nested card soup */}
      <section className="card animate-in">
        <div className="row">
          <div>
            <h2>Kết quả đối soát từng dòng</h2>
            <p className="mono" style={{ fontSize: '0.8rem', marginTop: '0.15rem' }}>
              {new Date(run.created_at).toLocaleString('vi-VN')}
            </p>
          </div>
          <div style={{ minWidth: 190 }}>
            <select
              aria-label="Lần đối soát"
              value={index}
              onChange={(e) => change(+e.target.value)}
            >
              {runs.map((item, i) => (
                <option key={item.id} value={i}>
                  Lần {i + 1} · {i === runs.length - 1 ? 'Mới nhất' : 'Lịch sử'}
                </option>
              ))}
            </select>
          </div>
        </div>

        {r && (
          <>
            <div
              className={`banner ${r.status === 'matched' ? 'ok' : 'warn'}`}
              style={{ marginTop: '1rem' }}
            >
              {r.status === 'matched' ? (
                <IconCheckCircle size={18} />
              ) : (
                <IconAlertTriangle size={18} />
              )}
              <div>
                <strong>
                  {r.status === 'review'
                    ? 'Có chênh lệch cần xác minh'
                    : labels[r.status] || r.status}
                </strong>
                {inv?.recommendation && (
                  <p style={{ color: 'inherit', opacity: 0.9, marginTop: '0.1rem' }}>
                    {inv.recommendation}
                  </p>
                )}
              </div>
            </div>

            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th className="left">Mã hàng</th>
                    <th className="left">Đối chiếu</th>
                    <th>Đặt mua</th>
                    <th>Hóa đơn</th>
                    {previous && <th>Kho lần trước</th>}
                    <th>Kho đã nhận</th>
                    <th>Lệch SL</th>
                    <th>Lệch tiền (đ)</th>
                  </tr>
                </thead>
                <tbody>
                  {r.lines.map((l) => {
                    const srcLine = s.lines.find((x) => x.sku === l.sku)
                    const prevLine = previous?.result?.lines.find((x) => x.sku === l.sku)
                    return (
                      <tr key={l.sku}>
                        <td className="left mono">
                          <strong>{l.sku}</strong>
                        </td>
                        <td className="left">
                          <div className="actions" style={{ gap: '0.35rem' }}>
                            {l.po_match && (
                              <span className={`badge ${l.po_match}`}>
                                {poMatchLabels[l.po_match] || l.po_match}
                              </span>
                            )}
                            {l.gr_match && (
                              <span className={`badge ${l.gr_match}`}>
                                {grMatchLabels[l.gr_match] || l.gr_match}
                              </span>
                            )}
                          </div>
                        </td>
                        <td className="mono">{num(srcLine?.ordered)}</td>
                        <td className="mono">{num(srcLine?.quantity)}</td>
                        {previous && <td className="mono">{num(prevLine?.received)}</td>}
                        <td className="mono">{num(l.received)}</td>
                        <td className="mono">{num(l.difference_qty)}</td>
                        <td className="mono">
                          <strong>{num(l.difference_vnd)}</strong>
                        </td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>

            <p style={{ fontSize: '0.78rem', marginTop: '0.55rem' }}>
              Đơn vị: VND trước thuế.
            </p>

            {/* Clean Single-Column Investigation Flow (no 2-col empty void!) */}
            {inv && (
              <div className="inv-section">
                <div className="row">
                  <h3>
                    Kết luận điều tra
                    {inv.manual && (
                      <span className="badge manual" style={{ marginLeft: '0.5rem' }}>
                        Cần kiểm tra thủ công
                      </span>
                    )}
                  </h3>
                  {inv.events && inv.events.length > 0 && (
                    <div className="step-trail">
                      {inv.events.map((ev) => (
                        <span key={ev.seq} className="trail-chip">
                          {ev.seq}. {toolLabels[ev.tool] || ev.tool}
                        </span>
                      ))}
                    </div>
                  )}
                </div>

                <p className="inv-summary">{inv.summary}</p>
                {inv.hypothesis && (
                  <p className="inv-meta">
                    <strong>Nhận định:</strong> {inv.hypothesis}
                  </p>
                )}

                <div className="flat-list">
                  {(inv.claims || []).map((claim, i) => (
                    <div className="flat-row" key={i}>
                      <span>{claim.text}</span>
                      <span className="source-chip mono">
                        {claim.source}
                        {claim.page ? ` · T${claim.page}` : ''}
                      </span>
                    </div>
                  ))}
                </div>

                {inv.missing && inv.missing.length > 0 && (
                  <div className="missing-box">
                    <strong>Cần xác minh thêm:</strong>
                    <ul>
                      {inv.missing.map((m, idx) => (
                        <li key={idx}>{m}</li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            )}
          </>
        )}
      </section>

      {/* Collapsible Source Evidence with visible rotating chevron */}
      <details className="disclosure">
        <summary>
          <span className="actions">
            <IconFileText size={16} />
            Chứng từ & phiếu nhập kho gốc · <span className="mono">{s.po}</span>
          </span>
          <IconChevronDown size={16} className="chevron" />
        </summary>
        <div className="disclosure-body">
          {s.lines.map((l) => (
            <div className="flat-row" key={l.sku}>
              <div>
                <strong className="mono">
                  {l.sku} · Trang {l.page}
                </strong>
                <div style={{ fontSize: '0.8rem', color: 'var(--muted)' }}>
                  Đơn giá PO {num(l.po_price)} đ · Hóa đơn {num(l.unit_price)} đ
                </div>
              </div>
              <div className="actions">
                {Object.entries(l.receipts || {}).map(([ref, count]) => {
                  const isNew =
                    previous &&
                    !previous.snapshot.lines.some((line) => line.receipts?.[ref] != null)
                  return (
                    <span
                      key={ref}
                      className={`badge mono ${isNew ? 'new-pulse' : 'matched'}`}
                    >
                      {ref} × {num(count)} {isNew ? '· Mới' : ''}
                    </span>
                  )
                })}
                {Object.keys(l.receipts || {}).length === 0 && (
                  <span className="badge missing_receipt">Chưa có phiếu kho</span>
                )}
              </div>
            </div>
          ))}
          {[...(s.emails || []), ...(s.policies || [])].map((item) => (
            <div className="flat-row" key={item.id}>
              <span>{item.text}</span>
              <span className="source-chip mono">{item.id}</span>
            </div>
          ))}
        </div>
      </details>

      {s.memory && s.memory.length > 0 && (
        <details className="disclosure">
          <summary>
            <span className="actions">
              <IconClock size={16} />
              Lịch sử nhà cung cấp ({s.memory.length} hồ sơ đã duyệt)
            </span>
            <IconChevronDown size={16} className="chevron" />
          </summary>
          <div className="disclosure-body">
            {s.memory.map((item) => (
              <div className="flat-row" key={`${item.case_id}-${item.action}`}>
                <span>
                  <strong className="mono">{item.invoice}</strong> ({item.po}) ·{' '}
                  {item.reason || 'Không ghi chú'}
                </span>
                <span className={`badge ${item.state}`}>
                  {labels[item.state] || item.state}
                </span>
              </div>
            ))}
          </div>
        </details>
      )}
    </div>
  )
}
