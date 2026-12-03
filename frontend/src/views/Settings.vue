<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, Delete } from '@element-plus/icons-vue'
import { api } from '../api'

const profiles = ref<any[]>([])
const activeId = ref<string | null>(null)
const loading = ref(false)
const form = ref({ name: '', api_key: '', model: '', base_url: '', provider: 'glm' })
const adding = ref(false)
const session = ref<any>(null)

const fees = ref({
  commission_w: 2.5,   // 万分之
  min_commission: 5,
  stamp_w: 5,          // 万分之
  transfer_w: 0.1      // 万分之
})
const savingFees = ref(false)

async function load() {
  loading.value = true
  try {
    const r = await api.profiles()
    profiles.value = r.items || []
    activeId.value = r.active_id
  } catch (e: any) {
    ElMessage.error(e.message)
  }
  try {
    session.value = await api.session()
  } catch (e) { /* ignore */ }
  loading.value = false
}

async function add() {
  if (!form.value.name.trim()) return ElMessage.warning('请填写名称')
  if (!form.value.api_key.trim()) return ElMessage.warning('请填写 API Key')
  adding.value = true
  try {
    const body: any = { name: form.value.name.trim(), api_key: form.value.api_key.trim(), provider: form.value.provider }
    if (form.value.model.trim()) body.model = form.value.model.trim()
    if (form.value.base_url.trim()) body.base_url = form.value.base_url.trim()
    await api.addProfile(body)
    ElMessage.success('已保存（DPAPI 加密落盘）')
    form.value = { name: '', api_key: '', model: '', base_url: '', provider: 'glm' }
    load()
  } catch (e: any) {
    ElMessage.error(e.message)
  }
  adding.value = false
}

async function activate(id: string) {
  try {
    await api.activateProfile(id)
    ElMessage.success('已切换到该 key')
    load()
  } catch (e: any) {
    ElMessage.error(e.message)
  }
}

async function remove(id: string) {
  try {
    await ElMessageBox.confirm('删除这个 key 配置？', '确认', { type: 'warning' })
  } catch (e) { return }
  try {
    await api.deleteProfile(id)
    ElMessage.success('已删除')
    load()
  } catch (e: any) {
    ElMessage.error(e.message)
  }
}

async function resetSession() {
  try {
    await ElMessageBox.confirm('清空当前会话（历史、自选、模拟账户）？此操作不可撤销。Key 配置库不受影响。', '危险操作', { type: 'warning' })
  } catch (e) { return }
  try {
    const r = await api.resetSession()
    // 服务端清空后签发新 token：换用新链接，老链接彻底作废
    const fresh = r && r.token ? r.token : ''
    localStorage.removeItem('sf_token')
    if (fresh) {
      localStorage.setItem('sf_token', fresh)
      const base = location.pathname
      location.replace(`${base}?token=${fresh}#/settings`)
      return
    }
    ElMessage.success('已清空，即将刷新')
    setTimeout(() => location.reload(), 600)
  } catch (e: any) {
    ElMessage.error(e.message)
  }
}

async function loadPrefs() {
  try {
    const r = await api.prefs()
    const f = (r.prefs && r.prefs.fees) || {}
    if (f.commission_rate != null) fees.value.commission_w = Number(f.commission_rate) * 10000
    if (f.min_commission != null) fees.value.min_commission = Number(f.min_commission)
    if (f.stamp_duty_rate != null) fees.value.stamp_w = Number(f.stamp_duty_rate) * 10000
    if (f.transfer_fee_rate != null) fees.value.transfer_w = Number(f.transfer_fee_rate) * 10000
  } catch (e) { /* 未配置过则用默认 */ }
}

async function saveFees() {
  savingFees.value = true
  try {
    const body = {
      fees: {
        commission_rate: Number(fees.value.commission_w) / 10000,
        min_commission: Number(fees.value.min_commission),
        stamp_duty_rate: Number(fees.value.stamp_w) / 10000,
        transfer_fee_rate: Number(fees.value.transfer_w) / 10000
      }
    }
    await api.savePrefs(body)
    ElMessage.success('费率已保存')
  } catch (e: any) {
    ElMessage.error(e.message)
  }
  savingFees.value = false
}

onMounted(() => { load(); loadPrefs() })
</script>

