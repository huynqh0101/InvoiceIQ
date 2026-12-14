export type Session = { role: 'accountant' | 'reviewer'; token: string }

export type Item = {
  sku: string
  quantity: number
  unit_price: number
  page: number
  ordered?: number
  po_price?: number
  receipts?: Record<string, number>
}

export type Fields = {
  supplier: string
  series: string
  number: string
  date: string
  po: string
  lines: Item[]
}

export type Source = { id: string; text: string }

export type ToolEvent = {
  seq: number
  tool: string
  attempt: number
  status: 'ok' | 'retryable_error' | 'budget_blocked'
  latency_ms: number
  result_count: number | null
}

export type Claim = {
  text: string
  source: string
  sku?: string
  page?: number
  value?: number
}

export type RunLineResult = {
  sku: string
  status?: string
  po_match?: string
  gr_match?: string
  received: number | null
  remaining?: number | null
  difference_qty: number | null
  difference_vnd: number | null
  price_delta?: number
  receipt_refs?: string[]
}

export type Run = {
  id: string
  status: string
  tool_count: number
  created_at: string
  snapshot: Fields & {
    memory?: { case_id: string; invoice: string; po: string; state: string; action: string; reason: string }[]
    emails?: Source[]
    policies?: Source[]
  }
  result?: {
    status: string
    lines: RunLineResult[]
    investigation?: {
      summary: string
      claims: Claim[]
      manual: boolean
      mode?: string
      tools?: string[]
      events?: ToolEvent[]
      latency_ms?: number
      cost_usd?: number | null
      missing?: string[]
      hypothesis?: string
      recommendation?: string
    }
  }
}

export type Invoice = {
  id: string
  version: number
  state: string
  fields: Fields
  errors: string[]
  duplicate_of?: string
  reason?: string
  confirmed: boolean
  received_extra: boolean
  current_run_id: string | null
  runs: Run[]
  audit: { actor: string; action: string; reason: string; created_at: string }[]
  revisions?: { fields: Fields; actor: string; version: number; reason: string }[]
}

export const num = (n?: number | null) =>
  typeof n !== 'number' ? '—' : n.toLocaleString('vi-VN')

export const formatDate = (iso?: string | null) => {
  if (!iso) return '—'
  const parts = iso.split('-')
  if (parts.length === 3) return `${parts[2]}/${parts[1]}/${parts[0]}`
  return iso
}

export const labels: Record<string, string> = {
  new: 'Mới nhận',
  manual: 'Kiểm tra thủ công',
  processing: 'Đang đối soát',
  waiting: 'Chờ bổ sung',
  review: 'Chờ kế toán xem',
  submitted: 'Chờ duyệt',
  closed: 'Đã đóng',
  returned: 'Đã trả lại',
  matched: 'Đã khớp',
  timeout: 'Kho chưa phản hồi',
  missing_receipt: 'Chưa tìm thấy phiếu',
  queued: 'Đang chờ',
  running: 'Đang chạy',
  failed: 'Lỗi xử lý',
  done: 'Hoàn thành',
  reviewer: 'Người duyệt',
  accountant: 'Kế toán',
}

export const poMatchLabels: Record<string, string> = {
  matched: 'Khớp PO',
  partial: 'Hóa đơn 1 phần PO',
  over_ordered: 'Vượt đơn đặt hàng',
  price_mismatch: 'Lệch đơn giá PO',
}

export const grMatchLabels: Record<string, string> = {
  matched: 'Khớp kho',
  short: 'Kho nhận thiếu',
  over: 'Kho nhận dư',
  missing_receipt: 'Chưa có phiếu kho',
  timeout: 'Kho chưa phản hồi',
}

export const toolLabels: Record<string, string> = {
  read_documents: 'Đối chiếu đơn mua hàng & phiếu kho',
  search_emails: 'Kiểm tra thư hẹn giao hàng',
  read_policies: 'Tra cứu quy định đối soát',
}

export const modeLabels: Record<string, string> = {
  offline: 'Kiểm tra theo quy tắc',
  llm: 'Trợ lý chọn bước tra cứu',
  offline_fallback: 'Kiểm tra dự phòng',
  skipped: 'Không cần tra cứu thêm',
}

export const verbs: Record<string, string> = {
  upload: 'Tiếp nhận chứng từ',
  confirm: 'Xác nhận dữ liệu',
  run: 'Đối soát',
  receive: 'Bổ sung GR-03',
  close: 'Đóng hồ sơ',
  return: 'Trả lại',
  submit: 'Trình duyệt',
  denied: 'Từ chối truy cập',
}
