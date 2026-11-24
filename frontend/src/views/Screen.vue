<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Search } from '@element-plus/icons-vue'
import { api, fmtPct, fmtNum, upClass } from '../api'

const router = useRouter()
const loading = ref(false)
const result = ref<any>(null)
const form = ref({
  industry: '',
  min_mv: '',
  max_mv: '',
  pe_min: '',
  pe_max: '',
  sort_by: 'pct_chg',
  order: 'desc',
  limit: '50'
})

const sorts = [
  { label: '涨跌幅', value: 'pct_chg' },
  { label: '现价', value: 'price' },
  { label: '总市值', value: 'total_mv' },
  { label: '流通市值', value: 'circ_mv' },
  { label: '市盈率', value: 'pe' },
  { label: '市净率', value: 'pb' },
  { label: '换手率', value: 'turnover_rate' },
  { label: '量比', value: 'volume_ratio' }
]

async function run() {
  loading.value = true
  try {
    const p: any = {}
    Object.entries(form.value).forEach(([k, v]) => { if (v !== '' && v != null) p[k] = v })
    result.value = await api.screen(p)
  } catch (e: any) {
    ElMessage.error(e.message)
  }
  loading.value = false
}

onMounted(run)
</script>

<template>
  <div>
    <div class="sf-card">
      <h4>选股器 <span class="sf-muted">（全市场快照，5 分钟缓存；市值单位：亿元）</span></h4>
      <el-form :inline="true" label-width="70px">
        <el-form-item label="行业"><el-input v-model="form.industry" placeholder="如 银行" style="width: 130px" /></el-form-item>
        <el-form-item label="市值">
          <el-input v-model="form.min_mv" placeholder="下限" style="width: 90px" />
          <span class="sf-muted" style="margin: 0 6px">~</span>
          <el-input v-model="form.max_mv" placeholder="上限" style="width: 90px" />
        </el-form-item>
        <el-form-item label="PE">
          <el-input v-model="form.pe_min" placeholder="下限" style="width: 90px" />
          <span class="sf-muted" style="margin: 0 6px">~</span>
          <el-input v-model="form.pe_max" placeholder="上限" style="width: 90px" />
        </el-form-item>
        <el-form-item label="排序">
          <el-select v-model="form.sort_by" style="width: 120px">
            <el-option v-for="s in sorts" :key="s.value" :label="s.label" :value="s.value" />
          </el-select>
          <el-select v-model="form.order" style="width: 100px; margin-left: 6px">
            <el-option label="从高到低" value="desc" />
            <el-option label="从低到高" value="asc" />
          </el-select>
        </el-form-item>
        <el-form-item label="数量"><el-input v-model="form.limit" style="width: 80px" /></el-form-item>
        <el-form-item>
          <el-button type="primary" :icon="Search" :loading="loading" @click="run">筛选</el-button>
        </el-form-item>
      </el-form>
      <div v-if="result" class="sf-muted">
        命中 {{ result.total }} 只 · 快照日 {{ result.asof }} · {{ result.fresh ? '实时拉取' : '磁盘缓存' }}（{{ result.cached_at }}）
      </div>
    </div>

    <div class="sf-card">
      <el-table v-loading="loading" :data="result?.items || []" size="small" height="620" empty-text="没有符合条件的股票">
        <el-table-column prop="code" label="代码" width="90">
          <template #default="{ row }">
            <span class="sf-clickable" @click="router.push(`/stock/${row.code}`)">{{ row.code }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="name" label="名称" min-width="100">
          <template #default="{ row }">
            <span class="sf-clickable" @click="router.push(`/stock/${row.code}`)">{{ row.name }}</span>
          </template>
        </el-table-column>
        <el-table-column label="现价" width="90" align="right">
          <template #default="{ row }">{{ fmtNum(row.price) }}</template>
        </el-table-column>
        <el-table-column label="涨跌幅" width="95" align="right">
          <template #default="{ row }"><span :class="upClass(row.pct_chg)">{{ fmtPct(row.pct_chg) }}</span></template>
        </el-table-column>
        <el-table-column label="总市值(亿)" width="110" align="right">
          <template #default="{ row }">{{ fmtNum(row.total_mv, 0) }}</template>
        </el-table-column>
        <el-table-column label="PE" width="80" align="right">
          <template #default="{ row }">{{ fmtNum(row.pe) }}</template>
        </el-table-column>
        <el-table-column label="PB" width="70" align="right">
          <template #default="{ row }">{{ fmtNum(row.pb) }}</template>
        </el-table-column>
        <el-table-column label="换手%" width="85" align="right">
          <template #default="{ row }">{{ fmtNum(row.turnover_rate) }}</template>
        </el-table-column>
        <el-table-column prop="industry" label="行业" min-width="110" />
      </el-table>
    </div>
  </div>
</template>
