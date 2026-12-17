'use client'

import { FormEvent, useState } from 'react'
import { BrandMark, IconEye, IconEyeOff, IconMoon, IconSun } from './Icons'
import { Session, labels } from '../lib/types'

type Props = {
  theme: 'dark' | 'light'
  onToggleTheme: () => void
  onAuthenticated: (session: Session) => void
}

export function LoginView({ theme, onToggleTheme, onAuthenticated }: Props) {
  const [role, setRole] = useState<'accountant' | 'reviewer'>('accountant')
  const [username, setUsername] = useState('accountant')
  const [password, setPassword] = useState('demo-accountant')
  const [showPassword, setShowPassword] = useState(false)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function handleSubmit(e: FormEvent) {
    e.preventDefault()
    setError('')
    setBusy(true)
    try {
      const res = await fetch('/api/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ username, password }),
      })
      if (!res.ok) {
        const payload = await res.json().catch(() => ({}))
        throw new Error(payload.detail || 'Đăng nhập thất bại')
      }
      onAuthenticated((await res.json()) as Session)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Đăng nhập thất bại')
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="login-shell">
      <div className="login-container">
        <header className="login-top">
          <div className="brand-row">
            <BrandMark size={26} />
            <span>InvoiceIQ</span>
          </div>
          <button
            type="button"
            className="icon-btn"
            aria-label="Đổi giao diện sáng tối"
            onClick={onToggleTheme}
          >
            {theme === 'dark' ? <IconSun size={16} /> : <IconMoon size={16} />}
          </button>
        </header>

        <div className="login-grid">
          <div className="login-editorial animate-in">
            <span className="kicker">Đối soát hóa đơn đầu vào</span>
            <h1>Đối soát hóa đơn nhanh, có đủ chứng từ gốc.</h1>
            <p>
              Đối chiếu từng dòng hóa đơn với đơn mua hàng và phiếu nhập kho. Mọi khoản lệch
              đều dẫn thẳng về chứng từ gốc và lưu trọn lịch sử để người duyệt kiểm tra.
            </p>

            <div className="preview-card" aria-hidden="true">
              <div className="preview-row">
                <div>
                  <strong className="mono">INV-125 · PO-1024</strong>
                  <div className="preview-sub">Màn hình M01 · Nhà cung cấp SUP-001</div>
                </div>
                <span className="badge waiting">Thiếu 50 chiếc</span>
              </div>

              <div className="preview-metrics">
                <div className="preview-metric">
                  <small>Hóa đơn</small>
                  <strong className="mono">1.000</strong>
                </div>
                <div className="preview-metric">
                  <small>Kho đã nhận</small>
                  <strong className="mono">950</strong>
                </div>
                <div className="preview-metric">
                  <small>Chênh lệch</small>
                  <strong className="mono" style={{ color: 'var(--amber)' }}>
                    100.000.000 đ
                  </strong>
                </div>
              </div>

              <div>
                <div className="preview-row preview-sub">
                  <span>Phiếu kho GR-01 (600) · GR-02 (350)</span>
                  <span className="mono">95%</span>
                </div>
                <div className="progress-track">
                  <div className="progress-fill warn" style={{ width: '95%' }} />
                </div>
              </div>

              <div className="preview-note">
                <span>EMAIL-17 · Hẹn giao 50 chiếc còn lại ngày 25/12</span>
                <span className="mono">Chưa nhập kho</span>
              </div>
            </div>
          </div>

          <form className="login-card animate-in" onSubmit={handleSubmit}>
            <h2>Đăng nhập</h2>
            <p>Chọn vai trò để vào không gian làm việc.</p>

            <div className="role-switch" role="group" aria-label="Chọn vai trò">
              {(['accountant', 'reviewer'] as const).map((item) => (
                <button
                  key={item}
                  type="button"
                  aria-pressed={role === item}
                  onClick={() => {
                    setRole(item)
                    setUsername(item)
                    setPassword(`demo-${item}`)
                  }}
                >
                  {labels[item]}
                </button>
              ))}
            </div>

            <div className="form-stack">
              <label>
                Tài khoản
                <input
                  required
                  name="username"
                  autoComplete="username"
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                />
              </label>
              <label>
                Mật khẩu
                <div className="password-wrap">
                  <input
                    required
                    type={showPassword ? 'text' : 'password'}
                    name="password"
                    autoComplete="current-password"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                  />
                  <button
                    type="button"
                    className="password-toggle"
                    aria-label={showPassword ? 'Ẩn mật khẩu' : 'Hiện mật khẩu'}
                    onClick={() => setShowPassword((v) => !v)}
                  >
                    {showPassword ? <IconEyeOff size={15} /> : <IconEye size={15} />}
                  </button>
                </div>
              </label>
              {error && <p className="error-text">{error}</p>}
              <button className="btn-primary" disabled={busy} style={{ width: '100%' }}>
                {busy ? 'Đang đăng nhập…' : 'Vào không gian làm việc'}
              </button>
            </div>

            <p className="login-footnote">Tài khoản thử nghiệm đã được điền sẵn theo vai trò.</p>
          </form>
        </div>
      </div>
    </section>
  )
}
