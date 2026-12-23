import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import AnalysisChart from '@/components/numbers/AnalysisChart.vue'

// jsdom has no canvas: the chart is a stub that shows what it was given
const Chart = {
  props: ['type', 'data', 'options'],
  template: '<div class="stub" />',
}

const spec = (more) => ({
  type: 'bar',
  title: 'Top',
  labels: ['Jar', 'Tin'],
  series: [{ label: 'Amount', values: [1250000, 90000], kind: 'actual', guess: [false, false] }],
  unit: 'money',
  ...more,
})

const draw = (given, props = {}) =>
  mount(AnalysisChart, {
    props: { spec: given, ...props },
    global: { stubs: { Chart } },
  })

describe('AnalysisChart', () => {
  it('gives the stub the type and the numbers of each kind', () => {
    for (const [type, drawn] of [
      ['bar', 'bar'],
      ['line', 'line'],
      ['donut', 'doughnut'],
    ]) {
      const chart = draw(spec({ type })).findComponent(Chart)
      expect(chart.props('type')).toBe(drawn)
      expect(chart.props('data').labels).toEqual(['Jar', 'Tin'])
      expect(chart.props('data').datasets[0].data).toEqual([1250000, 90000])
    }
  })

  it('shows the table, and no chart, for a table spec', () => {
    const wrapper = draw(spec({ type: 'table', series: [] }), {
      columns: [{ key: 'name', label: 'Product', kind: 'text' }],
      rows: [{ name: 'Jar' }],
    })
    expect(wrapper.find('.stub').exists()).toBe(false)
    expect(wrapper.text()).toContain('Product')
    expect(wrapper.text()).toContain('Jar')
  })

  it('draws a guess as a dashed line with its own label', () => {
    const wrapper = draw(
      spec({
        type: 'line',
        series: [
          { label: 'Now', values: [1, 2], kind: 'actual', guess: [false, false] },
          { label: 'A rough guess', values: [2, 3], kind: 'guess', guess: [true, true] },
        ],
      }),
    )
    const sets = wrapper.findComponent(Chart).props('data').datasets
    expect(sets[0].borderDash).toEqual([])
    expect(sets[1].borderDash).toEqual([6, 4])
    expect(sets[1].label).toBe('A rough guess')
  })

  it('draws a guessed bar lighter', () => {
    const wrapper = draw(
      spec({
        series: [{ label: 'A rough guess', values: [1, 2], kind: 'guess', guess: [true, true] }],
      }),
    )
    const [set] = wrapper.findComponent(Chart).props('data').datasets
    expect(set.backgroundColor.endsWith('55')).toBe(true)
  })

  it('says money in rupees in the tooltip and on the axis', () => {
    const wrapper = draw(spec())
    const options = wrapper.findComponent(Chart).props('options')
    const label = options.plugins.tooltip.callbacks.label({
      dataset: { label: 'Amount' },
      raw: 1250000,
      parsed: { y: 1250000, x: 0 },
    })
    expect(label).toBe('Amount: ₹12,500')
    expect(options.scales.y.ticks.callback(90000)).toBe('₹900')
  })

  it('turns long labels into horizontal bars', () => {
    const wrapper = draw(spec({ labels: ['A very long product name', 'Tin'] }))
    expect(wrapper.findComponent(Chart).props('options').indexAxis).toBe('y')
  })
})
