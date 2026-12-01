import createPurifier from 'dompurify';

const purifier = createPurifier(window);
const forbidden = ['style', 'script', 'template', 'link', 'base', 'meta', 'iframe', 'object',
  'embed', 'form', 'select', 'textarea', 'button', 'audio', 'video', 'source'];
const properties = /^(?:color|background(?:-color)?|opacity|font(?:-family|-size|-style|-weight|-variant)?|line-height|letter-spacing|word-spacing|text-(?:align|decoration(?:-color|-line|-style|-thickness)?|transform|indent)|border(?:-(?:top|bottom|left|right|inline(?:-start|-end)?|block(?:-start|-end)?))?(?:-color|-style|-width|-radius)?|padding(?:-[\w-]+)?|margin(?:-[\w-]+)?|max-width|min-width|width|max-height|height|white-space|overflow-wrap|word-break|direction|unicode-bidi|list-style-type|vertical-align)$/;
const unsafeValue = /\\|(?:url|image-set|image|src|attr|var|paint|element|expression)\s*\(/i;

function safeDeclarations(declarations) {
  const result = [];
  for (const key of declarations) {
    const value = declarations.getPropertyValue(key);
    if (properties.test(key) && !unsafeValue.test(value)) {
      result.push(key + ':' + value + (declarations.getPropertyPriority(key) ? ' !important' : '') + ';');
    }
  }
  return result.join('');
}

function scopedRules(rules, id) {
  const result = [];
  for (const rule of rules) {
    if (rule.type === CSSRule.STYLE_RULE && !rule.selectorText.includes('&')) {
      const css = safeDeclarations(rule.style);
      const selector = rule.selectorText.replace(/#([\w-]+)/g, '#' + id + '--$1');
      if (css) result.push('#' + id + ' :is(' + selector + '){' + css + '}');
    } else if (rule.type === CSSRule.MEDIA_RULE || rule.type === CSSRule.SUPPORTS_RULE) {
      const keyword = rule.type === CSSRule.MEDIA_RULE ? '@media ' : '@supports ';
      result.push(keyword + rule.conditionText + '{' + scopedRules(rule.cssRules, id) + '}');
    }
  }
  return result.join('\n');
}

function safeImage(url) {
  // Card images use collection media. Remote links remain clickable, but raw
  // markup cannot initiate off-device image requests during offline reviews.
  if (!url || /^\s*(?:[\\/]|[a-z][a-z\d+.-]*:)/i.test(url)) return false;
  try {
    const image = new URL(url, document.baseURI);
    return image.href.startsWith(new URL('.', document.baseURI).href) &&
      !decodeURIComponent(image.pathname.split('/').pop()).includes('\\');
  } catch {
    return false;
  }
}

export function sanitize(html, id, scopeHeading) {
  const input = document.createElement('template');
  input.innerHTML = html;
  const styles = Array.from(input.content.querySelectorAll('style'), (node) => node.textContent);
  const content = purifier.sanitize(input.innerHTML, {
    USE_PROFILES: { html: true },
    RETURN_DOM_FRAGMENT: true,
    FORBID_TAGS: forbidden,
    FORBID_ATTR: ['srcset', 'ping', 'download', 'name', 'autofocus', 'accesskey', 'contenteditable', 'tabindex', 'is'],
  });
  for (const node of content.querySelectorAll('[style]')) {
    const css = safeDeclarations(node.style);
    if (css) node.setAttribute('style', css);
    else node.removeAttribute('style');
  }
  for (const img of content.querySelectorAll('img[src]')) {
    if (!safeImage(img.getAttribute('src'))) img.removeAttribute('src');
  }
  for (const checkbox of content.querySelectorAll('input')) {
    if (checkbox.type === 'checkbox') checkbox.disabled = true;
    else checkbox.remove();
  }
  for (const node of content.querySelectorAll('[id]')) {
    node.id = scopeHeading(node.id);
  }
  for (const link of content.querySelectorAll('a[href^="#"]')) {
    const hash = link.getAttribute('href').slice(1);
    try { link.setAttribute('href', '#' + scopeHeading(decodeURIComponent(hash))); }
    catch { link.removeAttribute('href'); }
  }
  if (styles.length && typeof CSSStyleSheet.prototype.replaceSync === 'function') {
    const sheet = new CSSStyleSheet();
    sheet.replaceSync(styles.join('\n'));
    const style = document.createElement('style');
    style.textContent = scopedRules(sheet.cssRules, id);
    if (style.textContent) content.prepend(style);
  }
  return content;
}

export function safeDiagram(svg) {
  return purifier.sanitize(svg, {
    USE_PROFILES: { svg: true, svgFilters: true },
    RETURN_DOM_FRAGMENT: true,
    FORBID_TAGS: ['foreignObject', 'image', 'script', 'a'],
  });
}