<template>
  <div>
    <div class="sf-card">
      <h4>
        <span>API Key 配置库 <span class="sf-muted">（DPAPI 加密存 data/llm_keys.json，最多 10 个）</span></span>
        <el-tag v-if="session?.configured" type="success" size="small">当前会话已配置</el-tag>
      </h4>
      <el-table v-loading="loading" :data="profiles" size="small" empty-text="还没有保存的 key">
        <el-table-column prop="name" label="名称" min-width="110" />
        <el-table-column prop="provider" label="提供商" width="100" />
        <el-table-column prop="key_mask" label="Key" width="180" />
        <el-table-column prop="model" label="模型" width="150" />
        <el-table-column prop="base_url" label="Base URL" min-width="180" />
        <el-table-column prop="created_at" label="创建时间" width="170" />
        <el-table-column label="状态" width="90">
          <template #default="{ row }">
            <el-tag size="small" :type="row.active ? 'success' : 'info'">{{ row.active ? '使用中' : '未启用' }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="150">
          <template #default="{ row }">
            <el-button size="small" text type="primary" :disabled="row.active" @click="activate(row.id)">启用</el-button>
            <el-button size="small" text type="danger" :icon="Delete" @click="remove(row.id)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>

      <el-divider />
      <div class="sf-row">
        <el-select v-model="form.provider" style="width: 150px">
          <el-option label="智谱 GLM" value="glm" />
          <el-option label="DeepSeek" value="deepseek" />
          <el-option label="OpenAI" value="openai" />
          <el-option label="阿里通义" value="qwen" />
          <el-option label="阶跃星辰" value="stepfun" />
        </el-select>
        <el-input v-model="form.name" placeholder="名称，如 阶跃主号" style="width: 160px" />
        <el-input v-model="form.api_key" type="password" show-password placeholder="API Key" style="width: 240px" />
        <el-input v-model="form.model" placeholder="模型（可选，如 glm-4-flash）" style="width: 200px" />
        <el-input v-model="form.base_url" placeholder="Base URL（可选，https）" style="width: 240px" />
        <el-button type="primary" :icon="Plus" :loading="adding" @click="add">添加</el-button>
      </div>
      <div class="sf-muted" style="margin-top: 8px">
        启用后立即写入当前会话，无需重填；模型留空则用默认 quick/deep 模型。base_url 只允许 https 公网地址。
      </div>
    </div>

    <div class="sf-card">
      <h4>交易费率 <span class="sf-muted">（模拟盘按此计算成本）</span></h4>
      <el-form :inline="true" label-width="110px">
        <el-form-item label="佣金（万分之）">
          <el-input-number v-model="fees.commission_w" :min="0" :step="0.5" :precision="2" />
        </el-form-item>
        <el-form-item label="最低佣金（元）">
          <el-input-number v-model="fees.min_commission" :min="0" :step="1" />
        </el-form-item>
        <el-form-item label="印花税（万分之）">
          <el-input-number v-model="fees.stamp_w" :min="0" :step="0.5" :precision="2" />
        </el-form-item>
        <el-form-item label="过户费（万分之）">
          <el-input-number v-model="fees.transfer_w" :min="0" :step="0.01" :precision="3" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" :loading="savingFees" @click="saveFees">保存费率</el-button>
        </el-form-item>
      </el-form>
      <div class="sf-muted">默认：佣金万 2.5（最低 5 元）、印花税万 5（仅卖出）、过户费十万分之 1。</div>
    </div>

    <div class="sf-card">
      <h4>会话</h4>
      <div class="sf-grid cols-3" style="margin-bottom: 12px">
        <div class="sf-index"><div class="name">会话创建</div><div class="price" style="font-size: 15px">{{ session?.created_at || '-' }}</div></div>
        <div class="sf-index"><div class="name">历史条数</div><div class="price" style="font-size: 15px">{{ session?.history_count ?? '-' }}</div></div>
        <div class="sf-index"><div class="name">Key 状态</div><div class="price" style="font-size: 15px">{{ session?.configured ? '已配置' : '未配置' }}</div></div>
      </div>
      <el-button type="danger" plain @click="resetSession">清空当前会话</el-button>
      <div class="sf-muted" style="margin-top: 8px">
        会话与历史保存在服务器内置数据库（data/stockflow.db），重启不丢；Key 只以 DPAPI 密文存在配置库，不入库。
      </div>
    </div>
  </div>
</template>
