<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as echarts from 'echarts'

const props = defineProps<{ items: any[]; height?: number }>()
const el = ref<HTMLElement | null>(null)
let chart: echarts.ECharts | null = null

function resize() { chart?.resize() }

function render() {
  if (!chart) return
  const items = props.items || []
  if (!items.length) {
    chart.clear()
    return
  }
  const dates = items.map((i) => i.date)
  const candles = items.map((i) => [
    Number(i.open), Number(i.close), Number(i.low), Number(i.high)
  ])
  const volumes = items.map((i, idx) => ({
    value: Number(i.volume) || 0,
    itemStyle: { color: Number(i.close) >= Number(i.open) ? '#f0433f' : '#22c55e' }
  }))

  chart.setOption({
    animation: false,
    backgroundColor: 'transparent',
    tooltip: { trigger: 'axis', axisPointer: { type: 'cross' } },
    axisPointer: { link: [{ xAxisIndex: 'all' }] },
    grid: [
      { left: 52, right: 16, top: 16, height: '62%' },
      { left: 52, right: 16, top: '76%', height: '16%' }
    ],
    xAxis: [
      { type: 'category', data: dates, gridIndex: 0, axisLine: { lineStyle: { color: '#223154' } }, axisLabel: { show: false } },
      { type: 'category', data: dates, gridIndex: 1, axisLine: { lineStyle: { color: '#223154' } }, axisLabel: { color: '#8395b5', fontSize: 10 } }
    ],
    yAxis: [
      { scale: true, gridIndex: 0, splitLine: { lineStyle: { color: '#1b2945' } }, axisLabel: { color: '#8395b5', fontSize: 10 } },
      { scale: true, gridIndex: 1, splitLine: { show: false }, axisLabel: { show: false } }
    ],
    dataZoom: [{ type: 'inside', xAxisIndex: [0, 1], start: 40, end: 100 }],
    series: [
      {
        name: 'K线', type: 'candlestick', data: candles, xAxisIndex: 0, yAxisIndex: 0,
        itemStyle: { color: '#f0433f', color0: '#22c55e', borderColor: '#f0433f', borderColor0: '#22c55e' }
      },
      { name: '成交量', type: 'bar', data: volumes, xAxisIndex: 1, yAxisIndex: 1 }
    ]
  }, true)
}

onMounted(() => {
  if (!el.value) return
  chart = echarts.init(el.value)
  render()
  window.addEventListener('resize', resize)
})
watch(() => props.items, render, { deep: true })
onBeforeUnmount(() => {
  window.removeEventListener('resize', resize)
  chart?.dispose()
  chart = null
})
</script>

<template>
  <div ref="el" class="sf-chart" :style="{ height: (height || 360) + 'px' }"></div>
</template>
