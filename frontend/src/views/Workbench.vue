<script setup lang="ts">
import { onMounted, onUnmounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Refresh, Plus } from '@element-plus/icons-vue'
import { api, fmtPct, upClass, getToken } from '../api'

const router = useRouter()
const loading = ref(false)
const dash = ref<any>(null)
const overview = ref<any>(null)
const limitUp = ref<any>(null)
const watch = ref<any[]>([])
const updatedAt = ref('')
const newTicker = ref('')
let timer: any = null

async function loadAll(silent = false) {
  if (!silent) loading.value = true
  const tasks = [
    api.dashboard().then((r) => (dash.value = r)).catch((e) => ElMessage.error(`看板：${e.message}`)),
    api.marketOverview().then((r) => (overview.value = r)).catch(() => {}),
    api.limitUp().then((r) => (limitUp.value = r)).catch(() => {}),
    api.watchlist().then((r) => (watch.value = r.items || [])).catch(() => {})
  ]
  await Promise.all(tasks)
  updatedAt.value = new Date().toLocaleTimeString('zh-CN', { hour12: false })
  loading.value = false
}

async function addWatch() {
  const t = newTicker.value.trim()
  if (!/^\d{6}$/.test(t)) return ElMessage.warning('请输入 6 位股票代码')
  try {
    await api.addWatch(t)
    newTicker.value = ''
    ElMessage.success('已加入自选')
    const r = await api.watchlist()
    watch.value = r.items || []
  } catch (e: any) {
    ElMessage.error(e.message)
  }
}

const goStock = (code: string) => router.push(`/stock/${code}`)

onMounted(() => {
  loadAll()
  timer = setInterval(() => loadAll(true), 60000)
})
onUnmounted(() => clearInterval(timer))
</script>

