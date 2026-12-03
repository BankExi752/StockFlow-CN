// StockFlow-CN 前端 API 客户端（同源 /api，token 走 localStorage + URL）
// 契约来源：webapp/server.py、library.py、scheduler.py、screen.py、prefs.py、trace.py、ops.py

export type Json = Record<string, any>

const TOKEN_KEY = 'sf_token'

export class ApiError extends Error {
  status: number
  detail: any
  constructor(status: number, detail: any, message: string) {
    super(message)
    this.status = status
    this.detail = detail
  }
}

let TOKEN = ''

export function getToken(): string {
  return TOKEN
}

function pickUrlToken(): string {
  // 兼容 ?token=xxx 与 #/path?token=xxx 两种形式
  const fromSearch = new URLSearchParams(location.search).get('token')
  if (fromSearch) return fromSearch
  const h = location.hash || ''
  const qi = h.indexOf('?')
  if (qi >= 0) {
    const t = new URLSearchParams(h.slice(qi + 1)).get('token')
    if (t) return t
  }
  return ''
}

export function setToken(t: string) {
  TOKEN = t
  try {
    localStorage.setItem(TOKEN_KEY, t)
  } catch (e) { /* 隐私模式下忽略 */ }
}

function detailText(detail: any): string {
  if (!detail) return '请求失败'
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    return detail.map((d: any) => `${(d.loc || []).join('.')}: ${d.msg}`).join('；')
  }
  return JSON.stringify(detail)
}

async function raw(method: string, path: string, body?: any, init?: RequestInit): Promise<any> {
  const opts: RequestInit = { method, ...init }
  if (body !== undefined) {
    opts.headers = { 'Content-Type': 'application/json', ...(opts.headers || {}) }
    opts.body = JSON.stringify(body)
  }
  const res = await fetch(path, opts)
  const ct = res.headers.get('content-type') || ''
  if (res.ok) {
    if (ct.includes('application/json')) return res.json()
    return res.text()
  }
  let payload: any = null
  try {
    payload = ct.includes('application/json') ? await res.json() : await res.text()
  } catch (e) { payload = null }
  const detail = payload && typeof payload === 'object' && 'detail' in payload ? payload.detail : payload
  throw new ApiError(res.status, detail, detailText(detail))
}

// 会话过期（404 会话不存在）时自动重建 token 并重试一次
async function call(method: string, path: string, body?: any, retried = false): Promise<any> {
  try {
    return await raw(method, path, body)
  } catch (e: any) {
    const expired = e instanceof ApiError && e.status === 404 &&
      String(e.message).includes('会话')
    if (expired && !retried) {
      const old = getToken()
      const r = await raw('POST', '/api/session')
      setToken(r.token)
      const np = old ? path.split(old).join(r.token) : path
      return call(method, np, body, true)
    }
    throw e
  }
}

export async function ensureToken(force = false): Promise<string> {
  if (TOKEN && !force) return TOKEN
  const fromUrl = pickUrlToken()
  if (fromUrl) {
    setToken(fromUrl)
    return fromUrl
  }
  try {
    const saved = localStorage.getItem(TOKEN_KEY)
    if (saved) {
      TOKEN = saved
      return saved
    }
  } catch (e) { /* ignore */ }
  const r = await raw('POST', '/api/session')
  setToken(r.token)
  return r.token
}

const q = (params: Record<string, any>) => {
  const sp = new URLSearchParams()
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== '') sp.set(k, String(v))
  })
  const s = sp.toString()
  return s ? `?${s}` : ''
}

