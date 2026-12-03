<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Search, Star, MagicStick } from '@element-plus/icons-vue'
import { api, fmtPct, fmtNum, fmtMoney, upClass } from '../api'
import KLineChart from '../components/KLineChart.vue'
import LineChart from '../components/LineChart.vue'
import MdBox from '../components/MdBox.vue'

const route = useRoute()
const router = useRouter()

const code = ref(String(route.params.code || '600036'))
const kw = ref('')
const options = ref<any[]>([])
const snapshot = ref<any>(null)
const stock = ref<any>(null)
const period = ref<'day' | 'week' | 'month'>('day')
const kline = ref<any[]>([])
const intraday = ref<any[]>([])
const moneyflow = ref<any[]>([])
const backtest = ref<any>(null)
const loading = ref(false)

const intradayX = computed(() => intraday.value.map((i) => i.time))
const intradayPrice = computed(() => intraday.value.map((i) => i.price))
const intradayAvg = computed(() => intraday.value.map((i) => i.avg_price))
const mfX = computed(() => moneyflow.value.map((i) => i.date))
const mfMain = computed(() => moneyflow.value.map((i) => (i.main_net == null ? null : Math.round(i.main_net / 1e4))))
const mfSuper = computed(() => moneyflow.value.map((i) => (i.super_net == null ? null : Math.round(i.super_net / 1e4))))

async function search(q: string) {
  if (!q.trim()) { options.value = []; return }
  try {
    const r = await api.search(q.trim())
    options.value = r.items || []
  } catch (e) { options.value = [] }
}

async function load() {
  const c = code.value.trim()
  if (!/^\d{6}$/.test(c)) return
  loading.value = true
  snapshot.value = null
  stock.value = null
  backtest.value = null
  await Promise.all([
    api.snapshot(c).then((r) => (snapshot.value = r)).catch(() => {}),
    api.stock(c).then((r) => (stock.value = r)).catch(() => {}),
    api.kline(c, period.value, 160).then((r) => (kline.value = r.items || [])).catch(() => (kline.value = [])),
    api.intraday(c).then((r) => (intraday.value = r.items || [])).catch(() => (intraday.value = [])),
    api.moneyflow(c, 20).then((r) => (moneyflow.value = r.items || [])).catch(() => (moneyflow.value = []))
  ])
  loading.value = false
}

async function runBacktest() {
  try {
    backtest.value = await api.backtest(code.value, 250)
  } catch (e: any) {
    ElMessage.error(e.message)
  }
}

async function addWatch() {
  try {
    await api.addWatch(code.value)
    ElMessage.success('已加入自选')
  } catch (e: any) {
    ElMessage.error(e.message)
  }
}

function pick(item: any) {
  kw.value = ''
  options.value = []
  code.value = String(item.code).replace(/^(sh|sz|bj)/, '')
  router.replace(`/stock/${code.value}`)
}

watch(period, async () => {
  try {
    const r = await api.kline(code.value, period.value, 160)
    kline.value = r.items || []
  } catch (e) { /* ignore */ }
})
watch(() => route.params.code, (v) => {
  if (v && String(v) !== code.value) {
    code.value = String(v)
    load()
  }
})
onMounted(load)
</script>

