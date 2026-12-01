import { build } from 'esbuild';
import { mkdir, readFile, readdir, writeFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { dirname, resolve } from 'node:path';

const project = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const output = resolve(project, 'runtime');
await mkdir(output, { recursive: true });
const options = {
  absWorkingDir: project,
  bundle: true,
  format: 'iife',
  platform: 'browser',
  target: ['chrome105'],
  minify: true,
  legalComments: 'eof',
  metafile: true,
};

const zeroMdOffline = {
  name: 'zero-md-offline',
  setup(plugin) {
    plugin.onLoad({ filter: /zero-md[/\\]src[/\\]lib[/\\]presets\.js$/ }, () => ({
      resolveDir: project,
      contents: [
        "import { Marked } from 'marked';",
        "import { baseUrl } from 'marked-base-url';",
        "import { markedHighlight } from 'marked-highlight';",
        "import { gfmHeadingId } from 'marked-gfm-heading-id';",
        "import markedAlert from 'marked-alert';",
        "import hljs from 'highlight.js/lib/common';",
        "import tex from 'highlight.js/lib/languages/latex';",
        "hljs.registerLanguage('latex', tex);",
        "export const STYLES = { preset: () => '' };",
        "export const LOADERS = {",
        "  marked: () => new Marked({ async: true }),",
        "  markedBaseUrl: () => baseUrl,",
        "  markedHighlight: () => markedHighlight,",
        "  markedGfmHeadingId: () => gfmHeadingId,",
        "  markedAlert: () => markedAlert,",
        "  hljs: () => hljs,",
        "  mermaid: () => ({ initialize() {}, async render(_id, code) {",
        "    const escaped = code.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');",
        "    return { svg: '<pre data-english-zmd-diagram>' + escaped + '</pre>' };",
        "  } }),",
        "  katex: () => { throw new Error('Unexpected KaTeX rendering request'); },",
        "};",
      ].join('\n'),
    }));
    plugin.onLoad({ filter: /zero-md[/\\]src[/\\]lib[/\\]katex-extension\.js$/ }, () => ({
      resolveDir: project,
      contents: "export { default } from './renderer/native-math.js';",
    }));
  },
};

const core = await build({
  ...options,
  entryPoints: ['renderer/main.js'],
  outfile: 'runtime/_english-zmd.js',
  define: { __VERSION__: '"3.1.9"' },
  plugins: [zeroMdOffline],
});
const diagrams = await build({
  ...options,
  entryPoints: ['renderer/mermaid.js'],
  outfile: 'runtime/_english-zmd-mermaid.js',
  plugins: [{
    name: 'share-dompurify',
    setup(plugin) {
      plugin.onResolve({ filter: /^dompurify$/ }, () => ({ path: 'dompurify', namespace: 'core-runtime' }));
      plugin.onLoad({ filter: /.*/, namespace: 'core-runtime' }, () => ({
        contents: 'export default window.englishZmd.createPurifier(window);',
      }));
    },
  }],
});
const manifests = [core.metafile, diagrams.metafile];
const packages = new Set();
for (const manifest of manifests) {
  for (const entry of Object.values(manifest.outputs)) {
    for (const [path, info] of Object.entries(entry.inputs)) {
      const root = path.match(/^(.*?node_modules\/(?:@[^/]+\/)?[^/]+)(?:\/|$)/g);
      if (!root || !info.bytesInOutput) continue;
      const local = path.split(/\/node_modules\//);
      const tail = local.pop().replace(/^node_modules\//, '');
      const name = tail.match(/^(?:@[^/]+\/)?[^/]+/)[0];
      const base = local.length ? local.join('/node_modules/') + '/node_modules/' : 'node_modules/';
      packages.add(base + name);
    }
  }
}
const notices = ['Third-party software in the English Markdown review bundles'];
for (const path of [...packages].sort()) {
  const folder = resolve(project, path);
  const metadata = JSON.parse(await readFile(resolve(folder, 'package.json'), 'utf8'));
  const files = (await readdir(folder)).filter((name) => /^(?:licen[cs]e|copying|notice)(?:[-.]|$)/i.test(name) && !name.endsWith('.mjs'));
  const texts = await Promise.all(files.map((name) => readFile(resolve(folder, name), 'utf8')));
  if (!texts.length && metadata.name === 'marked-alert') {
    texts.push(await readFile(resolve(project, 'renderer/marked-alert.LICENSE'), 'utf8'));
  }
  notices.push(`${metadata.name} ${metadata.version} (${metadata.license || 'see notice'})\n${texts.join('\n\n').trim()}`);
}
await writeFile(resolve(output, '_english-zmd-licenses.txt'), notices.join('\n\n----------\n\n') + '\n');
await writeFile(resolve(output, 'bundle-manifest.json'), JSON.stringify(manifests, null, 2));
