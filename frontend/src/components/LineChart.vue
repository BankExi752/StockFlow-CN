<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as echarts from 'echarts'

const props = defineProps<{
  xData: string[]
  series: { name: string; data: (number | null)[]; color?: string; area?: boolean }[]
  height?: number
  yFormatter?: (v: number) => string
}>()

const el = ref<HTMLElement | null>(null)
let chart: echarts.ECharts | null = null

function resize() { chart?.resize() }

function render() {
  if (!chart) return
  const s = props.series || []
  if (!s.length || !(props.xData || []).length) {
    chart.clear()
    return
  }
  chart.setOption({
    animation: false,
    backgroundColor: 'transparent',
    color: s.map((x) => x.color || '#38bdf8'),
    tooltip: { trigger: 'axis' },
    legend: { show: s.length > 1, textStyle: { color: '#8395b5' }, top: 0 },
    grid: { left: 56, right: 18, top: s.length > 1 ? 34 : 16, bottom: 28 },
    xAxis: {
      type: 'category', data: props.xData, boundaryGap: false,
      axisLine: { lineStyle: { color: '#223154' } },
      axisLabel: { color: '#8395b5', fontSize: 10 }
    },
    yAxis: {
      type: 'value', scale: true,
      splitLine: { lineStyle: { color: '#1b2945' } },
      axisLabel: {
        color: '#8395b5', fontSize: 10,
        formatter: (v: number) => (props.yFormatter ? props.yFormatter(v) : String(v))
      }
    },
    series: s.map((x) => ({
      name: x.name, type: 'line', data: x.data, showSymbol: false, smooth: true,
      lineStyle: { width: 1.6 },
      areaStyle: x.area ? { opacity: 0.12 } : undefined
    }))
  }, true)
}

onMounted(() => {
  if (!el.value) return
  chart = echarts.init(el.value)
  render()
  window.addEventListener('resize', resize)
})
watch(() => [props.xData, props.series], render, { deep: true })
onBeforeUnmount(() => {
  window.removeEventListener('resize', resize)
  chart?.dispose()
  chart = null
})
</script>

<template>
  <div ref="el" class="sf-chart" :style="{ height: (height || 240) + 'px' }"></div>
</template>
