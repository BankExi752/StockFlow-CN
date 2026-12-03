<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Search, Plus, Edit, Delete } from '@element-plus/icons-vue'
import { api } from '../api'
import MdBox from '../components/MdBox.vue'

const kw = ref('')
const list = ref<any[]>([])
const categories = ref<string[]>([])
const activeCat = ref('')
const doc = ref<any>(null)
const loading = ref(false)

const dialog = ref(false)
const saving = ref(false)
const editSlug = ref<string | null>(null)
const form = ref({ title: '', category: 'docs', content: '' })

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

function openCreate() {
  editSlug.value = null
  form.value = {
    title: '',
    category: activeCat.value || 'docs',
    content: '# 新资料\n\n'
  }
  dialog.value = true
}

function openEdit() {
  if (!doc.value) return
  editSlug.value = doc.value.slug
  form.value = {
    title: doc.value.title,
    category: doc.value.category,
    content: doc.value.markdown
  }
  dialog.value = true
}

async function save() {
  if (!form.value.title.trim()) return ElMessage.warning('请填写标题')
  if (!form.value.content.trim()) return ElMessage.warning('请填写正文')
  saving.value = true
  try {
    const body: any = {
      title: form.value.title.trim(),
      category: form.value.category.trim() || 'docs',
      content: form.value.content
    }
    if (editSlug.value) body.slug = editSlug.value
    const r = await api.saveDoc(body)
    ElMessage.success(editSlug.value ? '已保存' : '已新建')
    dialog.value = false
    await load()
    if (r.slug) {
      const item = list.value.find((i) => i.slug === r.slug)
      if (item) await open(item)
    }
  } catch (e: any) {
    ElMessage.error(e.message)
  }
  saving.value = false
}

async function remove() {
  if (!doc.value) return
  try {
    await ElMessageBox.confirm(`删除「${doc.value.title}」？文件会被直接移除。`, '确认删除', { type: 'warning' })
  } catch (e) { return }
  try {
    await api.deleteDoc(doc.value.slug)
    ElMessage.success('已删除')
    doc.value = null
    await load()
  } catch (e: any) {
    ElMessage.error(e.message)
  }
}

onMounted(load)
</script>

<template>
  <div class="sf-grid" style="grid-template-columns: 240px 1fr; align-items: start">
    <div class="sf-card" style="margin-bottom: 0">
      <h4>
        <span>分类</span>
        <el-button size="small" text :icon="Plus" @click="openCreate">新建</el-button>
      </h4>
      <div class="sf-clickable" :style="{ padding: '5px 0', color: !activeCat ? 'var(--el-color-primary)' : '' }" @click="activeCat = ''">全部（{{ list.length }}）</div>
      <div v-for="c in categories" :key="c" class="sf-clickable"
           :style="{ padding: '5px 0', color: activeCat === c ? 'var(--el-color-primary)' : '' }"
           @click="activeCat = c">
        {{ c }}
      </div>
      <el-empty v-if="!categories.length" description="还没有资料" :image-size="60" />
      <div class="sf-muted" style="margin-top: 10px; line-height: 1.6">
        资料落盘在 <code>data/library/</code>，markdown 文件；这里新建/编辑会直接写文件。
      </div>
    </div>

    <div>
      <div class="sf-card">
        <div class="sf-row">
          <el-input v-model="kw" placeholder="搜索标题 / 正文" style="width: 320px" clearable @keyup.enter="load" @clear="load">
            <template #prefix><el-icon><Search /></el-icon></template>
          </el-input>
          <el-button type="primary" @click="load">搜索</el-button>
          <div class="sf-spacer"></div>
          <el-button :icon="Plus" @click="openCreate">新建资料</el-button>
        </div>
      </div>

      <div class="sf-grid cols-2">
        <div class="sf-card">
          <h4>文档（{{ filtered.length }}）</h4>
          <div v-loading="loading" class="sf-scroll" style="max-height: 620px">
            <div v-for="i in filtered" :key="i.slug" class="sf-card sf-clickable"
                 :style="{ padding: '10px 12px', marginBottom: '8px', borderColor: doc?.slug === i.slug ? 'var(--el-color-primary)' : '' }"
                 @click="open(i)">
              <div>{{ i.title }}</div>
              <div class="sf-muted">{{ i.category }} · {{ i.chars }} 字 · {{ i.updated }}</div>
            </div>
            <el-empty v-if="!filtered.length" description="还没有资料，点「新建资料」开始写" :image-size="60" />
          </div>
        </div>

        <div class="sf-card">
          <h4>
            <span>{{ doc ? doc.title : '文档内容' }}</span>
            <span v-if="doc" class="sf-row">
              <el-button size="small" text :icon="Edit" @click="openEdit">编辑</el-button>
              <el-button size="small" text type="danger" :icon="Delete" @click="remove">删除</el-button>
            </span>
          </h4>
          <MdBox v-if="doc" :text="doc.markdown" />
          <el-empty v-else description="从左侧选择一篇文档，或新建资料" :image-size="70" />
        </div>
      </div>
    </div>

    <el-dialog v-model="dialog" :title="editSlug ? '编辑资料' : '新建资料'" width="860px">
      <el-form label-width="72px">
        <el-form-item label="标题">
          <el-input v-model="form.title" placeholder="如：600036 复盘笔记" maxlength="120" show-word-limit />
        </el-form-item>
        <el-form-item label="分类">
          <el-input v-model="form.category" placeholder="如 docs/我的笔记（首级自动归入 docs 或 courses）" />
        </el-form-item>
        <el-form-item label="正文">
          <el-input v-model="form.content" type="textarea" :rows="16" placeholder="# 标题&#10;&#10;支持 Markdown" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialog = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="save">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>
