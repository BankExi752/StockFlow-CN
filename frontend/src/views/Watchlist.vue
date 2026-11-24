<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, Refresh } from '@element-plus/icons-vue'
import { api, fmtPct, upClass } from '../api'

const router = useRouter()
const items = ref<any[]>([])
const loading = ref(false)
const ticker = ref('')

async function load() {
  loading.value = true
  try {
    const r = await api.watchlist()
    items.value = r.items || []
  } catch (e: any) {
    ElMessage.error(e.message)
  }
  loading.value = false
}

async function add() {
  const t = ticker.value.trim()
  if (!/^\d{6}$/.test(t)) return ElMessage.warning('请输入 6 位股票代码')
  try {
    const r = await api.addWatch(t)
    ElMessage.success(r.dup ? '已在自选中' : '已添加')
    ticker.value = ''
    load()
  } catch (e: any) {
    ElMessage.error(e.message)
  }
}

async function remove(t: string) {
  try {
    await ElMessageBox.confirm(`从自选移除 ${t}？`, '确认', { type: 'warning' })
  } catch (e) { return }
  try {
    await api.delWatch(t)
    ElMessage.success('已移除')
    load()
  } catch (e: any) {
    ElMessage.error(e.message)
  }
}

onMounted(load)
</script>

<template>
  <div class="sf-card">
    <h4>
      <span>自选股 <span class="sf-muted">（上限 50 只，超出静默丢弃最旧）</span></span>
      <span class="sf-row">
        <el-input v-model="ticker" size="small" placeholder="6 位代码" style="width: 130px" @keyup.enter="add" />
        <el-button size="small" :icon="Plus" @click="add">添加</el-button>
        <el-button size="small" :icon="Refresh" @click="load">刷新</el-button>
      </span>
    </h4>

    <el-table v-loading="loading" :data="items" empty-text="还没有自选股" size="default">
      <el-table-column prop="ticker" label="代码" width="100">
        <template #default="{ row }">
          <span class="sf-clickable" @click="router.push(`/stock/${row.ticker}`)">{{ row.ticker }}</span>
        </template>
      </el-table-column>
      <el-table-column prop="name" label="名称" min-width="120">
        <template #default="{ row }">{{ row.name || '-' }}</template>
      </el-table-column>
      <el-table-column label="现价" width="110" align="right">
        <template #default="{ row }">{{ row.price == null ? '-' : Number(row.price).toFixed(2) }}</template>
      </el-table-column>
      <el-table-column label="涨跌幅" width="110" align="right">
        <template #default="{ row }">
          <span :class="upClass(row.chg_pct)">{{ fmtPct(row.chg_pct) }}</span>
        </template>
      </el-table-column>
      <el-table-column prop="added_at" label="加入时间" width="180" />
      <el-table-column label="操作" width="200">
        <template #default="{ row }">
          <el-button size="small" text type="primary" @click="router.push(`/stock/${row.ticker}`)">详情</el-button>
          <el-button size="small" text @click="router.push('/analysis')">分析</el-button>
          <el-button size="small" text type="danger" @click="remove(row.ticker)">移除</el-button>
        </template>
      </el-table-column>
    </el-table>
    <div class="sf-muted" style="margin-top: 10px">自选股逐只实时拉行情，只数多时刷新会变慢（每只约 1 次上游请求）。</div>
  </div>
</template>
