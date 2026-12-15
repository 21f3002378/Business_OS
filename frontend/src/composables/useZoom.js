/**
 * Moving around in the drawn office: drag, wheel, two fingers and keys. While it moves, the
 * picture is only shifted and scaled; when it stands still it is drawn sharply again.
 */

import { fitView, keepInside, zoomAt } from '@/lib/office.js'

/**
 * @param {object} options
 * @param {HTMLElement} options.stage what is touched
 * @param {HTMLElement} options.world what moves
 * @param {{ x: number, y: number, w: number, h: number }} options.bounds of the picture
 * @param {number} options.unit pixels of one metre in the picture
 * @param {(view: { k: number, x: number, y: number }) => void} options.onMove
 * @param {(point: { x: number, y: number }) => void} options.onTap
 */
export function useZoom({ stage, world, bounds, unit, onMove, onTap }) {
  const calm = window.matchMedia('(prefers-reduced-motion: reduce)')
  let view = { k: 1, x: 0, y: 0 }
  let frame = { w: 1, h: 1 }
  let touched = false
  let animation = 0
  let rest = 0
  const limits = () => {
    const all = fitView(bounds, frame).k
    return { min: all * 0.8, max: Math.max(all * 2, 170 / unit) }
  }

  function draw() {
    world.style.transform = `translate(${view.x}px, ${view.y}px) scale(${view.k})`
    onMove(view)
  }

  function moving() {
    world.style.willChange = 'transform'
    clearTimeout(rest)
    // Standing still for a moment: let the browser draw it again in the new size
    rest = setTimeout(() => (world.style.willChange = 'auto'), 180)
  }

  function set(next) {
    view = keepInside(next, bounds, frame)
    moving()
    draw()
  }

  /** Glide there, so that the eye can follow. */
  function glide(next, time = 520) {
    cancelAnimationFrame(animation)
    const from = view
    const to = keepInside(next, bounds, frame)
    if (calm.matches) return set(to)
    const began = performance.now()
    const step = (now) => {
      const part = Math.min(1, (now - began) / time)
      const soft = 1 - Math.pow(1 - part, 3)
      // The size grows by factors, so that it looks even
      const k = from.k * Math.pow(to.k / from.k, soft)
      const share = to.k === from.k ? soft : (k - from.k) / (to.k - from.k)
      view = { k, x: from.x + (to.x - from.x) * share, y: from.y + (to.y - from.y) * share }
      moving()
      draw()
      if (part < 1) animation = requestAnimationFrame(step)
    }
    animation = requestAnimationFrame(step)
  }

  const all = () => fitView(bounds, frame)

  function measure() {
    const box = stage.getBoundingClientRect()
    // Not on the screen, for example while another view is open
    if (box.width < 1 || box.height < 1) return
    const middle = { x: (frame.w / 2 - view.x) / view.k, y: (frame.h / 2 - view.y) / view.k }
    const first = frame.w === 1
    frame = { w: box.width, h: box.height }
    if (first || !touched) {
      view = all()
    } else {
      view = { k: view.k, x: frame.w / 2 - middle.x * view.k, y: frame.h / 2 - middle.y * view.k }
    }
    set(view)
  }
  const sizes = new ResizeObserver(measure)
  sizes.observe(stage)
  // Before the first measuring by the observer, so that nothing is drawn in the wrong place
  measure()

  // --- Mouse and fingers
  const fingers = new Map()
  let moved = 0
  let pinch = null
  const at = (event) => {
    const box = stage.getBoundingClientRect()
    return { x: event.clientX - box.left, y: event.clientY - box.top }
  }

  function down(event) {
    if (event.target.closest('[data-still]')) return
    cancelAnimationFrame(animation)
    fingers.set(event.pointerId, at(event))
    moved = 0
    pinch = null
  }

  function move(event) {
    if (!fingers.has(event.pointerId)) return
    const before = fingers.get(event.pointerId)
    const now = at(event)
    fingers.set(event.pointerId, now)
    if (fingers.size === 1) {
      moved += Math.hypot(now.x - before.x, now.y - before.y)
      if (moved < 5) return
      if (!stage.hasPointerCapture(event.pointerId)) stage.setPointerCapture(event.pointerId)
      touched = true
      set({ k: view.k, x: view.x + now.x - before.x, y: view.y + now.y - before.y })
      return
    }
    const [one, two] = [...fingers.values()]
    const apart = Math.hypot(one.x - two.x, one.y - two.y)
    const middle = { x: (one.x + two.x) / 2, y: (one.y + two.y) / 2 }
    if (pinch) {
      touched = true
      moved = 99
      const next = zoomAt(view, middle, apart / pinch.apart, limits())
      set({ ...next, x: next.x + middle.x - pinch.middle.x, y: next.y + middle.y - pinch.middle.y })
    }
    pinch = { apart, middle }
  }

  function up(event) {
    if (!fingers.delete(event.pointerId)) return
    pinch = null
    if (event.type === 'pointerup' && moved < 5) onTap(at(event))
  }

  function wheel(event) {
    if (event.target.closest('[data-scrolls]')) return
    event.preventDefault()
    cancelAnimationFrame(animation)
    touched = true
    const factor = Math.exp(-event.deltaY * (event.ctrlKey ? 0.01 : 0.0016))
    set(zoomAt(view, at(event), factor, limits()))
  }

  function key(event) {
    if (event.target.closest('input, textarea, [data-still]')) return
    const by = 70
    const steps = {
      ArrowLeft: [by, 0],
      ArrowRight: [-by, 0],
      ArrowUp: [0, by],
      ArrowDown: [0, -by],
    }
    if (steps[event.key]) {
      touched = true
      const [x, y] = steps[event.key]
      glide({ k: view.k, x: view.x + x, y: view.y + y }, 160)
    } else if (event.key === '+' || event.key === '=') api.zoomBy(1.35)
    else if (event.key === '-') api.zoomBy(1 / 1.35)
    else if (event.key === '0') api.showAll()
    else return
    event.preventDefault()
  }

  stage.addEventListener('pointerdown', down)
  stage.addEventListener('pointermove', move)
  stage.addEventListener('pointerup', up)
  stage.addEventListener('pointercancel', up)
  stage.addEventListener('wheel', wheel, { passive: false })
  stage.addEventListener('keydown', key)

  const api = {
    get view() {
      return view
    },
    get frame() {
      return frame
    },
    zoomBy(factor) {
      touched = true
      glide(zoomAt(view, { x: frame.w / 2, y: frame.h / 2 }, factor, limits()), 260)
    },
    showAll() {
      touched = false
      glide(all())
    },
    /** Bring a point of the picture into the middle, at least this near. */
    goTo(point, k, share = 0.5) {
      touched = true
      const near = Math.min(limits().max, Math.max(view.k, k))
      glide({ k: near, x: frame.w * share - point.x * near, y: frame.h / 2 - point.y * near })
    },
    /** Only as far as needed to see the point. */
    reveal(point, edge = 90) {
      const x = point.x * view.k + view.x
      const y = point.y * view.k + view.y
      const dx = Math.max(edge - x, 0) + Math.min(frame.w - edge - x, 0)
      const dy = Math.max(edge - y, 0) + Math.min(frame.h - edge - y, 0)
      if (dx || dy) {
        touched = true
        glide({ k: view.k, x: view.x + dx, y: view.y + dy }, 300)
      }
    },
    destroy() {
      cancelAnimationFrame(animation)
      clearTimeout(rest)
      sizes.disconnect()
      stage.removeEventListener('pointerdown', down)
      stage.removeEventListener('pointermove', move)
      stage.removeEventListener('pointerup', up)
      stage.removeEventListener('pointercancel', up)
      stage.removeEventListener('wheel', wheel)
      stage.removeEventListener('keydown', key)
    },
  }
  return api
}
