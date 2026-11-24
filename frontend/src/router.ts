import { createRouter, createWebHashHistory } from 'vue-router'

const routes = [
  { path: '/', name: 'workbench', component: () => import('./views/Workbench.vue'), meta: { title: '工作台' } },
  { path: '/analysis', name: 'analysis', component: () => import('./views/Analysis.vue'), meta: { title: '智能分析' } },
  { path: '/stock/:code?', name: 'stock', component: () => import('./views/StockDetail.vue'), meta: { title: '个股详情' } },
  { path: '/watchlist', name: 'watchlist', component: () => import('./views/Watchlist.vue'), meta: { title: '自选股' } },
  { path: '/batch', name: 'batch', component: () => import('./views/Batch.vue'), meta: { title: '批量分析' } },
  { path: '/paper', name: 'paper', component: () => import('./views/Paper.vue'), meta: { title: '模拟盘' } },
  { path: '/screen', name: 'screen', component: () => import('./views/Screen.vue'), meta: { title: '选股器' } },
  { path: '/schedule', name: 'schedule', component: () => import('./views/Schedule.vue'), meta: { title: '定时任务' } },
  { path: '/library', name: 'library', component: () => import('./views/Library.vue'), meta: { title: '资料库' } },
  { path: '/settings', name: 'settings', component: () => import('./views/Settings.vue'), meta: { title: '设置' } },
  { path: '/ops', name: 'ops', component: () => import('./views/Ops.vue'), meta: { title: '运维' } },
  { path: '/:pathMatch(.*)*', redirect: '/' }
]

const router = createRouter({
  history: createWebHashHistory(),
  routes
})

router.afterEach((to) => {
  const t = (to.meta && (to.meta as any).title) || 'StockFlow-CN'
  document.title = `${t} · StockFlow-CN`
})

export default router
