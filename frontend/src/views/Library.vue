<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { Search } from '@element-plus/icons-vue'
import { api } from '../api'
import MdBox from '../components/MdBox.vue'

const kw = ref('')
const list = ref<any[]>([])
const categories = ref<string[]>([])
const activeCat = ref('')
const doc = ref<any>(null)
const loading = ref(false)

const filtered = computed(() =>
  list.value.filter((i) => !activeCat.value || i.category === activeCat.value || i.category.startsWith(activeCat.value + '/'))
)

async function load() {
  loading.value = true
  try {
    const r = await api.library(kw.value)
    list.value = r.items || []
    categories.value = r.categories || []
  } catch (e: any) {
    ElMessage.error(e.message)
  }
  loading.value = false
}

async function open(item: any) {
  try {
    doc.value = await api.doc(item.slug)
  } catch (e: any) {
    ElMessage.error(e.message)
  }
}

onMounted(load)
</script>

<template>
  <div class="sf-grid" style="grid-template-columns: 240px 1fr; align-items: start">
    <div class="sf-card" style="margin-bottom: 0">
      <h4>分类</h4>
      <div class="sf-clickable" :class="{ up: !activeCat }" style="padding: 5px 0" @click="activeCat = ''">全部（{{ list.length }}）</div>
      <div v-for="c in categories" :key="c" class="sf-clickable"
           :style="{ padding: '5px 0', color: activeCat === c ? 'var(--el-color-primary)' : '' }"
           @click="activeCat = c">
        {{ c }}
      </div>
      <el-empty v-if="!categories.length" description="资料库为空" :image-size="60" />
    </div>

    <div>
      <div class="sf-card">
        <div class="sf-row">
          <el-input v-model="kw" placeholder="搜索标题 / 正文" style="width: 320px" clearable @keyup.enter="load" @clear="load">
            <template #prefix><el-icon><Search /></el-icon></template>
          </el-input>
          <el-button type="primary" @click="load">搜索</el-button>
          <span class="sf-muted">库目录：data/library（可用 STOCKFLOW_LIBRARY_DIR 覆盖）</span>
        </div>
      </div>

      <div class="sf-grid cols-2">
        <div class="sf-card">
          <h4>文档（{{ filtered.length }}）</h4>
          <div v-loading="loading" class="sf-scroll" style="max-height: 620px">
            <div v-for="i in filtered" :key="i.slug" class="sf-card sf-clickable"
                 style="padding: 10px 12px; margin-bottom: 8px"
                 @click="open(i)">
              <div>{{ i.title }}</div>
              <div class="sf-muted">{{ i.category }} · {{ i.chars }} 字 · {{ i.updated }}</div>
            </div>
            <el-empty v-if="!filtered.length" description="没有匹配的文档" :image-size="60" />
          </div>
        </div>

        <div class="sf-card">
          <h4>{{ doc ? doc.title : '文档内容' }}</h4>
          <MdBox v-if="doc" :text="doc.markdown" />
          <el-empty v-else description="从左侧选择一篇文档" :image-size="70" />
        </div>
      </div>
    </div>
  </div>
</template>
