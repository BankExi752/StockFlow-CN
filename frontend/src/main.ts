import { createApp } from 'vue'
import ElementPlus from 'element-plus'
import zhCn from 'element-plus/es/locale/lang/zh-cn'
import 'element-plus/dist/index.css'
import 'element-plus/theme-chalk/dark/css-vars.css'
import './styles.css'
import App from './App.vue'
import router from './router'
import { ensureToken } from './api'

document.documentElement.classList.add('dark')

async function boot() {
  try {
    await ensureToken()
  } catch (e) {
    console.error('会话初始化失败', e)
  }
  createApp(App).use(router).use(ElementPlus, { locale: zhCn }).mount('#app')
}

boot()
