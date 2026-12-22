import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import * as companiesApi from '@/api/companies.js'
import { ApiError } from '@/api/client.js'
import CreateCompanyForm from '@/components/builder/CreateCompanyForm.vue'
import { useSessionStore } from '@/stores/session.js'

vi.mock('@/api/companies.js', () => ({ listTemplates: vi.fn(), createCompany: vi.fn() }))

const TEMPLATE = {
  key: 'product_maker',
  version: 1,
  name: 'Product maker',
  description: 'A business that makes and sells physical products.',
}

const COMPANY = {
  id: 'c-new',
  name: 'Sitara Candles',
  template_key: 'product_maker',
  template_version: 1,
  is_sample: true,
  timezone: 'Asia/Kolkata',
  currency: 'INR',
  role: 'owner',
  created_at: '2026-12-12T00:00:00Z',
}

beforeEach(() => {
  vi.resetAllMocks()
  localStorage.clear()
  setActivePinia(createPinia())
})

async function mountForm() {
  const wrapper = mount(CreateCompanyForm, { global: { plugins: [PrimeVue] } })
  await flushPromises()
  return wrapper
}

describe('CreateCompanyForm', () => {
  it('creates a sample company and switches to it', async () => {
    companiesApi.listTemplates.mockResolvedValue([TEMPLATE])
    companiesApi.createCompany.mockResolvedValue(COMPANY)
    const wrapper = await mountForm()

    // The only template is chosen for the owner, and its description is shown.
    expect(wrapper.text()).toContain(TEMPLATE.description)
    await wrapper.get('#company-name').setValue('  Sitara Candles ')
    await wrapper.get('#company-sample').setValue(true)
    await wrapper.get('form').trigger('submit')
    await flushPromises()

    expect(companiesApi.createCompany).toHaveBeenCalledWith({
      name: 'Sitara Candles',
      templateKey: 'product_maker',
      isSample: true,
    })
    expect(wrapper.emitted('created')).toEqual([[COMPANY]])
    expect(useSessionStore().currentCompanyId).toBe('c-new')
  })

  it('says what is missing before sending anything', async () => {
    companiesApi.listTemplates.mockResolvedValue([TEMPLATE, { ...TEMPLATE, key: 'other' }])
    const wrapper = await mountForm()

    await wrapper.get('form').trigger('submit')

    expect(wrapper.text()).toContain('Enter a name for your company.')
    expect(wrapper.text()).toContain('Choose the template closest to your business.')
    expect(companiesApi.createCompany).not.toHaveBeenCalled()
  })

  it("shows the server's message next to the field it is about", async () => {
    companiesApi.listTemplates.mockResolvedValue([TEMPLATE])
    companiesApi.createCompany.mockRejectedValue(
      new ApiError(422, 'unknown_template', 'Some details are missing or not valid.', [
        { field: 'template_key', message: 'Choose one of the listed templates.' },
      ]),
    )
    const wrapper = await mountForm()

    await wrapper.get('#company-name').setValue('Sitara Candles')
    await wrapper.get('form').trigger('submit')
    await flushPromises()

    expect(wrapper.text()).toContain('Some details are missing or not valid.')
    expect(wrapper.text()).toContain('Choose one of the listed templates.')
    expect(wrapper.emitted('created')).toBeUndefined()
  })

  it('explains when the templates cannot be loaded', async () => {
    companiesApi.listTemplates.mockRejectedValue(
      new ApiError(0, 'network_error', 'BusinessOS cannot be reached.'),
    )
    const wrapper = await mountForm()

    expect(wrapper.text()).toContain('BusinessOS cannot be reached.')
  })
})
