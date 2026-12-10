const api = (process.env.INVOICEIQ_API_URL || 'http://127.0.0.1:8125').replace(/\/$/, '')
export default {
  devIndicators: false,
  async rewrites() {
    return [{ source: '/api/:path*', destination: api + '/api/:path*' }]
  }
}
