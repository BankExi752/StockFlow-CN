<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { api, fmtPct, fmtNum, fmtMoney } from '../api'
import KLineChart from '../components/KLineChart.vue'
import MdBox from '../components/MdBox.vue'

const router = useRouter()

const configured = ref(false)
const sessionInfo = ref<any>(null)
const ticker = ref('600036')
const depth = ref(3)
const analysts = ref<string[]>(['market', 'fundamentals', 'news', 'social'])
const tradeDate = ref('')

const submitting = ref(false)
const task = ref<any>(null)
const reports = ref<any>(null)
const kline = ref<any[]>([])
const history = ref<any[]>([])
const activeReport = ref('market_report')
const trace = ref<any>(null)
const traceOpen = ref(false)
let poll: any = null

// LLM 配置表单
const showConfig = ref(true)
const form = ref({ provider: 'glm', api_key: '', quick_model: '', deep_model: '' })
const savingCfg = ref(false)
const PROVIDERS: Record<string, { quick: string; deep: string }> = {
  glm: { quick: 'glm-4-flash', deep: 'glm-4-plus' },
  deepseek: { quick: 'deepseek-chat', deep: 'deepseek-reasoner' },
  openai: { quick: 'gpt-4o-mini', deep: 'gpt-4o' },
  qwen: { quick: 'qwen-plus', deep: 'qwen-max' },
  stepfun: { quick: 'step-3.5-flash', deep: 'step-5-preview' }
}
const HINTS: Record<string, string> = {
  glm: '智谱 key 可在 open.bigmodel.cn 免费申请，glm-4-flash 免费额度即可跑通全流程。',
  stepfun: '阶跃星辰 key 在 platform.stepfun.com 申请；step-5-preview 需对应额度与实名，额度不足时把深度模型换成 step-3.5-flash 也能跑通。',
  deepseek: 'DeepSeek key 在 platform.deepseek.com 申请。',
  openai: 'OpenAI key 在 platform.openai.com 申请。',
  qwen: '通义 key 在 bailian.console.aliyun.com 申请。'
}
const providerHint = computed(() => HINTS[form.value.provider] || '')
const quickHint = computed(() => `默认 ${PROVIDERS[form.value.provider]?.quick || ''}`)
const deepHint = computed(() => `默认 ${PROVIDERS[form.value.provider]?.deep || ''}`)
watch(() => form.value.provider, () => { form.value.quick_model = ''; form.value.deep_model = '' })

const REPORT_TITLES: Record<string, string> = {
  market_report: '技术面分析',
  fundamentals_report: '基本面分析',
  news_report: '新闻分析',
  sentiment_report: '市场情绪',
  investment_plan: '研究经理裁决',
  trader_investment_plan: '交易员方案',
  final_trade_decision: '最终决策全文',
  risk_factors_report: '风险因子'
}

const reportKeys = computed(() => {
  const r = reports.value?.reports || {}
  return Object.keys(REPORT_TITLES).filter((k) => r[k] && String(r[k]).length > 10)
})

const decision = computed(() => task.value?.decision || null)
const running = computed(() => task.value?.status === 'running')
const stepIndex = computed(() => {
  const steps = task.value?.steps || []
  return task.value?.status === 'done' ? 99 : steps.length
})

async function loadSession() {
  try {
    const s = await api.session()
    sessionInfo.value = s
    configured.value = !!s.configured
  } catch (e: any) {
    ElMessage.error(e.message)
  }
  try {
    const h = await api.history()
    history.value = h.items || []
  } catch (e) { /* 忽略 */ }
  try {
    // 已启用 Key 配置库时，表单直接跟着 active profile 的 provider 走
    const p = await api.profiles()
    const act = (p.items || []).find((i: any) => i.active)
    if (act && act.provider) form.value.provider = act.provider
  } catch (e) { /* 忽略 */ }
}

async function saveConfig() {
  if (!form.value.api_key) return ElMessage.warning('请填写 API Key')
  savingCfg.value = true
  try {
    await api.setLLMConfig({ ...form.value })
    configured.value = true
    showConfig.value = false
    ElMessage.success('已配置，仅保存在服务器内存')
  } catch (e: any) {
    ElMessage.error(e.message)
  }
  savingCfg.value = false
}

