/** Made-up data of the Posts page (S46-11), as the API sends it. */

export const CHOICES = {
  platforms: [
    {
      key: 'youtube',
      name: 'YouTube',
      formats: [
        { key: 'video', label: 'Video' },
        { key: 'clip', label: 'Short' },
      ],
      usual_days: ['wed', 'sat'],
      usual_time: '18:00',
    },
    {
      key: 'instagram',
      name: 'Instagram',
      formats: [
        { key: 'clip', label: 'Reel' },
        { key: 'photo', label: 'Photo post' },
      ],
      usual_days: ['tue', 'thu', 'sat'],
      usual_time: '19:00',
    },
    {
      key: 'linkedin',
      name: 'LinkedIn',
      formats: [{ key: 'video', label: 'Video' }],
      usual_days: ['tue'],
      usual_time: '09:00',
    },
  ],
  goals: [
    { key: 'new_clients', label: 'Get new clients' },
    { key: 'show_work', label: 'Show finished work' },
    { key: 'sell_product', label: 'Sell more of a product' },
  ],
  per_month: { fewest: 1, most: 12 },
  most_tags: 15,
  most_contact_chars: 120,
  most_about_chars: 200,
  post_states: { proposed: 'Proposed', planned: 'Planned', skipped: 'Not used' },
}

export const SETTINGS = {
  platforms: { youtube: 2, instagram: 4 },
  goal: 'new_clients',
  goal_item_id: null,
  tags: ['#editing', '#studio'],
  contact_line: 'Message us on WhatsApp',
}

export function row(changes = {}) {
  return {
    type: 'order',
    id: 'o1',
    kind: 'video',
    title: 'Maths lesson in 10 minutes',
    line: "Talk, 'Maths lesson in 10 minutes', 12 min, wide, not posted yet",
    shape: '16:9',
    seconds: 720,
    finished_on: '2026-12-14',
    file_ids: ['f1'],
    has_link: false,
    can_give_clips: true,
    client_work: true,
    may_post: false,
    posted_on: [],
    about: '',
    sold: null,
    from_id: null,
    ...changes,
  }
}

export const MATERIAL = {
  work: [
    row(),
    row({
      id: 'o2',
      title: 'Our studio tour',
      client_work: false,
      may_post: true,
      file_ids: [],
      has_link: true,
    }),
  ],
  clips: [row({ type: 'clip', id: 'c1', kind: 'clip', title: 'The trick with fractions' })],
  products: [
    row({
      type: 'item',
      id: 'i1',
      kind: 'photo',
      title: 'Rose jar',
      line: "Photo, 'Rose jar', 12 sold, in stock",
      file_ids: [],
      client_work: false,
      may_post: false,
      sold: 12,
    }),
  ],
}

export function post(changes = {}) {
  return {
    id: 'p1',
    plan_id: 'plan1',
    platform: 'instagram',
    platform_name: 'Instagram',
    format: 'clip',
    format_label: 'Reel',
    day: '2027-01-12',
    at: '19:00',
    state: 'proposed',
    state_label: 'Proposed',
    new_clip: false,
    clip_file_id: null,
    material: {
      kind: 'video',
      title: 'Maths lesson in 10 minutes',
      line: "Talk, 'Maths lesson in 10 minutes', 12 min",
      about: '',
      shape: '16:9',
      seconds: 720,
      source: { type: 'order', id: 'o1', file_ids: ['f1'], link: null },
    },
    because: ['Goal: get new clients for talks.'],
    texts: {},
    texts_plain: false,
    show_price: false,
    posted_at: null,
    posted_link: null,
    ...changes,
  }
}

export function plan(changes = {}, posts = undefined) {
  return {
    id: 'plan1',
    month: '2027-01-01',
    state: 'proposed',
    state_label: 'Waits for your OK',
    by_code: false,
    goals: ['Get new clients'],
    facts: [],
    problems: [],
    decided_at: null,
    created_at: '2026-12-25T02:30:00Z',
    posts: posts ?? [
      post({ id: 'p2', day: '2027-01-14', platform: 'youtube', platform_name: 'YouTube' }),
      post(),
      post({
        id: 'p3',
        day: '2027-01-16',
        new_clip: true,
        material: { ...post().material, title: 'Diet talk' },
      }),
    ],
    ...changes,
  }
}

export const monthOf = (plans, changes = {}) => ({
  month: '2027-01',
  plans,
  planning: false,
  task_id: null,
  ...changes,
})

/** A post as the week's pack and the calendar send it. */
export function packPost(changes = {}) {
  return {
    ...post({ state: 'ready', state_label: 'Ready' }),
    texts: { Caption: 'Fractions made easy in one minute.', Hashtags: '#maths #school' },
    files: [{ id: 'f9', kind: 'video', size: 1000, content_url: '/api/v1/x/f9/content' }],
    link: null,
    writing: false,
    note: null,
    ...changes,
  }
}

export function weekOf(posts, changes = {}) {
  return {
    monday: '2027-01-11',
    sunday: '2027-01-17',
    posts,
    earlier: [],
    size_bytes: 1000,
    too_big: false,
    most_mb: 1024,
    ...changes,
  }
}

export const NUMBERS = {
  hints: [
    'From YouTube’s zip, upload the file Table data.csv.',
    'Instagram: export your posts as CSV.',
    'LinkedIn gives .xls: open it in Excel and save it as .xlsx.',
  ],
  exports: [],
  lines: [],
  answers: [],
}
