<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { api, fmtPct, fmtMoney, fmtNum, upClass } from '../api'

const account = ref<any>(null)
const loading = ref(false)
const order = ref({ ticker: '600036', side: 'buy', qty: 100 })
const placing = ref(false)
const track = ref<any>(null)
const accuracy = ref<any>(null)
const baseline = ref<any>(null)
const slowLoading = ref('')

const fee = computed(() => account.value?.fee_policy || {})

async function load() {
  loading.value = true
  try {
    account.value = await api.paper()
  } catch (e: any) {
    ElMessage.error(e.message)
  }
  loading.value = false
}

async function place() {
  if (!/^\d{6}$/.test(order.value.ticker)) return ElMessage.warning('请输入 6 位代码')
  if (!(order.value.qty > 0)) return ElMessage.warning('数量必须大于 0')
  placing.value = true
  try {
    const r = await api.order({ ...order.value })
    ElMessage.success(`${r.side === 'buy' ? '买入' : '卖出'} ${r.qty} 股 @ ${r.price}，费用 ${fmtNum(r.fee_total)} 元`)
    await load()
  } catch (e: any) {
    ElMessage.error(e.message)
  }
  placing.value = false
}

async function loadTrack() {
  slowLoading.value = 'track'
  try { track.value = await api.paperTrack() } catch (e: any) { ElMessage.error(e.message) }
  slowLoading.value = ''
}
async function loadAccuracy() {
  slowLoading.value = 'acc'
  try { accuracy.value = await api.accuracy() } catch (e: any) { ElMessage.error(e.message) }
  slowLoading.value = ''
}
async function loadBaseline() {
  slowLoading.value = 'base'
  try { baseline.value = await api.liveBaseline() } catch (e: any) { ElMessage.error(e.message) }
  slowLoading.value = ''
}

onMounted(load)
</script>