export const api = {
  // ---------- 会话 ----------
  createSession: () => raw('POST', '/api/session'),
  session: () => call('GET', `/api/session/${getToken()}`),
  setLLMConfig: (b: Json) => call('POST', `/api/session/${getToken()}/llm-config`, b),
  resetSession: () => call('POST', `/api/session/${getToken()}/reset`),
  // 清空后服务端签发新 token：换掉本地 token，老链接彻底作废
  adoptToken: (t: string) => setToken(t),
  meta: () => raw('GET', '/api/meta'),

  // ---------- Key 配置库 ----------
  profiles: () => call('GET', `/api/llm-profiles/${getToken()}`),
  addProfile: (b: Json) => call('POST', `/api/llm-profiles/${getToken()}`, b),
  activateProfile: (id: string) => call('POST', `/api/llm-profiles/${getToken()}/${id}/activate`),
  deleteProfile: (id: string) => call('DELETE', `/api/llm-profiles/${getToken()}/${id}`),

  // ---------- 分析 ----------
  analyze: (b: Json) => call('POST', `/api/analyze/${getToken()}`, b),
  task: (id: string) => call('GET', `/api/task/${getToken()}/${id}`),
  report: (id: string) => call('GET', `/api/report/${getToken()}/${id}`),
  trace: (id: string) => call('GET', `/api/tasks/${getToken()}/${id}/trace`),
  history: () => call('GET', `/api/history/${getToken()}`),

  // ---------- 行情（公开） ----------
  quote: (ticker: string) => raw('GET', `/api/quote/${encodeURIComponent(ticker)}`),
  marketOverview: () => raw('GET', '/api/market-overview'),
  dashboard: () => raw('GET', '/api/dashboard'),
  limitUp: () => raw('GET', '/api/limit-up'),
  stock: (code: string) => raw('GET', `/api/stock/${encodeURIComponent(code)}`),
  kline: (code: string, period = 'day', limit = 160) =>
    raw('GET', `/api/kline/${encodeURIComponent(code)}${q({ period, limit })}`),
  intraday: (code: string) => raw('GET', `/api/intraday/${encodeURIComponent(code)}`),
  snapshot: (code: string) => raw('GET', `/api/snapshot/${encodeURIComponent(code)}`),
  moneyflow: (code: string, days = 20) =>
    raw('GET', `/api/moneyflow/${encodeURIComponent(code)}${q({ days })}`),
  search: (kw: string) => raw('GET', `/api/search${q({ q: kw })}`),
  backtest: (code: string, days = 250) =>
    raw('GET', `/api/backtest/${encodeURIComponent(code)}${q({ days })}`),

  // ---------- 自选 ----------
  watchlist: () => call('GET', `/api/watchlist/${getToken()}`),
  addWatch: (ticker: string) => call('POST', `/api/watchlist/${getToken()}`, { ticker }),
  delWatch: (ticker: string) =>
    call('DELETE', `/api/watchlist/${getToken()}/${encodeURIComponent(ticker)}`),

  // ---------- 批量 ----------
  batch: (tickers: string[], title = '') =>
    call('POST', `/api/batch/${getToken()}`, { tickers, title }),
  batchStatus: (id: string) => call('GET', `/api/batch/${getToken()}/${id}`),

  // ---------- 模拟盘 ----------
  paper: () => call('GET', `/api/paper/${getToken()}`),
  order: (b: Json) => call('POST', `/api/paper/${getToken()}/order`, b),
  paperTrack: () => call('GET', `/api/paper/${getToken()}/track`),
  accuracy: () => call('GET', `/api/paper/${getToken()}/accuracy`),
  liveBaseline: () => call('GET', `/api/paper/${getToken()}/live-baseline`),

  // ---------- 选股 ----------
  screen: (p: Json) => call('GET', `/api/screen${q({ token: getToken(), ...p })}`),

  // ---------- 定时任务 ----------
  jobs: () => call('GET', `/api/schedule/jobs${q({ token: getToken() })}`),
  createJob: (b: Json) => call('POST', `/api/schedule/jobs${q({ token: getToken() })}`, b),
  updateJob: (id: string, b: Json) =>
    call('PUT', `/api/schedule/jobs/${id}${q({ token: getToken() })}`, b),
  deleteJob: (id: string) =>
    call('DELETE', `/api/schedule/jobs/${id}${q({ token: getToken() })}`),
  runJob: (id: string) =>
    call('POST', `/api/schedule/jobs/${id}/run-now${q({ token: getToken() })}`),
  runs: (jobId?: string, limit = 50) =>
    call('GET', `/api/schedule/runs${q({ token: getToken(), job_id: jobId, limit })}`),

  // ---------- 资料库（免 token） ----------
  library: (kw = '') => raw('GET', `/api/library${q({ q: kw })}`),
  doc: (slug: string) => raw('GET', `/api/library/${slug.split('/').map(encodeURIComponent).join('/')}`),
  saveDoc: (b: Json) => call('POST', `/api/library${q({ token: getToken() })}`, b),
  deleteDoc: (slug: string) =>
    call('DELETE', `/api/library/${slug.split('/').map(encodeURIComponent).join('/')}${q({ token: getToken() })}`),

  // ---------- 偏好 ----------
  prefs: () => call('GET', `/api/prefs${q({ token: getToken() })}`),
  savePrefs: (b: Json) => call('POST', `/api/prefs${q({ token: getToken() })}`, b),

  // ---------- 运维 ----------
  cacheStats: () => call('GET', `/api/cache/stats${q({ token: getToken() })}`),
  cacheCleanup: (days: number, dryRun: boolean) =>
    call('POST', `/api/cache/cleanup${q({ token: getToken() })}`, { days, dry_run: dryRun }),
  logs: () => call('GET', `/api/logs${q({ token: getToken() })}`),
  logContent: (name: string, p: Json = {}) =>
    call('GET', `/api/logs/${encodeURIComponent(name)}${q({ token: getToken(), ...p })}`),
}

export const fmtPct = (v: any, digits = 2): string => {
  if (v === null || v === undefined || v === '' || Number.isNaN(Number(v))) return '-'
  return `${Number(v).toFixed(digits)}%`
}
export const fmtNum = (v: any, digits = 2): string => {
  if (v === null || v === undefined || v === '' || Number.isNaN(Number(v))) return '-'
  return Number(v).toFixed(digits)
}
export const fmtBytes = (v: any): string => {
  const n = Number(v)
  if (!Number.isFinite(n)) return '-'
  if (n >= 1024 * 1024) return `${(n / 1024 / 1024).toFixed(2)} MB`
  if (n >= 1024) return `${(n / 1024).toFixed(1)} KB`
  return `${n.toFixed(0)} B`
}
export const fmtMoney = (v: any): string => {
  const n = Number(v)
  if (!Number.isFinite(n)) return '-'
  if (Math.abs(n) >= 1e8) return `${(n / 1e8).toFixed(2)} 亿`
  if (Math.abs(n) >= 1e4) return `${(n / 1e4).toFixed(2)} 万`
  return n.toFixed(2)
}
export const upClass = (v: any): string => {
  const n = Number(v)
  if (!Number.isFinite(n) || n === 0) return 'flat'
  return n > 0 ? 'up' : 'down'
}
