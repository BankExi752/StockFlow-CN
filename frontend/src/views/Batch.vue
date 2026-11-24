<script setup lang="ts">
import { computed, onUnmounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { api, fmtPct } from '../api'
import MdBox from '../components/MdBox.vue'

const router = useRouter()
const input = ref('600036\n000001\n600519')
const title = ref('')
const batch = ref<any>(null)
const submitting = ref(false)
const reportOpen = ref(false)
const reports = ref<any>(null)
const reportTicker = ref('')
let timer: any = null

const tickers = computed(() =>
  input.value.split(/[\s,，;；]+/).map((s) => s.trim()).filter((s) => /^\d{6}$/.test(s))
)

async function submit() {
  if (!tickers.value.length) return ElMessage.warning('没有有效的 6 位代码')
  submitting.value = true
  try {
    const r = await api.batch(tickers.value, title.value)
    if (r.invalid?.length) ElMessage.warning(`忽略无效代码：${r.invalid.join(', ')}`)
    const b = await api.batchStatus(r.batch_id)
    batch.value = b
    poll(r.batch_id)
  } catch (e: any) {
    ElMessage.error(e.message)
  }
  submitting.value = false
}

function poll(id: string) {
  stop()
  timer = setInterval(async () => {
    try {
      const b = await api.batchStatus(id)
      batch.value = b
      if (b.status === 'done') stop()
    } catch (e: any) {
      stop()
      ElMessage.error(e.message)
    }
  }, 3000)
}

function stop() {
  if (timer) { clearInterval(timer); timer = null }
}

async function openReport(row: any) {
  if (!row.task_id) return
  try {
    reports.value = await api.report(row.task_id)
    reportTicker.value = row.ticker
    reportOpen.value = true
  } catch (e: any) {
    ElMessage.error(e.message)
  }
}

const statusType = (s: string) =>
  s === 'done' ? 'success' : s === 'failed' ? 'danger' : s === 'running' ? 'primary' : 'info'

onUnmounted(stop)
</script>

<template>
  <div>
    <div class="sf-card">
      <h4>批量分析 <span class="sf-muted">（一次最多 10 只，超出截断；3 路并发）</span></h4>
      <el-input v-model="input" type="textarea" :rows="4" placeholder="每行一个 6 位代码，或用逗号/空格分隔" />
      <div class="sf-row" style="margin-top: 10px">
        <el-input v-model="title" placeholder="批次标题（可选）" style="width: 260px" />
        <el-tag type="info">{{ tickers.length }} 只有效</el-tag>
        <div class="sf-spacer"></div>
        <el-button type="primary" :loading="submitting" @click="submit">提交批量分析</el-button>
      </div>
    </div>

    <div v-if="batch" class="sf-card">
      <h4>
        <span>{{ batch.title }} <span class="sf-muted">{{ batch.batch_id }}</span></span>
        <el-tag :type="batch.status === 'done' ? 'success' : 'primary'">
          {{ batch.status === 'done' ? '已完成' : '进行中' }} {{ batch.done_count }}/{{ batch.items.length }}
        </el-tag>
      </h4>
      <el-table :data="batch.items" size="small" empty-text="暂无条目">
        <el-table-column prop="ticker" label="代码" width="90">
          <template #default="{ row }">
            <span class="sf-clickable" @click="router.push(`/stock/${row.ticker}`)">{{ row.ticker }}</span>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="100">
          <template #default="{ row }">
            <el-tag size="small" :type="statusType(row.status)">{{ row.status }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="action" label="决策" width="90">
          <template #default="{ row }">{{ row.action || '-' }}</template>
        </el-table-column>
        <el-table-column label="置信度" width="90">
          <template #default="{ row }">{{ row.confidence == null ? '-' : fmtPct(row.confidence * 100, 0) }}</template>
        </el-table-column>
        <el-table-column prop="error" label="错误" min-width="180" />
        <el-table-column label="操作" width="110">
          <template #default="{ row }">
            <el-button size="small" text type="primary" :disabled="!row.task_id" @click="openReport(row)">查看报告</el-button>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <el-dialog v-model="reportOpen" :title="`报告 · ${reportTicker}`" width="980px">
      <el-tabs v-if="reports">
        <el-tab-pane label="最终决策">
          <MdBox :text="reports.reports?.final_trade_decision" />
        </el-tab-pane>
        <el-tab-pane label="技术面"><MdBox :text="reports.reports?.market_report" /></el-tab-pane>
        <el-tab-pane label="基本面"><MdBox :text="reports.reports?.fundamentals_report" /></el-tab-pane>
        <el-tab-pane label="新闻"><MdBox :text="reports.reports?.news_report" /></el-tab-pane>
        <el-tab-pane label="情绪"><MdBox :text="reports.reports?.sentiment_report" /></el-tab-pane>
        <el-tab-pane label="研究经理"><MdBox :text="reports.reports?.investment_plan" /></el-tab-pane>
        <el-tab-pane label="交易员"><MdBox :text="reports.reports?.trader_investment_plan" /></el-tab-pane>
      </el-tabs>
    </el-dialog>
  </div>
</template>
