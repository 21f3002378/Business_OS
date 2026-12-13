// jsdom has no matchMedia; PrimeVue's overlays (Select, Drawer) ask for it.
if (!window.matchMedia) {
  window.matchMedia = (query) => ({
    matches: false,
    media: query,
    onchange: null,
    addListener() {},
    removeListener() {},
    addEventListener() {},
    removeEventListener() {},
    dispatchEvent: () => false,
  })
}

// jsdom does not lay anything out; PrimeVue's Textarea watches its own size
globalThis.ResizeObserver ??= class {
  observe() {}
  unobserve() {}
  disconnect() {}
}

// jsdom cannot scroll
window.scrollTo = () => {}
