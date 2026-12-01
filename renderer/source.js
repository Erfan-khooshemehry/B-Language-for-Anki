function editorBlock(node) {
  return node.nodeType === Node.ELEMENT_NODE &&
    ['DIV', 'P'].includes(node.tagName) && !node.attributes.length;
}

function editorSpace(node) {
  return node.tagName === 'SPAN' && (
    node.classList.contains('Apple-converted-space') ||
    (node.attributes.length === 1 && node.style.length === 1 && node.style.whiteSpace.startsWith('pre'))
  );
}

const fenceBoundary = /^ {0,3}(\x60{3,}|~{3,})(.*)$/;

export function editorField(template, sections) {
  const raw = template.content.querySelector('xmp');
  if (!raw) return fieldSource(template.content, sections);
  // The raw-text element preserves angle brackets from Android's plain-text
  // editor before the HTML parser can reinterpret them. Protect code while
  // interpreting the editor's actual line breaks and any intentional markup.
  const pieces = raw.textContent.split(/(<br\s*\/?>|<\/?(?:div|p)>|\r?\n)/gi);
  let fence;
  for (let index = 0; index < pieces.length; index += 2) {
    const line = pieces[index];
    const boundary = line.replace(/&nbsp;/gi, ' ').match(fenceBoundary);
    if (fence) {
      if (boundary && boundary[1][0] === fence[0] && boundary[1].length >= fence.length &&
          !boundary[2].trim()) fence = undefined;
      else pieces[index] = line.replaceAll('<', '&lt;');
    } else if (boundary && (boundary[1][0] === '~' || !boundary[2].includes('\x60'))) {
      fence = boundary[1];
    } else {
      pieces[index] = line.replace(/(\x60+)([^]*?)\1(?!\x60)/g, (code) => code.replaceAll('<', '&lt;'));
    }
  }
  const decoded = document.createElement('template');
  decoded.innerHTML = pieces.join('');
  return fieldSource(decoded.content, sections);
}

// Anki's rich-text editor represents lines as divs/paragraphs or BRs and
// represents repeated spaces as NBSPs. Preserve remaining HTML as source.
export function fieldSource(parent, sections) {
  let text = '';
  let previousBlock = false;
  let first = true;
  for (const node of parent.childNodes) {
    if (node.nodeType === Node.TEXT_NODE) {
      const value = node.data.replace(/\u00a0/g, ' ');
      if (previousBlock && value && !value.startsWith('\n')) text += '\n';
      text += value;
      previousBlock = false;
    } else if (node.nodeType === Node.ELEMENT_NODE) {
      if (node.tagName === 'BR') {
        text += '\n';
        previousBlock = false;
      } else if (editorBlock(node)) {
        if (!first && (previousBlock || !text.endsWith('\n'))) text += '\n';
        if (!(node.childNodes.length === 1 && node.firstChild.nodeName === 'BR')) {
          text += fieldSource(node, sections);
        }
        previousBlock = true;
      } else if (editorSpace(node)) {
        text += node.textContent.replace(/\u00a0/g, ' ');
        previousBlock = false;
      } else if (node.matches('details.extra-md-collapse') && sections) {
        const details = node.cloneNode(true);
        const summary = details.querySelector(':scope > summary');
        const label = summary?.textContent.trim() || 'Show additional information';
        summary?.remove();
        text += '\n\n\u001e' + sections.push({ label, text: fieldSource(details) }) + '\u001e\n\n';
        previousBlock = false;
      } else {
        if (previousBlock) text += '\n';
        text += node.outerHTML;
        previousBlock = false;
      }
    }
    first = false;
  }
  return text.replace(/\r\n?/g, '\n');
}

const directive = /\[(?:(Collapsible_Markdown)|Markdown):[ \t]*([^\][\r\n]+?\.md)[ \t]*\]/gi;
const attachmentLine = /^[ ]{0,3}(?:\[(?:Collapsible_Markdown|Markdown):[ \t]*[^\][\r\n]+?\.md[ \t]*\][ \t]*)+$/i;

export function splitSource(source, sections) {
  const parts = [];
  let inline = [];
  let fence;
  let htmlLiteral;
  const flush = () => {
    const text = inline.join('\n');
    if (text.trim()) parts.push({ text });
    inline = [];
  };
  for (const line of source.split('\n')) {
    const boundary = line.match(fenceBoundary);
    if (fence) {
      if (boundary && boundary[1][0] === fence[0] && boundary[1].length >= fence.length &&
          !boundary[2].trim()) fence = undefined;
    } else if (htmlLiteral) {
      if (new RegExp('</' + htmlLiteral + '\\s*>', 'i').test(line)) htmlLiteral = undefined;
    } else if (boundary && (boundary[1][0] === '~' || !boundary[2].includes('\x60'))) {
      fence = boundary[1];
    } else if (/^ {0,3}<(?:pre|code|style|script)\b/i.test(line)) {
      const tag = line.match(/^ {0,3}<([a-z]+)/i)[1];
      if (!new RegExp('</' + tag + '\\s*>', 'i').test(line)) htmlLiteral = tag;
    } else if (attachmentLine.test(line)) {
      flush();
      for (const match of line.matchAll(directive)) parts.push({ file: match[2].trim(), lazy: Boolean(match[1]) });
      continue;
    } else {
      const marker = line.match(/^\u001e(\d+)\u001e$/);
      const part = marker && sections[Number(marker[1]) - 1];
      if (part) {
        flush();
        if (part.text.trim()) parts.push({ ...part, lazy: true });
        continue;
      }
    }
    inline.push(line);
  }
  flush();
  return parts;
}
