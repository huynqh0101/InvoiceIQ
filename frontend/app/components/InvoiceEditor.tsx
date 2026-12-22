'use client'

import { FormEvent, useState } from 'react'
import { DocumentView } from './DocumentView'
import { Fields, Invoice, num } from '../lib/types'

export function InvoiceEditor({
  invoice: c,
  token,
  save,
  cancel,
}: {
  invoice: Invoice
  token: string
  save: (fields: Fields, reason: string) => void
  cancel: () => void
}) {
  const f = c.fields
  const [rows, setRows] = useState(
    (f.lines?.length ? f.lines : [{}]).map((line, key) => ({ line, key })),
  )

  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const data = new FormData(e.currentTarget)
    const field = (k: string) => String(data.get(k) || '').trim()
    const lines = rows.map(({ key }) => ({
      sku: field('sku' + key),
      quantity: +field('quantity' + key),
      unit_price: +field('unit_price' + key),
      page: +field('page' + key),
    }))
    save(
      {
        supplier: field('supplier'),
        series: field('series'),
        number: field('number'),
        po: field('po'),
        date: field('date'),
        lines,
      },
      field('reason'),
    )
  }

  return (
    <section className="card animate-in">
      <div className="section-head">
        <div>
          <h2>Kiểm tra dữ liệu trích xuất</h2>
          <p>Đối chiếu từng trường với chứng từ gốc trước khi xác nhận.</p>
        </div>
      </div>
      <div className="split">
        <DocumentView id={c.id} token={token} />
        <form className="form-stack" onSubmit={submit}>
          <div className="field-row-2">
            <label>
              Nhà cung cấp
              <input required name="supplier" defaultValue={f.supplier || ''} />
            </label>
            <label>
              Đơn mua hàng (PO)
              <input required name="po" defaultValue={f.po || ''} />
            </label>
          </div>
          <div className="field-row-3">
            <label>
              Số hóa đơn
              <input required name="number" defaultValue={f.number || ''} />
            </label>
            <label>
              Ký hiệu
              <input required name="series" defaultValue={f.series || ''} />
            </label>
            <label>
              Ngày lập
              <input required name="date" type="date" defaultValue={f.date || ''} />
            </label>
          </div>

          <div className="divider" />

          {rows.map(({ line, key }) => {
            const rawPrice = (line as Record<string, number>).unit_price
            return (
              <div className="line-editor" key={key}>
                <div className="field-row-2">
                  <label>
                    Mã hàng
                    <input
                      name={'sku' + key}
                      required
                      defaultValue={(line as Record<string, string>).sku ?? ''}
                    />
                  </label>
                  <label>
                    Số lượng
                    <input
                      name={'quantity' + key}
                      required
                      type="number"
                      min={1}
                      defaultValue={(line as Record<string, number>).quantity ?? ''}
                    />
                  </label>
                  <label>
                    <span>
                      Đơn giá (VND)
                      {typeof rawPrice === 'number' && (
                        <span className="mono field-hint"> · {num(rawPrice)} đ</span>
                      )}
                    </span>
                    <input
                      name={'unit_price' + key}
                      required
                      type="number"
                      min={0}
                      defaultValue={rawPrice ?? ''}
                    />
                  </label>
                  <label>
                    Trang
                    <input
                      name={'page' + key}
                      required
                      type="number"
                      min={1}
                      defaultValue={(line as Record<string, number>).page ?? 1}
                    />
                  </label>
                </div>
                {rows.length > 1 && (
                  <div>
                    <button
                      className="btn-ghost"
                      type="button"
                      onClick={() => setRows(rows.filter((x) => x.key !== key))}
                    >
                      Bỏ dòng này
                    </button>
                  </div>
                )}
              </div>
            )
          })}

          <button
            className="btn-dashed"
            type="button"
            onClick={() => setRows([...rows, { key: Date.now(), line: {} }])}
          >
            + Thêm dòng hàng
          </button>

          <label>
            Lý do sửa dữ liệu (bắt buộc nếu có thay đổi)
            <textarea name="reason" rows={2} maxLength={500} />
          </label>

          <div className="actions">
            <button className="btn-primary">Xác nhận dữ liệu</button>
            {c.state !== 'new' && (
              <button type="button" onClick={cancel}>
                Hủy
              </button>
            )}
          </div>
        </form>
      </div>
    </section>
  )
}