<template>
  <div v-loading="loading">
    <div class="sf-card">
      <h4>
        <span>大盘指数与市场宽度 <span class="sf-muted">更新于 {{ updatedAt || '—' }}</span></span>
        <span class="sf-row">
          <el-input v-model="newTicker" size="small" placeholder="加自选，如 600036" style="width: 170px" @keyup.enter="addWatch" />
          <el-button size="small" :icon="Plus" @click="addWatch">自选</el-button>
          <el-button size="small" :icon="Refresh" @click="loadAll()">刷新</el-button>
        </span>
      </h4>

      <div v-if="dash?.indices?.length" class="sf-grid cols-3" style="margin-bottom: 14px">
        <div v-for="idx in dash.indices" :key="idx.code" class="sf-index">
          <div class="name">{{ idx.name }}</div>
          <div class="price">{{ Number(idx.price).toFixed(2) }}</div>
          <div class="chg" :class="upClass(idx.chg_pct)">
            {{ idx.chg_pct > 0 ? '+' : '' }}{{ fmtPct(idx.chg_pct) }}
            <span class="sf-muted">（{{ Number(idx.prev_close).toFixed(2) }}）</span>
          </div>
        </div>
      </div>
      <el-empty v-else description="指数数据暂不可用" :image-size="60" />

      <div class="sf-grid cols-4" style="margin-top: 6px">
        <div class="sf-index">
          <div class="name">上涨 / 下跌 / 平盘</div>
          <div class="price" style="font-size: 18px">
            <span class="up">{{ dash?.updown?.up ?? '-' }}</span>
            <span class="sf-muted"> / </span>
            <span class="down">{{ dash?.updown?.down ?? '-' }}</span>
            <span class="sf-muted"> / </span>
            <span>{{ dash?.updown?.flat ?? '-' }}</span>
          </div>
        </div>
        <div class="sf-index">
          <div class="name">涨停 / 跌停</div>
          <div class="price" style="font-size: 18px">
            <span class="up">{{ dash?.market_breadth?.limit_up_count ?? '-' }}</span>
            <span class="sf-muted"> / </span>
            <span class="down">{{ dash?.market_breadth?.limit_down_count ?? '-' }}</span>
          </div>
        </div>
        <div class="sf-index" style="grid-column: span 2">
          <div class="name">市况判读</div>
          <div class="sf-muted" style="margin-top: 6px; line-height: 1.6; max-height: 66px; overflow: auto">
            {{ overview?.regime || '（暂未获取）' }}
          </div>
        </div>
      </div>
    </div>

    <div class="sf-grid cols-2">
      <div class="sf-card">
        <h4>成交额榜</h4>
        <el-table :data="(dash?.hot_amount || []).slice(0, 10)" size="small" height="300">
          <el-table-column prop="name" label="名称" min-width="90" />
          <el-table-column label="代码" width="80">
            <template #default="{ row }">
              <span class="sf-clickable" @click="goStock(row.ticker)">{{ row.ticker }}</span>
            </template>
          </el-table-column>
          <el-table-column label="现价" width="80" align="right">
            <template #default="{ row }">{{ Number(row.price).toFixed(2) }}</template>
          </el-table-column>
          <el-table-column label="涨跌幅" width="90" align="right">
            <template #default="{ row }">
              <span :class="upClass(row.chg_pct)">{{ fmtPct(row.chg_pct) }}</span>
            </template>
          </el-table-column>
        </el-table>
      </div>

      <div class="sf-card">
        <h4>涨幅榜</h4>
        <el-table :data="(dash?.hot_gainers || []).slice(0, 10)" size="small" height="300">
          <el-table-column prop="name" label="名称" min-width="90" />
          <el-table-column label="代码" width="80">
            <template #default="{ row }">
              <span class="sf-clickable" @click="goStock(row.ticker)">{{ row.ticker }}</span>
            </template>
          </el-table-column>
          <el-table-column label="现价" width="80" align="right">
            <template #default="{ row }">{{ Number(row.price).toFixed(2) }}</template>
          </el-table-column>
          <el-table-column label="涨跌幅" width="90" align="right">
            <template #default="{ row }">
              <span :class="upClass(row.chg_pct)">{{ fmtPct(row.chg_pct) }}</span>
            </template>
          </el-table-column>
        </el-table>
      </div>
    </div>

    <div class="sf-grid cols-2">
      <div class="sf-card">
        <h4>行业板块涨幅</h4>
        <div v-if="dash?.boards?.length" class="sf-scroll" style="max-height: 300px">
          <div v-for="b in dash.boards" :key="b.code" style="margin-bottom: 8px">
            <div class="sf-row" style="justify-content: space-between">
              <span>{{ b.name }}</span>
              <span :class="upClass(b.chg_pct)">{{ fmtPct(b.chg_pct) }}</span>
            </div>
            <el-progress
              :percentage="Math.min(100, Math.abs(Number(b.chg_pct) || 0) * 8)"
              :show-text="false" :stroke-width="5"
              :color="Number(b.chg_pct) >= 0 ? '#f0433f' : '#22c55e'" />
          </div>
        </div>
        <el-empty v-else description="板块数据暂不可用" :image-size="60" />
      </div>

      <div class="sf-card">
        <h4>
          <span>我的自选</span>
          <el-button size="small" text @click="router.push('/watchlist')">管理</el-button>
        </h4>
        <el-table :data="watch" size="small" height="300">
          <el-table-column prop="ticker" label="代码" width="80">
            <template #default="{ row }">
              <span class="sf-clickable" @click="goStock(row.ticker)">{{ row.ticker }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="name" label="名称" min-width="90" />
          <el-table-column label="现价" width="80" align="right">
            <template #default="{ row }">{{ row.price == null ? '-' : Number(row.price).toFixed(2) }}</template>
          </el-table-column>
          <el-table-column label="涨跌幅" width="90" align="right">
            <template #default="{ row }">
              <span :class="upClass(row.chg_pct)">{{ fmtPct(row.chg_pct) }}</span>
            </template>
          </el-table-column>
        </el-table>
      </div>
    </div>

    <div class="sf-card">
      <h4>
        <span>涨停梯队 <span class="sf-muted">（{{ limitUp?.market_breadth?.limit_up_count ?? '-' }} 家涨停）</span></span>
        <el-button size="small" text @click="router.push('/screen')">用选股器找机会</el-button>
      </h4>
      <el-table :data="(limitUp?.items || []).slice(0, 20)" size="small" height="320" empty-text="非交易时段或暂无涨停数据">
        <el-table-column prop="code" label="代码" width="80" />
        <el-table-column prop="name" label="名称" min-width="90" />
        <el-table-column prop="days_ct" label="连板" width="80" />
        <el-table-column label="封单(亿)" width="90" align="right">
          <template #default="{ row }">{{ row.seal_amount == null ? '-' : Number(row.seal_amount).toFixed(2) }}</template>
        </el-table-column>
        <el-table-column label="涨幅" width="80" align="right">
          <template #default="{ row }">
            <span class="up">{{ fmtPct(row.chg_pct) }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="industry" label="行业" min-width="100" />
        <el-table-column prop="first_seal_time" label="首封" width="80" />
      </el-table>
    </div>

    <div class="sf-muted" style="text-align: center">
      数据源：腾讯行情 / 东方财富 / 新浪财经 · 仅供研究参考，不构成投资建议
    </div>
  </div>
</template>
