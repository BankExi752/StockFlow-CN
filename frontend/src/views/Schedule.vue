<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, Refresh, VideoPlay, Delete } from '@element-plus/icons-vue'
import { api } from '../api'

const jobs = ref<any[]>([])
const loading = ref(false)
const dialog = ref(false)
const saving = ref(false)
const runsOpen = ref(false)
const runs = ref<any[]>([])
const runsJob = ref('')

const blank = () => ({
  name: '', kind: 'batch', symbols: '600036', time: '15:30', days: [] as number[],
  max_stocks: 10, enabled: true
})
const form = ref<any>(blank())

const weekdays = [
  { label: '周一', value: 1 }, { label: '周二', value: 2 }, { label: '周三', value: 3 },
  { label: '周四', value: 4 }, { label: '周五', value: 5 }, { label: '周六', value: 6 },
  { label: '周日', value: 0 }
]

async function load() {
  loading.value = true
  try {
    const r = await api.jobs()
    jobs.value = r.jobs || []
  } catch (e: any) {
    ElMessage.error(e.message)
  }
  loading.value = false
}

function openCreate() {
  form.value = blank()
  dialog.value = true
}

function openEdit(row: any) {
  form.value = {
    id: row.id, name: row.name, kind: row.kind, symbols: (row.symbols || []).join(','),
    time: row.time, days: row.days || [], max_stocks: row.max_stocks, enabled: row.enabled
  }
  dialog.value = true
}

async function save() {
  const f = form.value
  const symbols = String(f.symbols).split(/[\s,，;；]+/).map((s: string) => s.trim()).filter(Boolean)
  if (!symbols.length) return ElMessage.warning('请填写至少 1 只股票')
  saving.value = true
  const body: any = {
    name: f.name, kind: f.kind, symbols, time: f.time,
    days: f.days && f.days.length ? f.days : [],
    max_stocks: Number(f.max_stocks) || 10, enabled: !!f.enabled
  }
  try {
    if (f.id) await api.updateJob(f.id, body)
    else await api.createJob(body)
    ElMessage.success('已保存')
    dialog.value = false
    load()
  } catch (e: any) {
    ElMessage.error(e.message)
  }
  saving.value = false
}

async function remove(row: any) {
  try {
    await ElMessageBox.confirm(`删除任务「${row.name}」？`, '确认', { type: 'warning' })
  } catch (e) { return }
  try {
    await api.deleteJob(row.id)
    ElMessage.success('已删除')
    load()
  } catch (e: any) {
    ElMessage.error(e.message)
  }
}

async function runNow(row: any) {
  try {
    await api.runJob(row.id)
    ElMessage.success('已提交，后台串行执行（消耗 LLM 额度）')
    setTimeout(load, 3000)
  } catch (e: any) {
    ElMessage.error(e.message)
  }
}

async function openRuns(row: any) {
  runsJob.value = row ? row.name : '全部'
  try {
    const r = await api.runs(row?.id)
    runs.value = r.runs || []
    runsOpen.value = true
  } catch (e: any) {
    ElMessage.error(e.message)
  }
}

onMounted(load)
</script>

<template>
  <div>
    <div class="sf-card">
      <h4>
        <span>定时任务 <span class="sf-muted">（进程内调度，进程停止即不触发）</span></span>
        <span class="sf-row">
          <el-button size="small" :icon="Refresh" @click="load">刷新</el-button>
          <el-button size="small" :icon="Plus" type="primary" @click="openCreate">新建</el-button>
          <el-button size="small" text @click="openRuns(null)">全部运行记录</el-button>
        </span>
      </h4>

      <el-table v-loading="loading" :data="jobs" size="small" empty-text="还没有定时任务">
        <el-table-column prop="name" label="名称" min-width="120" />
        <el-table-column prop="kind" label="类型" width="80">
          <template #default="{ row }">{{ row.kind === 'single' ? '单股' : '批量' }}</template>
        </el-table-column>
        <el-table-column prop="time" label="时间" width="80" />
        <el-table-column label="星期" width="140">
          <template #default="{ row }">
            {{ !row.days || !row.days.length ? '每天' : row.days.map((d: number) => weekdays.find((w) => w.value === d)?.label).join(' ') }}
          </template>
        </el-table-column>
        <el-table-column label="标的" min-width="150">
          <template #default="{ row }">
            <span class="sf-muted">{{ (row.symbols || []).slice(0, 4).join(', ') }}{{ row.symbols?.length > 4 ? ` 等 ${row.symbols.length} 只` : '' }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="cron" label="cron" width="120" />
        <el-table-column label="启用" width="70">
          <template #default="{ row }">
            <el-tag size="small" :type="row.enabled ? 'success' : 'info'">{{ row.enabled ? '是' : '否' }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="next_run" label="下次运行" width="170" />
        <el-table-column label="上次状态" width="100">
          <template #default="{ row }">{{ row.last_status || '-' }}</template>
        </el-table-column>
        <el-table-column label="操作" width="210">
          <template #default="{ row }">
            <el-button size="small" text type="primary" :icon="VideoPlay" @click="runNow(row)">立即跑</el-button>
            <el-button size="small" text @click="openEdit(row)">编辑</el-button>
            <el-button size="small" text @click="openRuns(row)">记录</el-button>
            <el-button size="small" text type="danger" :icon="Delete" @click="remove(row)">删</el-button>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <el-dialog v-model="dialog" :title="form.id ? '编辑任务' : '新建任务'" width="560px">
      <el-form label-width="90px">
        <el-form-item label="任务名"><el-input v-model="form.name" maxlength="40" show-word-limit /></el-form-item>
        <el-form-item label="类型">
          <el-radio-group v-model="form.kind">
            <el-radio-button label="batch">批量</el-radio-button>
            <el-radio-button label="single">单股</el-radio-button>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="股票代码">
          <el-input v-model="form.symbols" type="textarea" :rows="2" placeholder="逗号分隔，如 600036,000001" />
        </el-form-item>
        <el-form-item label="运行时间"><el-time-select v-model="form.time" start="00:00" step="00:05" end="23:55" /></el-form-item>
        <el-form-item label="星期">
          <el-checkbox-group v-model="form.days">
            <el-checkbox v-for="w in weekdays" :key="w.value" :value="w.value">{{ w.label }}</el-checkbox>
          </el-checkbox-group>
        </el-form-item>
        <el-form-item label="单轮上限"><el-input-number v-model="form.max_stocks" :min="1" :max="20" /></el-form-item>
        <el-form-item label="启用"><el-switch v-model="form.enabled" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialog = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="save">保存</el-button>
      </template>
    </el-dialog>

    <el-drawer v-model="runsOpen" :title="`运行记录 · ${runsJob}`" size="720px">
      <el-table :data="runs" size="small" height="640" empty-text="暂无运行记录">
        <el-table-column prop="started" label="开始" width="160" />
        <el-table-column prop="status" label="状态" width="80" />
        <el-table-column label="完成/失败" width="100">
          <template #default="{ row }">{{ row.symbols_done }}/{{ row.symbols_failed }}</template>
        </el-table-column>
        <el-table-column prop="stopped_reason" label="说明" min-width="240" />
      </el-table>
    </el-drawer>
  </div>
</template>