async function submit() {
  if (!/^\d{6}$/.test(ticker.value.trim())) return ElMessage.warning('请输入 6 位 A 股代码')
  if (!configured.value) { showConfig.value = true; return ElMessage.warning('请先配置 AI 引擎') }
  submitting.value = true
  reports.value = null
  trace.value = null
  try {
    const r = await api.analyze({
      ticker: ticker.value.trim(),
      depth: depth.value,
      analysts: analysts.value,
      trade_date: tradeDate.value || undefined
    })
    task.value = { task_id: r.task_id, status: 'running', steps: [], ticker: ticker.value.trim() }
    startPolling(r.task_id)
    loadKline(ticker.value.trim())
  } catch (e: any) {
    ElMessage.error(e.message)
  }
  submitting.value = false
}

function startPolling(id: string) {
  stopPolling()
  const started = Date.now()
  poll = setInterval(async () => {
    try {
      const t = await api.task(id)
      task.value = t
      if (t.status === 'done') {
        stopPolling()
        ElMessage.success('分析完成')
        await openReport(id)
        loadSession()
      } else if (t.status === 'failed') {
        stopPolling()
        ElMessage.error(t.error || '分析失败')
      } else if (Date.now() - started > 15 * 60 * 1000) {
        stopPolling()
        ElMessage.error('超时（>15 分钟），已停止轮询')
      }
    } catch (e: any) {
      stopPolling()
      ElMessage.error(`轮询失败：${e.message}`)
    }
  }, 2500)
}

function stopPolling() {
  if (poll) { clearInterval(poll); poll = null }
}

async function openReport(id: string) {
  try {
    const r = await api.report(id)
    reports.value = r
    if (!task.value?.decision && r.decision) {
      task.value = { ...(task.value || {}), status: 'done', decision: r.decision, ticker: r.ticker }
    }
    const keys = Object.keys(r.reports || {}).filter((k) => String(r.reports[k] || '').length > 10)
    activeReport.value = keys.includes('market_report') ? 'market_report' : (keys[0] || '')
    const t = await api.task(id).catch(() => null)
    if (t) task.value = { ...t, decision: t.decision || r.decision }
  } catch (e: any) {
    ElMessage.error(e.message)
  }
}

async function loadKline(code: string) {
  try {
    const r = await api.kline(code, 'day', 160)
    kline.value = r.items || []
  } catch (e) { kline.value = [] }
}

async function openTrace() {
  const id = task.value?.task_id
  if (!id) return
  try {
    trace.value = await api.trace(id)
    traceOpen.value = true
  } catch (e: any) {
    ElMessage.error(e.message)
  }
}

async function openHistory(item: any) {
  task.value = { task_id: item.task_id, status: 'done', ticker: item.ticker, decision: item }
  await openReport(item.task_id)
  await loadKline(item.ticker)
}

onMounted(loadSession)
onUnmounted(stopPolling)
</script>

