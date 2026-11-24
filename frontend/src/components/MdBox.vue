<script setup lang="ts">
import { computed } from 'vue'
import { marked } from 'marked'

const props = defineProps<{ text?: string | null; size?: 'sm' | 'md' }>()

marked.setOptions({ gfm: true, breaks: true })

const html = computed(() => {
  const t = props.text || ''
  if (!t.trim()) return ''
  try {
    return marked.parse(t) as string
  } catch (e) {
    return `<pre>${t.replace(/</g, '&lt;')}</pre>`
  }
})
</script>

<template>
  <div v-if="html" class="sf-md" :class="{ 'sf-scroll': size !== 'sm' }" v-html="html"></div>
  <el-empty v-else description="暂无内容" :image-size="80" />
</template>
