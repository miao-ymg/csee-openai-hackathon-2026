async function previewInEditor(editor, addition) {
  return editor.evaluate((field, addition) => {
    if (!document.hasFocus() || document.visibilityState !== 'visible' || window.visualViewport?.scale !== 1) return null;
    const box = field.getBoundingClientRect();
    const style = getComputedStyle(field);
    const leftInset = parseFloat(style.paddingLeft);
    const topInset = parseFloat(style.paddingTop);
    const fontSize = parseFloat(style.fontSize);
    const lineHeight = parseFloat(style.lineHeight);
    const textWidth = field.clientWidth - leftInset - parseFloat(style.paddingRight);
    if (!(textWidth > 0 && lineHeight > 0)) return null;

    const clip = {
      left: Math.max(0, box.left + field.clientLeft + leftInset),
      right: Math.min(innerWidth, box.left + field.clientLeft + leftInset + textWidth),
      top: Math.max(0, box.top + field.clientTop + topInset),
      bottom: Math.min(innerHeight, box.top + field.clientTop + field.clientHeight - parseFloat(style.paddingBottom)),
    };
    if (clip.right <= clip.left || clip.bottom <= clip.top) return null;
    const ctx = new OffscreenCanvas(1, 1).getContext('2d');
    ctx.font = [style.fontStyle, style.fontWeight, style.fontSize, style.fontFamily].join(' ');

    function wrap(text) {
      return text.split('\n').flatMap(paragraph => {
        const lines = [];
        let line = '';
        for (const word of paragraph.match(/\S+|\s+/gu) ?? []) {
          if (line && ctx.measureText(line + word).width > textWidth) {
            lines.push(line);
            line = '';
          }
          if (ctx.measureText(word).width <= textWidth) {
            line += word;
            continue;
          }
          for (const character of word) {
            if (line && ctx.measureText(line + character).width > textWidth) {
              lines.push(line);
              line = '';
            }
            line += character;
          }
        }
        return [...lines, line];
      });
    }

    const firstLine = field.value ? wrap(field.value).length + 1 : 0;
    const textTop = box.top + field.clientTop + topInset - field.scrollTop;
    const textLeft = box.left + field.clientLeft + leftInset - field.scrollLeft;
    const lines = wrap(addition).map((text, index) => ({
      text,
      x: textLeft - clip.left,
      y: textTop + (firstLine + index) * lineHeight - clip.top,
    })).filter(line => line.text && line.y < clip.bottom - clip.top && line.y + lineHeight > 0);
    if (!lines.length) return null;

    return {
      screenX, screenY, outerHeight, viewportHeight: innerHeight, deviceScale: devicePixelRatio,
      x: clip.left, y: clip.top, width: clip.right - clip.left, height: clip.bottom - clip.top,
      fontSize, lineHeight, lines,
    };
  }, addition, { timeout: 500 });
}

module.exports = { previewInEditor };
