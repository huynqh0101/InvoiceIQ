'use client'

import { useEffect, useState } from 'react'
import { verbs } from '../lib/types'

export type ModalAction = 'close' | 'return' | 'receive'

export function DecisionModal({
  action,
  busy,
  onConfirm,
  onCancel,
}: {
  action: ModalAction
  busy: boolean
  onConfirm: (reason: string) => void
  onCancel: () => void
}) {
  const [reason, setReason] = useState('')

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onCancel()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onCancel])

  return (
    <div
      className="modal-backdrop"
      role="dialog"
      aria-modal="true"
      onClick={(e) => {
        if (e.target === e.currentTarget) onCancel()
      }}
    >
      <form
        className="modal-card form-stack"
        onSubmit={(e) => {
          e.preventDefault()
          onConfirm(reason.trim())
        }}
      >
        <h2>{verbs[action]}</h2>
        <p>
          {action === 'close'
            ? 'Kết thúc điều tra hồ sơ này. Thao tác không tạo lệnh thanh toán.'
            : action === 'return'
              ? 'Nêu rõ thông tin kế toán cần xác minh lại.'
              : 'Mô phỏng kho xác nhận thêm 50 chiếc (GR-03) và chạy đối soát lại.'}
        </p>
        {action === 'return' && (
          <label>
            Lý do trả lại
            <textarea
              required
              autoFocus
              rows={3}
              value={reason}
              onChange={(e) => setReason(e.target.value)}
            />
          </label>
        )}
        <div className="actions">
          <button className="btn-primary" disabled={busy}>
            Xác nhận
          </button>
          <button type="button" onClick={onCancel}>
            Hủy
          </button>
        </div>
      </form>
    </div>
  )
}
