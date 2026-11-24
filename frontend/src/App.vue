<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import {
  Odometer, MagicStick, TrendCharts, Star, Files, Wallet,
  Filter, Timer, Reading, Setting, Monitor, CopyDocument, Refresh
} from '@element-plus/icons-vue'
import { api, ensureToken, getToken } from './api'

const route = useRoute()
const router = useRouter()
const token = ref(getToken())

const menus = [
  { path: '/', title: '工作台', icon: Odometer },
  { path: '/analysis', title: '智能分析', icon: MagicStick },
  { path: '/stock', title: '个股详情', icon: TrendCharts },
  { path: '/watchlist', title: '自选股', icon: Star },
  { path: '/batch', title: '批量分析', icon: Files },
  { path: '/paper', title: '模拟盘', icon: Wallet },
  { path: '/screen', title: '选股器', icon: Filter },
  { path: '/schedule', title: '定时任务', icon: Timer },
  { path: '/library', title: '资料库', icon: Reading },
  { path: '/settings', title: '设置', icon: Setting },
  { path: '/ops', title: '运维', icon: Monitor }
]

const title = computed(() => (route.meta as any).title || 'StockFlow-CN')
const active = computed(() => {
  if (route.path.startsWith('/stock')) return '/stock'
  return route.path
})

async function copyLink() {
  const url = `${location.origin}/#/?token=${token.value}`
  try {
    await navigator.clipboard.writeText(url)
  } catch (e) {
    const ta = document.createElement('textarea')
    ta.value = url
    document.body.appendChild(ta)
    ta.select()
    document.execCommand('copy')
    ta.remove()
  }
  ElMessage.success('专属链接已复制')
}

async function newSession() {
  const r = await api.createSession()
  localStorage.setItem('sf_token', r.token)
  location.hash = `#/?token=${r.token}`
  location.reload()
}

async function refreshToken() {
  token.value = await ensureToken()
}
</script>

<template>
  <el-container class="sf-layout">
    <el-aside width="196px" class="sf-aside">
      <div class="sf-brand">Stock<em>Flow</em>-CN</div>
      <el-menu :default-active="active" router class="sf-menu" :collapse="false">
        <el-menu-item v-for="m in menus" :key="m.path" :index="m.path">
          <el-icon><component :is="m.icon" /></el-icon>
          <span>{{ m.title }}</span>
        </el-menu-item>
      </el-menu>
    </el-aside>
    <el-container>
      <el-header class="sf-header" height="56px">
        <h3>{{ title }}</h3>
        <div class="sf-row">
          <el-tag size="small" type="info" class="sf-clickable" @click="copyLink">
            <el-icon><CopyDocument /></el-icon>
            <span style="margin-left: 4px">专属链接</span>
          </el-tag>
          <el-button size="small" text @click="newSession">新建会话</el-button>
          <el-button size="small" text :icon="Refresh" @click="refreshToken" />
        </div>
      </el-header>
      <el-main class="sf-main">
        <router-view v-slot="{ Component }">
          <keep-alive :max="6">
            <component :is="Component" :key="route.fullPath" />
          </keep-alive>
        </router-view>
      </el-main>
    </el-container>
  </el-container>
</template>