<template>
  <div v-loading="loading">
    <div class="sf-card">
      <div class="sf-row">
        <el-autocomplete
          v-model="kw" :fetch-suggestions="(q: string, cb: any) => search(q).then(() => cb(options.map((o) => ({ value: o.name, ...o }))))"
          placeholder="搜索股票代码 / 名称" style="width: 300px" :trigger-on-focus="false" @select="pick">
          <template #prefix><el-icon><Search /></el-icon></template>
          <template #default="{ item }">
            <span>{{ item.name }} <span class="sf-muted">{{ item.code }}</span></span>
          </template>
        </el-autocomplete>
        <el-input v-model="code" style="width: 140px" placeholder="6 位代码" @keyup.enter="load" />
        <el-button type="primary" @click="load">查询</el-button>
        <div class="sf-spacer"></div>
        <el-button :icon="Star" @click="addWatch">加自选</el-button>
        <el-button :icon="MagicStick" type="primary" plain @click="router.push('/analysis')">去分析</el-button>
      </div>
    </div>

    <div v-if="snapshot" class="sf-card">
      <h4>
        <span>{{ snapshot.name }} <span class="sf-muted">{{ snapshot.code }}</span></span>
        <span class="sf-muted">{{ snapshot.time || '' }}</span>
      </h4>
      <div class="sf-grid cols-5">
        <div class="sf-index">
          <div class="name">现价</div>
          <div class="price" :class="upClass(snapshot.change_pct)">{{ snapshot.price == null ? '-' : Number(snapshot.price).toFixed(2) }}</div>
          <div class="chg" :class="upClass(snapshot.change_pct)">
            {{ snapshot.change == null ? '-' : (snapshot.change > 0 ? '+' : '') + Number(snapshot.change).toFixed(2) }}
            / {{ fmtPct(snapshot.change_pct) }}
          </div>
        </div>
        <div class="sf-index">
          <div class="name">今开 / 昨收</div>
          <div class="price" style="font-size: 17px">{{ fmtNum(snapshot.open) }} / {{ fmtNum(snapshot.prev_close) }}</div>
          <div class="chg sf-muted">最高 {{ fmtNum(snapshot.high) }} · 最低 {{ fmtNum(snapshot.low) }}</div>
        </div>
        <div class="sf-index">
          <div class="name">成交额 / 换手</div>
          <div class="price" style="font-size: 17px">{{ fmtMoney(Number(snapshot.amount) * 1e4) }}</div>
          <div class="chg sf-muted">换手 {{ fmtPct(snapshot.turnover_pct) }} · 量比 {{ fmtNum(snapshot.volume_ratio) }}</div>
        </div>
        <div class="sf-index">
          <div class="name">市值（总 / 流通）</div>
          <div class="price" style="font-size: 17px">{{ fmtNum(snapshot.total_mv, 0) }} 亿</div>
          <div class="chg sf-muted">流通 {{ fmtNum(snapshot.float_mv, 0) }} 亿</div>
        </div>
        <div class="sf-index">
          <div class="name">PE(TTM) / PB</div>
          <div class="price" style="font-size: 17px">{{ fmtNum(snapshot.pe_ttm) }} / {{ fmtNum(snapshot.pb) }}</div>
          <div class="chg sf-muted">涨停 {{ fmtNum(snapshot.limit_up) }} · 跌停 {{ fmtNum(snapshot.limit_down) }}</div>
        </div>
      </div>
    </div>

    <div class="sf-card">
      <h4>
        <span>K 线</span>
        <el-radio-group v-model="period" size="small">
          <el-radio-button label="day">日线</el-radio-button>
          <el-radio-button label="week">周线</el-radio-button>
          <el-radio-button label="month">月线</el-radio-button>
        </el-radio-group>
      </h4>
      <KLineChart v-if="kline.length" :items="kline" :height="380" />
      <el-empty v-else description="K 线数据暂不可用" :image-size="70" />
    </div>

    <div class="sf-grid cols-2">
      <div class="sf-card">
        <h4>当日分时</h4>
        <LineChart v-if="intraday.length" :x-data="intradayX"
          :series="[{ name: '价格', data: intradayPrice, color: '#38bdf8', area: true }, { name: '均价', data: intradayAvg, color: '#eab308' }]"
          :height="260" />
        <el-empty v-else description="分时数据暂不可用" :image-size="60" />
      </div>
      <div class="sf-card">
        <h4>主力资金流 <span class="sf-muted">（万元）</span></h4>
        <LineChart v-if="moneyflow.length" :x-data="mfX"
          :series="[{ name: '主力净流入', data: mfMain, color: '#f0433f', area: true }, { name: '超大单', data: mfSuper, color: '#6366f1' }]"
          :height="260" />
        <el-empty v-else description="资金流数据暂不可用" :image-size="60" />
      </div>
    </div>

    <div class="sf-grid cols-2">
      <div class="sf-card">
        <h4>个股新闻</h4>
        <MdBox :text="stock?.news" />
      </div>
      <div class="sf-card">
        <h4>
          <span>规则策略回测 <span class="sf-muted">（MA/MACD/RSI 规则评分，非 AI 决策；5 日 ±1%）</span></span>
          <el-button size="small" @click="runBacktest">运行回测</el-button>
        </h4>
        <div v-if="backtest && backtest.ok">
          <el-alert type="warning" :closable="false" title="历史规则回测结果仅描述历史样本表现，不是预测或未来收益保证；此回测不使用 AI 决策。" style="margin-bottom: 10px" />
          <div class="sf-row" style="margin-bottom: 10px">
            <el-tag type="info">规则评分信号 {{ backtest.stats?.n_judged ?? 0 }} 次</el-tag>
            <el-tag type="danger">历史信号命中率 {{ fmtPct(backtest.stats?.win_rate_pct) }}</el-tag>
            <el-tag type="warning">平均 5 日 {{ fmtPct(backtest.stats?.avg_ret_5d_pct) }}</el-tag>
            <el-tag>策略 {{ fmtPct(backtest.strategy_ret_pct) }} / 基准 {{ fmtPct(backtest.benchmark_ret_pct) }}</el-tag>
          </div>
          <el-table :data="(backtest.signals || []).slice(0, 10)" size="small" height="240">
            <el-table-column prop="date" label="日期" width="110" />
            <el-table-column prop="action" label="信号" width="70" />
            <el-table-column label="5日收益" width="100">
              <template #default="{ row }">
                <span :class="upClass(row.ret_5d)">{{ fmtPct(row.ret_5d) }}</span>
              </template>
            </el-table-column>
            <el-table-column prop="result" label="结果" width="70" />
          </el-table>
        </div>
        <el-empty v-else-if="backtest && !backtest.ok" :description="backtest.error || '回测失败'" :image-size="60" />
        <div v-else class="sf-muted">点击「运行回测」按当前代码计算（约数秒）。</div>
      </div>
    </div>
  </div>
</template>
