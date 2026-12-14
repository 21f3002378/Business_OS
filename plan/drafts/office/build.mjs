/**
 * Makes index.html (everything but draft B) and office-3d.js (draft B with Three.js).
 * Both open with a double click, without a server.
 *
 *   node build.mjs <folder that holds node_modules/three>
 *
 * The bundler is the one that Vite brings along in frontend/node_modules. Three.js is not a part
 * of the app: npm install --no-save three@0.187.0 in any empty folder is enough.
 */
import { readFileSync, writeFileSync } from 'node:fs'
import { createRequire } from 'node:module'
import { join, resolve } from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'

const here = fileURLToPath(new URL('.', import.meta.url))
const frontend = createRequire(join(here, '../../../frontend/package.json'))
const { build } = await import(pathToFileURL(frontend.resolve('rolldown')).href)

async function bundle(input, options = {}) {
  const { output } = await build({ input: join(here, 'src', input), write: false, output: { format: 'iife', minify: true, ...options.output }, resolve: options.resolve })
  return output[0].code
}

const page = readFileSync(join(here, 'src/page.html'), 'utf8')
const style = readFileSync(join(here, 'src/style.css'), 'utf8').replace(/\/\*.*?\*\//gs, '').replace(/\n\s*/g, '\n')
// A closing tag inside a string would end the script too early
const script = (await bundle('app.js')).replaceAll('</script', '<\\/script')
writeFileSync(join(here, 'index.html'), page.replace('/*STYLE*/', () => style).replace('/*SCRIPT*/', () => script))

// The MIT licence asks that its text travels with every copy
const LICENCE = `/*
With Three.js 0.187.0. The MIT License. Copyright 2010-2026 three.js authors.

Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation
files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy,
modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the
Software is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial portions of the
Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE
WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR
COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR
OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
*/`
const three = process.argv[2]
if (three) {
  const alias = { 'three/addons': resolve(three, 'node_modules/three/examples/jsm'), three$: resolve(three, 'node_modules/three/build/three.module.js') }
  const code = await bundle('real-3d.js', { resolve: { alias }, output: { name: 'Office3d', exports: 'named' } })
  writeFileSync(join(here, 'office-3d.js'), `${LICENCE}\n${code}`)
}
for (const name of ['index.html', ...(three ? ['office-3d.js'] : [])]) {
  console.log(name, Math.round(readFileSync(join(here, name)).length / 1024), 'KB')
}