<template>
  <div v-loading="loading">
    <div class="sf-grid cols-4">
      <div class="sf-index">
        <div class="name">总资产</div>
        <div class="price">{{ fmtNum(account?.total_assets) }}</div>
        <div class="chg" :class="upClass(account?.total_return_pct)">总收益 {{ fmtPct(account?.total_return_pct) }}</div>
      </div>
      <div class="sf-index">
        <div class="name">可用资金</div>
        <div class="price">{{ fmtNum(account?.cash) }}</div>
        <div class="chg sf-muted">初始 {{ fmtNum(account?.init_cash, 0) }}</div>
      </div>
      <div class="sf-index">
        <div class="name">持仓市值</div>
        <div class="price">{{ fmtNum(account?.market_value) }}</div>
        <div class="chg sf-muted">{{ account?.positions?.length || 0 }} 只持仓</div>
      </div>
      <div class="sf-index">
        <div class="name">费率策略</div>
        <div class="price" style="font-size: 15px">佣金 {{ ((fee.commission_rate || 0) * 10000).toFixed(1) }}‱</div>
        <div class="chg sf-muted">最低 {{ fmtNum(fee.min_commission) }} 元 · 印花税 {{ ((fee.stamp_duty_rate || 0) * 1000).toFixed(1) }}‰</div>
      </div>
    </div>

    <div class="sf-grid cols-2">
      <div class="sf-card">
        <h4>模拟下单 <span class="sf-muted">（市价即时成交，A 股 T+1）</span></h4>
        <el-form label-width="64px">
          <el-form-item label="代码"><el-input v-model="order.ticker" style="width: 150px" /></el-form-item>
          <el-form-item label="方向">
            <el-radio-group v-model="order.side">
              <el-radio-button label="buy">买入</el-radio-button>
              <el-radio-button label="sell">卖出</el-radio-button>
            </el-radio-group>
          </el-form-item>
          <el-form-item label="数量">
            <el-input-number v-model="order.qty" :min="100" :step="100" />
          </el-form-item>
          <el-form-item>
            <el-button type="primary" :loading="placing" @click="place">提交委托</el-button>
          </el-form-item>
        </el-form>
        <div class="sf-muted">费率可在「设置 → 交易费率」调整；默认佣金万 2.5（最低 5 元）、印花税万 5（仅卖出）、过户费十万分之 1。</div>
      </div>

      <div class="sf-card">
        <h4>持仓</h4>
        <el-table :data="account?.positions || []" size="small" height="260" empty-text="暂无持仓">
          <el-table-column prop="ticker" label="代码" width="80" />
          <el-table-column prop="name" label="名称" min-width="80" />
          <el-table-column prop="qty" label="数量" width="80" align="right" />
          <el-table-column label="成本/现价" width="120" align="right">
            <template #default="{ row }">{{ fmtNum(row.avg_cost) }} / {{ fmtNum(row.price) }}</template>
          </el-table-column>
          <el-table-column label="盈亏" width="120" align="right">
            <template #default="{ row }">
              <span :class="upClass(row.pnl)">{{ fmtNum(row.pnl) }}（{{ fmtPct(row.pnl_pct) }}）</span>
            </template>
          </el-table-column>
        </el-table>
      </div>
    </div>

    <div class="sf-card">
      <h4>委托记录 <span class="sf-muted">（最近 50 笔）</span></h4>
      <el-table :data="account?.orders || []" size="small" height="240" empty-text="暂无委托">
        <el-table-column prop="time" label="时间" width="170" />
        <el-table-column prop="ticker" label="代码" width="80" />
        <el-table-column label="方向" width="70">
          <template #default="{ row }">
            <el-tag size="small" :type="row.side === 'buy' ? 'danger' : 'success'">{{ row.side === 'buy' ? '买入' : '卖出' }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="qty" label="数量" width="80" align="right" />
        <el-table-column prop="price" label="成交价" width="90" align="right" />
        <el-table-column label="费用" width="100" align="right">
          <template #default="{ row }">{{ fmtNum(row.fee_total ?? row.fees?.total) }}</template>
        </el-table-column>
      </el-table>
    </div>

    <div class="sf-card">
      <h4>决策复盘</h4>
      <el-tabs>
        <el-tab-pane label="胜率统计">
          <el-button size="small" :loading="slowLoading === 'track'" @click="loadTrack">计算（较慢）</el-button>
          <div v-if="track" class="sf-grid cols-4" style="margin-top: 12px">
            <div class="sf-index"><div class="name">已判定</div><div class="price">{{ track.stats?.n_judged ?? 0 }}</div></div>
            <div class="sf-index"><div class="name">胜率</div><div class="price">{{ fmtPct(track.stats?.win_rate_pct) }}</div></div>
            <div class="sf-index"><div class="name">平均 5 日</div><div class="price">{{ fmtPct(track.stats?.avg_ret_5d_pct) }}</div></div>
            <div class="sf-index"><div class="name">待判定</div><div class="price">{{ track.stats?.n_pending ?? 0 }}</div></div>
          </div>
          <el-table v-if="track" :data="(track.judged || []).slice(0, 20)" size="small" height="260" style="margin-top: 12px">
            <el-table-column prop="ticker" label="代码" width="80" />
            <el-table-column prop="trade_date" label="交易日" width="110" />
            <el-table-column prop="action" label="决策" width="70" />
            <el-table-column label="5 日收益" width="100">
              <template #default="{ row }"><span :class="upClass(row.ret_5d)">{{ fmtPct(row.ret_5d) }}</span></template>
            </el-table-column>
            <el-table-column prop="result" label="结果" width="70" />
          </el-table>
        </el-tab-pane>

        <el-tab-pane label="准确率分层">
          <el-button size="small" :loading="slowLoading === 'acc'" @click="loadAccuracy">计算（较慢）</el-button>
          <div v-if="accuracy" style="margin-top: 12px">
            <el-descriptions :column="4" border size="small">
              <el-descriptions-item label="已判定">{{ accuracy.total?.n_judged ?? 0 }}</el-descriptions-item>
              <el-descriptions-item label="胜率">{{ fmtPct(accuracy.total?.win_rate_pct) }}</el-descriptions-item>
              <el-descriptions-item label="平均收益">{{ fmtPct(accuracy.total?.avg_ret_5d_pct) }}</el-descriptions-item>
              <el-descriptions-item label="说明">{{ accuracy.note }}</el-descriptions-item>
            </el-descriptions>
            <el-table :data="accuracy.recent || []" size="small" style="margin-top: 12px" height="240">
              <el-table-column prop="created_at" label="时间" width="170" />
              <el-table-column prop="ticker" label="代码" width="80" />
              <el-table-column prop="action" label="决策" width="70" />
              <el-table-column label="5 日收益" width="100">
                <template #default="{ row }"><span :class="upClass(row.ret_5d)">{{ fmtPct(row.ret_5d) }}</span></template>
              </el-table-column>
              <el-table-column prop="result" label="结果" width="70" />
            </el-table>
          </div>
        </el-tab-pane>

        <el-tab-pane label="决策即时浮盈">
          <el-button size="small" :loading="slowLoading === 'base'" @click="loadBaseline">计算（较慢）</el-button>
          <el-table v-if="baseline" :data="baseline.items || []" size="small" style="margin-top: 12px" height="280">
            <el-table-column prop="ticker" label="代码" width="80" />
            <el-table-column prop="trade_date" label="交易日" width="110" />
            <el-table-column prop="action" label="决策" width="70" />
            <el-table-column label="当时 → 现价" width="160">
              <template #default="{ row }">{{ fmtNum(row.price_then) }} → {{ fmtNum(row.price_now) }}</template>
            </el-table-column>
            <el-table-column label="浮盈" width="100">
              <template #default="{ row }"><span :class="upClass(row.live_pnl_pct)">{{ fmtPct(row.live_pnl_pct) }}</span></template>
            </el-table-column>
          </el-table>
        </el-tab-pane>
      </el-tabs>
    </div>
  </div>
</template>
