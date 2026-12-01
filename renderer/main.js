import ZeroMd from 'zero-md/src/zero-md.js';
import createPurifier from 'dompurify';
import { editorField, splitSource } from './source.js';
import { sanitize, safeDiagram } from './safe-html.js';

const sourceSelector = 'template[data-english-zmd-source]';
const mediaBase = new URL('.', document.baseURI);
const filenamePattern = /^[^/\\:*?"<>|#%\u0000-\u001f]+\.md$/i;
let serial = 0;
let mathQueue = Promise.resolve();
let diagramQueue = Promise.resolve();
let diagramLibrary;
let review;

function loadFile(url) {
  if (url.protocol !== 'file:') {
    return fetch(url, { credentials: 'same-origin' }).then((response) => {
      if (!response.ok) throw new Error('HTTP ' + response.status);
      return response.text();
    });
  }
  // Fetch does not support file: URLs in Chromium / legacy AnkiDroid.
  return new Promise((resolve, reject) => {
    const request = new XMLHttpRequest();
    request.open('GET', url.href);
    request.overrideMimeType('text/plain; charset=utf-8');
    request.timeout = 12000;
    request.onload = () => {
      if (request.status === 200 || request.status === 0) resolve(request.responseText);
      else reject(new Error('HTTP ' + request.status));
    };
    request.onerror = request.ontimeout = () => reject(new Error('Cannot read local media'));
    request.send();
  });
}

class AnkiZeroMd extends ZeroMd {
  async load() {
    await super.load();
    this.template = '';
    this.marked.use({
      walkTokens(token) {
        // Keep a math-labelled fence literal like any other fenced code.
        if (token.type === 'code' && /^math(?:\s|$)/i.test(token.lang || '')) token.lang = 'tex';
      },
    });
  }

  async read(object) {
    if (object.target !== 'body') return super.read(object);
    let text = this.markdown;
    if (this.src) {
      try {
        text = await loadFile(new URL(this.src, mediaBase));
      } catch (error) {
        throw new Error('Could not load ' + this.filename + '. Check that it is in collection.media.', { cause: error });
      }
    }
    text = text.replace(/^\uFEFF/, '');
    const hash = this.hash(text);
    return {
      ...object, text, hash, changed: this.body?.getAttribute('data-hash') !== hash,
      // The attachment and other media share the review document's media base.
      // A relative URI or heading fragment can therefore stay relative.
      baseUrl: '',
    };
  }

  get body() {
    return this.querySelector(':scope > .markdown-body');
  }

  async stamp(object) {
    if (object.target !== 'body') return super.stamp(object);
    const body = this.body;
    if (!body) return object;
    const fragment = sanitize(object.text, this.id, (id) => this.id + '--' + id);
    body.dir = 'auto';
    for (const block of bodyBlocks(fragment)) {
      if (!block.hasAttribute('dir') && !block.closest('[dir]')) block.dir = 'auto';
    }
    body.replaceChildren(fragment);
    body.setAttribute('data-hash', object.hash);
    return { ...object, stamped: true };
  }
}

function bodyBlocks(fragment) {
  return fragment.querySelectorAll('p,li,blockquote,h1,h2,h3,h4,h5,h6,th,td,summary');
}

function mathTypeset(body) {
  const math = window.MathJax;
  if (!math || !(/\\[([]/.test(body.textContent))) return Promise.resolve();
  const run = async () => {
    await math.startup?.promise;
    if (!body.isConnected || !body.getClientRects().length) return;
    if (typeof math.typesetPromise === 'function') await math.typesetPromise([body]);
    else if (math.Hub?.Queue) await new Promise((resolve) => math.Hub.Queue(['Typeset', math.Hub, body], resolve));
  };
  mathQueue = mathQueue.catch(() => {}).then(run);
  return mathQueue;
}

function getDiagramLibrary() {
  if (window.englishZmdMermaid) return Promise.resolve(window.englishZmdMermaid);
  if (!diagramLibrary) {
    diagramLibrary = new Promise((resolve, reject) => {
      const script = document.createElement('script');
      const finish = (error) => {
        script.remove();
        if (error) reject(error);
        else resolve(window.englishZmdMermaid);
      };
      script.src = new URL('_english-zmd-mermaid.js', mediaBase);
      script.onload = () => finish(window.englishZmdMermaid ? null : new Error('Mermaid failed to initialize'));
      script.onerror = () => finish(new Error('Missing renderer dependency _english-zmd-mermaid.js'));
      document.head.append(script);
    }).catch((error) => {
      diagramLibrary = undefined;
      throw error;
    });
  }
  return diagramLibrary;
}

async function renderDiagrams(body) {
  const blocks = body.querySelectorAll('pre[data-english-zmd-diagram]');
  for (const block of blocks) {
    const run = async () => {
      if (!block.isConnected || !block.getClientRects().length || block.dataset.diagramRendered) return;
      try {
        const mermaid = await getDiagramLibrary();
        if (!block.isConnected || !block.getClientRects().length) return;
        const dark = Boolean(body.closest('.nightMode,.night-mode,.night_mode'));
        mermaid.initialize({ startOnLoad: false, securityLevel: 'strict', htmlLabels: false, theme: dark ? 'dark' : 'default' });
        // Review documents may contain imported diagrams. Keep site configuration
        // and theme CSS under template control.
        const source = block.textContent
          .replace(/^\s*---\s*\n[\s\S]*?\n---\s*(?:\n|$)/, '')
          .replace(/%%\{[\s\S]*?\}%%/g, '');
        const container = document.createElement('div');
        container.className = 'english-zmd-diagram-stage';
        container.setAttribute('aria-hidden', 'true');
        body.append(container);
        let svg;
        try {
          ({ svg } = await mermaid.render('english-zmd-diagram-' + (++serial), source, container));
        } finally {
          container.remove();
        }
        if (!block.isConnected) return;
        const host = document.createElement('div');
        host.className = 'english-zmd-diagram';
        host.attachShadow({ mode: 'open' }).append(safeDiagram(svg));
        block.dataset.diagramRendered = 'true';
        block.replaceWith(host);
      } catch (error) {
        if (!block.isConnected) return;
        const notice = block.nextElementSibling;
        if (notice?.classList.contains('english-zmd-error')) notice.remove();
        block.after(diagnostic('Mermaid diagram: ' + (error.message || 'Could not render.'), () => renderDiagrams(body)));
      }
    };
    diagramQueue = diagramQueue.catch(() => {}).then(run);
    await diagramQueue;
  }
}

function element(tag, className, text) {
  const node = document.createElement(tag);
  node.className = className;
  if (text) node.textContent = text;
  return node;
}

function diagnostic(message, retry) {
  const notice = element('div', 'english-zmd-error', message);
  notice.setAttribute('role', 'status');
  if (retry) {
    const button = element('button', 'english-zmd-retry', 'Retry');
    button.type = 'button';
    button.addEventListener('click', retry);
    notice.append(' ', button);
  }
  return notice;
}

function attachmentLabel(part) {
  const control = element(part.lazy ? 'summary' : 'div', 'english-zmd-label');
  if (part.file) {
    const icon = element('span', 'english-zmd-icon', '📄');
    icon.setAttribute('aria-hidden', 'true');
    control.append(icon);
  }
  const text = element('bdi', 'english-zmd-label-text', part.file || part.label);
  control.append(text);
  if (part.lazy) {
    const arrow = element('span', 'english-zmd-arrow');
    arrow.setAttribute('aria-hidden', 'true');
    control.append(arrow);
  }
  return control;
}

async function createMarkdown(part, target) {
  const md = document.createElement('zero-md');
  md.id = 'english-zmd-' + (++serial);
  md.setAttribute('no-shadow', '');
  md.setAttribute('no-auto', '');
  if (part.file) {
    if (!filenamePattern.test(part.file)) throw new Error('Invalid Markdown filename: ' + part.file);
    md.filename = part.file;
    md.src = encodeURIComponent(part.file);
  } else md.markdown = part.text;
  const ready = new Promise((resolve) => md.addEventListener('zero-md-ready', resolve, { once: true }));
  target.replaceChildren(md);
  await ready;
  if (md.isConnected) await md.render({ goto: false });
  return md;
}

function appendPart(root, part) {
  const group = element(part.lazy ? 'details' : 'div', 'english-zmd-part');
  if (part.lazy || part.file) group.append(attachmentLabel(part));
  const target = element('div', 'english-zmd-content');
  group.append(target);
  root.append(group);
  let md;
  let pending;
  let mathFinished = false;
  const visible = () => group.isConnected && (!part.lazy || group.open);
  const show = () => {
    if (!visible() || pending) return;
    pending = (async () => {
      if (!md) {
        try {
          md = await createMarkdown(part, target);
        } catch (error) {
          const message = error.message.startsWith('Could not load') || error.message.startsWith('Invalid')
            ? error.message : 'Could not render ' + (part.file || 'this Markdown section') + ': ' + error.message;
          target.replaceChildren(diagnostic(message, show));
          return;
        }
      }
      if (!visible()) return;
      const body = md.body;
      if (!body) return;
      try {
        if (!mathFinished) {
          await mathTypeset(body);
          mathFinished = visible() && typeof window.MathJax?.typesetPromise === 'function';
        }
        if (visible()) await renderDiagrams(body);
      } catch (error) {
        target.append(diagnostic('MathJax could not typeset this section: ' + error.message, (event) => {
          event.currentTarget.parentElement.remove();
          show();
        }));
      }
    })().finally(() => { pending = undefined; });
  };
  if (part.lazy) group.addEventListener('toggle', show);
  else show();
}

function mount() {
  const source = document.querySelector(sourceSelector);
  if (!source) return;
  const sections = [];
  const parts = splitSource(editorField(source, sections), sections);
  if (review && !review.isConnected) {
    window.MathJax?.typesetClear?.([...review.querySelectorAll('.markdown-body')]);
    review = undefined;
  }
  source.removeAttribute('data-english-zmd-source');
  const container = source.parentElement.matches('[data-english-zmd-root]')
    ? source.parentElement : element('section', 'english-zmd');
  if (!parts.length) {
    if (container.isConnected) container.remove();
    else source.remove();
    return;
  }
  container.classList.add('english-zmd');
  container.setAttribute('aria-label', 'Extra description');
  if (container.isConnected) container.replaceChildren();
  else source.replaceWith(container);
  review = container;
  for (const part of parts) appendPart(container, part);
}

if (!customElements.get('zero-md')) customElements.define('zero-md', AnkiZeroMd);
window.englishZmd = { mount, createPurifier };
mount();
