const escapeHtml = (text) => text.replace(/[&<>]/g, (ch) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' })[ch]);

function mathToken(name, level, pattern) {
  return {
    name, level,
    start(source) {
      const index = source.search(level === 'block' ? /(?:^|\n)(?=[ \t]{0,3}(?:\\\[|\$\$))/ : /\\[([]|\$/);
      if (index >= 0) return index;
    },
    tokenizer(source) {
      const match = source.match(pattern);
      if (!match) return;
      const [, opener, ...groups] = match;
      const text = groups.find((group) => group !== undefined);
      return { type: name, raw: match[0], text, display: opener === '\\[' || opener === '$$' };
    },
    renderer({ text, display }) {
      const content = escapeHtml(text);
      return display
        ? `<span class="english-zmd-math" dir="ltr">\\[${content}\\]</span>`
        : `<span class="english-zmd-math" dir="ltr">\\(${content}\\)</span>`;
    },
  };
}

export default function nativeMath() {
  return {
    extensions: [
      mathToken('ankiNativeInline', 'inline', /^(\\\()((?:\\[^]|[^\\\n])*?)\\\)/),
      mathToken('ankiNativeDisplayInline', 'inline', /^(\\\[)((?:\\[^]|[^\\])*?)\\\]/),
      mathToken('ankiDollarInline', 'inline', /^(\$)(?![\s$])((?:\\[^\n]|[^\\\n$])*?[^\s\\$]|\S)\$(?![\d$])/),
      mathToken('ankiDollarDisplayInline', 'inline', /^(\$\$)(?!\$)((?:\\[^]|[^\\])*?)\$\$(?!\$)/),
      mathToken('ankiNativeDisplayBlock', 'block', /^[ ]{0,3}(\\\[)((?:\\[^]|[^\\])*?)\\\][ \t]*(?:\n|$)/),
      mathToken('ankiDollarDisplayBlock', 'block', /^[ ]{0,3}(\$\$)(?!\$)((?:\\[^]|[^\\])*?)\$\$(?!\$)[ \t]*(?:\n|$)/),
    ],
  };
}
