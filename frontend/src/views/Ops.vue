<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { Refresh, Delete } from '@element-plus/icons-vue'
import { api, fmtBytes } from '../api'

const stats = ref<any>(null)
const nsRows = computed(() =>
  Object.entries(stats.value?.by_namespace || {}).map(([k, v]: [string, any]) => ({ ns: k, ...v }))
)
const loading = ref(false)
const days = ref(7)
const dryRun = ref(true)
const cleaning = ref(false)
const cleanResult = ref<any>(null)

const logFiles = ref<any[]>([])
const logName = ref('')
const logContent = ref<any>(null)
const logQuery = ref({ keyword: '', level: '', tail: 300 })

async function loadStats() {
  loading.value = true
  try {
    stats.value = await api.cacheStats()
  } catch (e: any) {
    ElMessage.error(e.message)
  }
  loading.value = false
}

async function cleanup() {
  cleaning.value = true
  try {
    cleanResult.value = await api.cacheCleanup(Number(days.value), dryRun.value)
    ElMessage.success(dryRun.value ? '预览完成（未删除）' : '清理完成')
    if (!dryRun.value) loadStats()
  } catch (e: any) {
    ElMessage.error(e.message)
  }
  cleaning.value = false
}

async function loadLogs() {
  try {
    const r = await api.logs()
    logFiles.value = r.files || []
  } catch (e: any) {
    ElMessage.error(e.message)
  }
}

async function openLog(name: string) {
  logName.value = name
  try {
    logContent.value = await api.logContent(name, {
      keyword: logQuery.value.keyword || undefined,
      level: logQuery.value.level || undefined,
      tail: logQuery.value.tail
    })
  } catch (e: any) {
    ElMessage.error(e.message)
  }
}

onMounted(() => { loadStats(); loadLogs() })
</script>

<template>
  <div>
    <div class="sf-card">
      <h4>
        <span>行情缓存</span>
        <span class="sf-row">
          <el-button size="small" :icon="Refresh" @click="loadStats">刷新</el-button>
        </span>
      </h4>
      <div v-if="stats">
        <div class="sf-grid cols-4" style="margin-bottom: 12px">
          <div class="sf-index"><div class="name">缓存条目</div><div class="price">{{ stats.items }}</div><div class="chg sf-muted">过期 {{ stats.expired_items }}</div></div>
          <div class="sf-index"><div class="name">逻辑体积</div><div class="price">{{ fmtBytes(stats.logical_bytes) }}</div><div class="chg sf-muted">逻辑体积</div></div>
          <div class="sf-index"><div class="name">数据库文件</div><div class="price">{{ fmtBytes(stats.db_file_bytes) }}</div><div class="chg sf-muted">实际文件</div></div>
          <div class="sf-index"><div class="name">目录</div><div class="price" style="font-size: 12px; word-break: break-all">{{ stats.directory }}</div></div>
        </div>

        <el-table :data="nsRows" size="small" height="240">
          <el-table-column prop="ns" label="命名空间" width="140" />
          <el-table-column prop="items" label="条目" width="90" align="right" />
          <el-table-column prop="expired" label="过期" width="90" align="right" />
          <el-table-column label="体积" width="120" align="right">
            <template #default="{ row }">{{ fmtBytes(row.bytes) }}</template>
          </el-table-column>
          <el-table-column label="可清理" width="90">
            <template #default="{ row }">{{ row.cleanable ? '是' : '否' }}</template>
          </el-table-column>
        </el-table>

        <el-divider />
        <div class="sf-row">
          <span>清理早于</span>
          <el-input-number v-model="days" :min="0" :step="1" />
          <span>天的缓存</span>
          <el-checkbox v-model="dryRun">仅预览</el-checkbox>
          <el-button type="danger" plain :icon="Delete" :loading="cleaning" @click="cleanup">执行清理</el-button>
        </div>
        <div v-if="cleanResult" class="sf-muted" style="margin-top: 8px">
          扫描 {{ cleanResult.scanned }} · 命中 {{ cleanResult.matched }} · 删除 {{ cleanResult.deleted }} ·
          释放 {{ fmtBytes(cleanResult.freed_bytes) }} {{ cleanResult.note }}
        </div>
        <div class="sf-muted" style="margin-top: 6px">{{ stats.note }}</div>
      </div>
      <el-empty v-else description="读取中…" :image-size="60" />
    </div>

    <div class="sf-card">
      <h4>
        <span>运行日志</span>
        <el-button size="small" :icon="Refresh" @click="loadLogs">刷新列表</el-button>
      </h4>
      <div class="sf-row" style="margin-bottom: 8px">
        <el-select v-model="logName" placeholder="选择日志文件" style="width: 260px" @change="openLog">
          <el-option v-for="f in logFiles" :key="f.name" :label="`${f.name}（${fmtBytes(f.bytes)}）`" :value="f.name" />
        </el-select>
        <el-input v-model="logQuery.keyword" placeholder="关键词" style="width: 160px" />
        <el-select v-model="logQuery.level" placeholder="级别" clearable style="width: 120px">
          <el-option label="ERROR" value="error" />
          <el-option label="WARNING" value="warning" />
          <el-option label="INFO" value="info" />
          <el-option label="DEBUG" value="debug" />
        </el-select>
        <el-input-number v-model="logQuery.tail" :min="1" :max="5000" :step="100" />
        <el-button :disabled="!logName" @click="openLog(logName)">查询</el-button>
      </div>
      <div v-if="logContent" class="sf-muted" style="margin-bottom: 6px">
        {{ logContent.name }} · 命中 {{ logContent.matched_lines }} 行 · 返回 {{ logContent.returned_lines }} 行
        <span v-if="logContent.truncated_head">（已截断头部）</span>
      </div>
      <pre v-if="logContent" class="sf-md"
           style="max-height: 420px; overflow: auto; background: #0d1526; padding: 12px; border-radius: 8px; white-space: pre-wrap">{{ logContent.content }}</pre>
      <el-empty v-else description="选择日志文件查看内容（日志目录由 SF_LOG_DIR 指定，默认项目根）" :image-size="60" />
    </div>
  </div>
</template>