<template>
  <div>
    <div v-if="!configured || showConfig" class="sf-card">
      <h4>
        <span>① 配置 AI 引擎 <span class="sf-muted">（key 只存在服务器内存，不落盘）</span></span>
        <el-button v-if="configured" size="small" text @click="showConfig = false">收起</el-button>
      </h4>
      <el-form :inline="true" label-width="88px">
        <el-form-item label="提供商">
          <el-select v-model="form.provider" style="width: 150px">
            <el-option label="智谱 GLM" value="glm" />
            <el-option label="DeepSeek" value="deepseek" />
            <el-option label="OpenAI" value="openai" />
            <el-option label="阿里通义" value="qwen" />
            <el-option label="阶跃星辰 StepFun" value="stepfun" />
          </el-select>
        </el-form-item>
        <el-form-item label="API Key">
          <el-input v-model="form.api_key" type="password" show-password placeholder="sk-..." style="width: 320px" />
        </el-form-item>
        <el-form-item label="快速模型">
          <el-input v-model="form.quick_model" :placeholder="quickHint" style="width: 170px" />
        </el-form-item>
        <el-form-item label="深度模型">
          <el-input v-model="form.deep_model" :placeholder="deepHint" style="width: 170px" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" :loading="savingCfg" @click="saveConfig">保存配置</el-button>
          <el-button text @click="router.push('/settings')">Key 配置库</el-button>
        </el-form-item>
      </el-form>
      <div class="sf-muted">{{ providerHint }}</div>
    </div>

    <div class="sf-card">
      <h4>
        <span>② 发起分析 <span class="sf-muted">（12 个智能体协作，约 2-5 分钟）</span></span>
        <el-tag v-if="!configured" type="warning" size="small">尚未配置 key</el-tag>
      </h4>
      <el-form :inline="true" label-width="76px">
        <el-form-item label="股票代码">
          <el-input v-model="ticker" placeholder="600036" style="width: 140px" @keyup.enter="submit" />
        </el-form-item>
        <el-form-item label="研究深度">
          <el-select v-model="depth" style="width: 130px">
            <el-option label="快速 (1)" :value="1" />
            <el-option label="基础 (2)" :value="2" />
            <el-option label="标准 (3)" :value="3" />
            <el-option label="深度 (4)" :value="4" />
            <el-option label="全面 (5)" :value="5" />
          </el-select>
        </el-form-item>
        <el-form-item label="交易日期">
          <el-input v-model="tradeDate" placeholder="留空=今天" style="width: 140px" />
        </el-form-item>
        <el-form-item label="分析师">
          <el-checkbox-group v-model="analysts">
            <el-checkbox value="market">技术面</el-checkbox>
            <el-checkbox value="fundamentals">基本面</el-checkbox>
            <el-checkbox value="news">新闻</el-checkbox>
            <el-checkbox value="social">情绪</el-checkbox>
          </el-checkbox-group>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" :loading="submitting || running" @click="submit">
            {{ running ? '分析中…' : '开始分析' }}
          </el-button>
        </el-form-item>
      </el-form>

      <el-steps v-if="task" :active="stepIndex" finish-status="success" align-center style="margin-top: 8px">
        <el-step title="数据准备" />
        <el-step title="分析师" />
        <el-step title="多空辩论" />
        <el-step title="研究经理" />
        <el-step title="交易员" />
        <el-step title="风险辩论" />
        <el-step title="最终裁决" />
      </el-steps>
      <div v-if="running" class="sf-muted" style="margin-top: 8px">
        当前环节：{{ task?.current_step || '排队中…' }}
      </div>
      <el-alert v-if="task?.status === 'failed'" type="error" :closable="false" :title="task.error || '分析失败'" style="margin-top: 10px" />
    </div>

    <div v-if="decision" class="sf-card">
      <h4>
        <span>③ 最终决策 · {{ task?.ticker }}</span>
        <el-button size="small" text @click="openTrace">查看链路追踪</el-button>
      </h4>
      <div class="sf-grid cols-4" style="margin-bottom: 10px">
        <div class="sf-index">
          <div class="name">操作建议</div>
          <div class="price" :class="decision.action === '买入' ? 'up' : decision.action === '卖出' ? 'down' : 'flat'">
            {{ decision.action }}
          </div>
        </div>
        <div class="sf-index">
          <div class="name">AI 自评信心（非胜率）</div>
          <div class="price">{{ fmtPct((decision.confidence || 0) * 100, 0) }}</div>
          <el-progress :percentage="Math.round((decision.confidence || 0) * 100)" :show-text="false" :stroke-width="6" />
        </div>
        <div class="sf-index">
          <div class="name">风险评分</div>
          <div class="price">{{ fmtPct((decision.risk_score || 0) * 100, 0) }}</div>
          <el-progress :percentage="Math.round((decision.risk_score || 0) * 100)" :show-text="false" :stroke-width="6" color="#f0433f" />
        </div>
        <div class="sf-index">
          <div class="name">投票支持率（有效票 / 尝试票）</div>
          <div class="price">{{ decision.agreement == null ? '-' : fmtPct(decision.agreement * 100, 0) }}</div>
          <el-progress v-if="decision.agreement != null" :percentage="Math.round(decision.agreement * 100)" :show-text="false" :stroke-width="6" color="#6366f1" />
          <div class="sf-muted">{{ decision.valid_samples ?? '-' }} / {{ decision.attempted_samples ?? '-' }} 票</div>
        </div>
      </div>
      <div class="sf-row" style="margin-bottom: 8px">
        <el-tag v-if="decision.target_price" type="info">目标价 {{ decision.target_price }}</el-tag>
        <el-tag v-if="decision.suggested_position" type="info">{{ decision.suggested_position }}</el-tag>
        <el-tag v-if="decision.low_confidence_flag" type="warning">低置信度信号</el-tag>
        <el-tag v-if="decision.decision_uncertain" type="warning">决策不确定：部分投票样本无效</el-tag>
        <el-tag v-if="decision.trend_guard_status === 'unavailable'" type="info">趋势保护检查不可用</el-tag>
        <span v-if="decision.attempted_samples != null" class="sf-muted">
          尝试 {{ decision.attempted_samples }} · 有效 {{ decision.valid_samples ?? 0 }} · 失败 {{ decision.failed_samples ?? 0 }} · 降级 {{ decision.degraded_samples ?? 0 }}
        </span>
      </div>
      <div class="sf-md">{{ decision.reasoning }}</div>
    </div>

    <div v-if="kline.length" class="sf-card">
      <h4>④ 行情走势</h4>
      <KLineChart :items="kline" :height="360" />
    </div>

    <div v-if="reportKeys.length" class="sf-card">
      <h4>⑤ 完整分析报告</h4>
      <el-tabs v-model="activeReport">
        <el-tab-pane v-for="k in reportKeys" :key="k" :label="REPORT_TITLES[k]" :name="k">
          <MdBox :text="reports?.reports?.[k]" />
        </el-tab-pane>
      </el-tabs>
    </div>

    <div v-if="reports?.debate && (reports.debate.invest?.length || reports.debate.risk?.length)" class="sf-card">
      <h4>⑥ 辩论记录</h4>
      <el-tabs>
        <el-tab-pane label="多空辩论">
          <div v-for="(d, i) in reports.debate.invest" :key="i" class="sf-card" style="margin-bottom: 8px">
            <el-tag :type="d.side === 'Bull' ? 'danger' : 'success'" size="small">
              {{ d.side === 'Bull' ? '多方' : '空方' }} · 第 {{ d.round }} 轮
            </el-tag>
            <div class="sf-md" style="margin-top: 8px">{{ d.text }}</div>
          </div>
        </el-tab-pane>
        <el-tab-pane label="风险辩论">
          <div v-for="(d, i) in reports.debate.risk" :key="i" class="sf-card" style="margin-bottom: 8px">
            <el-tag size="small">{{ d.side }} · 第 {{ d.round }} 轮</el-tag>
            <div class="sf-md" style="margin-top: 8px">{{ d.text }}</div>
          </div>
        </el-tab-pane>
      </el-tabs>
    </div>

    <div class="sf-card">
      <h4>历史决策 <span class="sf-muted">（仅本链接可见，最多 200 条）</span></h4>
      <el-table :data="history" size="small" height="300" empty-text="还没有分析记录">
        <el-table-column prop="created_at" label="时间" width="170" />
        <el-table-column prop="ticker" label="股票" width="90" />
        <el-table-column label="决策" width="80">
          <template #default="{ row }">
            <el-tag size="small" :type="row.action === '买入' ? 'danger' : row.action === '卖出' ? 'success' : 'warning'">
              {{ row.action }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="置信度" width="90">
          <template #default="{ row }">{{ fmtPct((row.confidence || 0) * 100, 0) }}</template>
        </el-table-column>
        <el-table-column prop="trade_date" label="交易日" width="110" />
        <el-table-column label="" width="80">
          <template #default="{ row }">
            <el-button size="small" text type="primary" @click="openHistory(row)">回看</el-button>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <el-dialog v-model="traceOpen" title="链路追踪" width="900px">
      <div v-if="trace">
        <div class="sf-muted" style="margin-bottom: 10px">{{ trace.note }}</div>
        <el-table :data="trace.steps" size="small" max-height="520">
          <el-table-column prop="at" label="时刻" width="90" />
          <el-table-column prop="name" label="环节" width="150" />
          <el-table-column label="耗时" width="90">
            <template #default="{ row }">{{ row.duration_ms == null ? '-' : row.duration_ms + ' ms' }}</template>
          </el-table-column>
          <el-table-column label="产出" min-width="300">
            <template #default="{ row }">
              <span class="sf-muted">{{ (row.raw_output || '').slice(0, 120) }}{{ (row.raw_output || '').length > 120 ? '…' : '' }}</span>
            </template>
          </el-table-column>
        </el-table>
      </div>
    </el-dialog>
  </div>
</template>
