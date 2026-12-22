import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { getMachines } from '@/api/media.js'
import MachinesView from '@/views/MachinesView.vue'
import { useSessionStore } from '@/stores/session.js'

vi.mock('@/api/media.js', () => ({ getMachines: vi.fn() }))

const laptop = {
  name: 'media@laptop',
  last_seen: '2026-12-21T10:00:00Z',
  seen_lately: true,
  can: [{ ability: 'render', label: 'Cut and render video' }],
  cannot: [
    { ability: 'voice_copy', label: 'Make a voice copy', fix: 'Add an ElevenLabs key to .env.' },
  ],
  facts: { cores: 8, ram_gb: 16, gpu: null, free_disk_gb: 120 },
}

const open = async (answer) => {
  getMachines.mockResolvedValue(answer)
  const pinia = createPinia()
  setActivePinia(pinia)
  const session = useSessionStore()
  session.memberships = [{ company_id: 'c1', company_name: 'Studio', role: 'owner' }]
  session.selectCompany('c1')
  const view = mount(MachinesView, { global: { plugins: [PrimeVue, pinia] } })
  await flushPromises()
  return view
}

beforeEach(() => vi.clearAllMocks())

describe('MachinesView', () => {
  it('shows what the machine can do, what it cannot, and the fix', async () => {
    const text = (await open({ machines: [laptop], hint: null })).text()
    expect(text).toContain('media@laptop')
    expect(text).toContain('8 cores · 16 GB memory · no graphics card · 120 GB free')
    expect(text).toContain('Cut and render video')
    expect(text).toContain('Make a voice copy')
    expect(text).toContain('Add an ElevenLabs key to .env.')
  })

  it('says what to do when no machine runs', async () => {
    const text = (
      await open({ machines: [], hint: 'No media machine is running. Start a media worker.' })
    ).text()
    expect(text).toContain('No media machine is running')
  })
})
