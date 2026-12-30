// Run in the offline browser after fonts settle. Never execute strategy text.
prepare => {
  const all = (selector, root = document) => Array.from(root.querySelectorAll(selector));
  const rect = el => el.getBoundingClientRect();
  const midX = el => rect(el).left + rect(el).width / 2;
  const midY = el => rect(el).top + rect(el).height / 2;
  const errors = new Set();
  const check = (ok, key) => { if (!ok) errors.add(key); };
  const close = (a, b) => Math.abs(a - b) <= 1;
  const at = (line, x) => line.y + (line.end - line.y) * (x - line.x) / (line.right - line.x);

  // Keep balanced lines unless the browser actually split a Chinese word.
  if (prepare) {
    const segmenter = new Intl.Segmenter('zh', {granularity:'word'});
    const range = document.createRange();
    for (const el of all('.node-key .val')) {
      for (const node of [...el.childNodes]) {
        if (node.nodeType !== Node.TEXT_NODE || !/\p{Script=Han}/u.test(node.data)) continue;
        const words = Array.from(segmenter.segment(node.data));
        const split = words.some(({segment,index,isWordLike}) => {
          if (!isWordLike || segment.length < 2 || !/\p{Script=Han}/u.test(segment)) return false;
          range.setStart(node,index);
          range.setEnd(node,index+segment.length);
          return range.getClientRects().length > 1;
        });
        if (!split) continue;

        // Prefer clause boundaries. Fall back to individual words in tight columns.
        const clauses = [];
        for (const {segment} of words) {
          if (!clauses.length || /^(和|与|與|或)$/.test(segment) || /[的，。；、]$/.test(clauses.at(-1)))
            clauses.push('');
          clauses[clauses.length-1] += segment;
        }
        const height = el.offsetHeight;
        const trial = document.createElement('span');
        node.replaceWith(trial);
        for (const parts of [clauses, words.map(w => w.segment)]) {
          trial.replaceChildren(...parts.map(text => {
            const span = document.createElement('span');
            span.className = 'num-range';
            span.textContent = text;
            return span;
          }));
          if (el.scrollWidth <= el.clientWidth && el.offsetHeight <= height && !measureLines(el).short) break;
          trial.replaceChildren();
        }
        if (!trial.childNodes.length) trial.replaceWith(node);
      }
    }
  }

  for (const chart of all('.atlas-chart')) {
    const map = chart.querySelector('.atlas-map');
    const layer = chart.querySelector('.leaders');
    const origin = rect(chart);
    const rows = all('.node-key li', chart);
    const points = new Map(all('g', map).map(n => [n.dataset.node, n]));
    const circles = all('text', map).map(n => n.parentElement.querySelector('circle'));
    const lines = [];
    const coordinates = new Set([...points.values()].map(node => {
      const pos = node.transform.baseVal[0].matrix;
      return pos.e + ',' + pos.f;
    }));
    check(points.size === Number(map.dataset.points) &&
          all('line',map).length === Number(map.dataset.edges) &&
          all('line',map).every(edge => [1,2].every(i =>
            coordinates.has(edge.getAttribute('x'+i) + ',' + edge.getAttribute('y'+i)))),
          'tree_geometry');
    if (prepare) {
      layer.replaceChildren();
      for (const row of rows) row.style.marginTop = '';
      chart.style.setProperty('--map-w', rect(map).width + 'px');
      chart.style.setProperty('--map-h', rect(map).height + 'px');
    }
    const list = chart.querySelector('.node-key');
    const dots = circles.map(c => ({x:midX(c), y:midY(c), node:c.parentElement}));
    function valid(line, earlier) {
      return earlier.every(prev => {
        const start = Math.max(prev.x, line.x);
        return at(prev, start) < at(line, start);
      }) && dots.every(c => c.node === line.point || c.x <= line.x || Math.abs(at(line, c.x)-c.y) > 5);
    }
    // Measure each rendered fragment, including text inside number wrappers.
    function textBoxes(row) {
      const range = document.createRange(), boxes = [];
      const walker = document.createTreeWalker(row, NodeFilter.SHOW_TEXT);
      for (let node; (node = walker.nextNode());) {
        if (!node.data.trim() || node.parentElement.closest('svg')) continue;
        range.selectNodeContents(node);
        boxes.push(...range.getClientRects());
      }
      return boxes;
    }
    function hits(line, boxes, dy=0) {
      return boxes.some(box => {
        const left = Math.max(line.x, box.left-2), right = Math.min(line.right, box.right+2);
        if (left > right) return false;
        const a = at(line, left), b = at(line, right);
        return Math.min(a,b) <= box.bottom+dy+2 && Math.max(a,b) >= box.top+dy-2;
      });
    }
    function target(row) {
      const point = points.get(row.dataset.node), mark = row.querySelector('.node-mark');
      return {point, x:midX(point), y:midY(point), right:midX(mark), end:midY(mark)};
    }
    if (prepare) {
      const free = Math.max(0, rect(map).height - rect(list).height);
      const gap = free / Math.max(rows.length, 1);
      const rowGap = parseFloat(getComputedStyle(list).rowGap);
      const entries = rows.map(row => {
        const {top,height} = rect(row);
        return {row, base:target(row), boxes:textBoxes(row), top, height};
      });
      // Try nearby heights first. Keep enough space for all remaining rows.
      function plan(order) {
        const placed = [];
        let next = rect(list).top, remaining = free;
        for (const item of order) {
          const {base, boxes, top, height} = item;
          const ideal = order.length >= 4 ? (placed.length ? gap : gap/2) : base.y-base.end+top-next;
          const offsets = [Math.max(0, Math.min(remaining,ideal)), 0, remaining];
          for (let k=4; k<remaining; k+=4) offsets.push(k);
          offsets.sort((a,b) => Math.abs(a-ideal)-Math.abs(b-ideal));
          const offset = offsets.find(d => {
            const dy = next+d-top, line = {...base,end:base.end+dy};
            return valid(line,placed) && !hits(line,boxes,dy) &&
              placed.every(prev => !hits(prev,boxes,dy) && !hits(line,prev.boxes,prev.dy));
          });
          if (offset === undefined) return null;
          const dy = next+offset-top;
          placed.push({...base, end:base.end+dy, row:item.row, boxes, dy, offset});
          next += offset + height + rowGap;
          remaining -= offset;
        }
        return placed;
      }
      let placement = plan(entries);
      for (let i=1; !placement && i<entries.length; i++) {
        const swapped = entries.slice();
        [swapped[i-1],swapped[i]] = [swapped[i],swapped[i-1]];
        placement = plan(swapped);
      }
      if (!placement) { errors.add('tree_leader'); continue; }
      for (const {row,offset} of placement) {
        row.style.marginTop = offset + 'px';
        list.append(row);
      }
      for (const row of list.children) {
        const {x,y,right,end} = target(row);
        const line = document.createElementNS('http://www.w3.org/2000/svg','line');
        for (const [name,value] of Object.entries({x1:x-origin.x, y1:y-origin.y,
            x2:right-origin.x, y2:end-origin.y})) line.setAttribute(name, value);
        layer.append(line);
      }
    }
    const labels = rows.flatMap(textBoxes);
    for (const [index,row] of [...list.children].entries()) {
      const segment = layer.children[index], line = target(row);
      if (segment?.tagName !== 'line') { errors.add('tree_leader'); continue; }
      const matrix = segment.getScreenCTM();
      const start = new DOMPoint(segment.x1.baseVal.value,segment.y1.baseVal.value).matrixTransform(matrix);
      const end = new DOMPoint(segment.x2.baseVal.value,segment.y2.baseVal.value).matrixTransform(matrix);
      check(getComputedStyle(segment).strokeDasharray === '8px, 6px' &&
        close(start.x,line.x) && close(start.y,line.y) && close(end.x,line.right) && close(end.y,line.end) &&
        valid(line,lines), 'tree_leader');
      check(!hits({x:start.x,y:start.y,right:end.x,end:end.y}, labels), 'leader_text_overlap');
      lines.push(line);
    }
    check(layer.children.length === rows.length, 'tree_leader');
  }
  // Use the same character positions for punctuation, phrase and line-length checks.
  function measureLines(el) {
    const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    const range = document.createRange();
    const lines = [];
    let top, hardBreak = false;
    const explicit = new Set([0]);
    const preLine = getComputedStyle(el).whiteSpace === 'pre-line';
    for (let node; (node = walker.nextNode());) {
      for (let i=0; i<node.length; i++) {
        if (preLine && node.data[i] === '\n') hardBreak = true;
        if (!node.data[i].trim()) continue;
        range.setStart(node, i);
        range.setEnd(node, i+1);
        const y = range.getBoundingClientRect().top;
        if (!lines.length || y > top + 12) {
          top = y;
          if (hardBreak) explicit.add(lines.length);
          lines.push('');
        }
        hardBreak = false;
        lines[lines.length-1] += node.data[i];
      }
    }
    explicit.add(lines.length);
    const short = lines.some((line,i) => {
      if (explicit.has(i) && explicit.has(i+1)) return false;
      const chars = line.replace(/\p{P}/gu, '');
      return /[\u3400-\u9fff]/.test(chars) && chars.length <= 3;
    });
    return {lines, short};
  }
  function checkLines(el, centered=false) {
    const {lines, short} = measureLines(el);
    check(!short, 'short_line');
    if (centered) check(lines.every(line => !/[，。,.]$/.test(line)), 'trailing_punctuation');
    if (lines.length < 2) return;
    const text = lines.join('');
    let boundary = 0;
    const phrases = Array.from(text.matchAll(/(?:提高|降低|增加|减少|減少)[+−-]?\d+(?:[.,]\d+)*[%％]?/g));
    for (const line of lines) {
      boundary += line.length;
      check(phrases.every(m => boundary <= m.index || boundary >= m.index+m[0].length), 'split_modifier');
    }
  }
  for (const el of all('.val,.effects span,.tree-note,.reminder:not(:has(.val)),.alert,.notice,.update p,.update>div,.lede,.answer,.rate-notes small')) {
    if (el.offsetHeight > 50) checkLines(el);
  }
  for (const group of all('.cards')) {
    const cards = all('.tile', group);
    const steps = group.classList.contains('steps');
    const vertical = group.classList.contains('vertical');
    const choice = group.classList.contains('options');
    const connectors = cards.length - 1;
    check(all('.arrow',group).length === (steps ? connectors : 0) &&
          (steps || !/[→↓]/.test(group.textContent)), 'step_arrow');
    check(all('.either',group).length === (choice ? connectors : 0), 'choice_marker');
    if (choice) {
      const suffix = cards.length === 2 ? / · 二[选選]一$/ : / · 三[选選]一$/;
      check(suffix.test(group.previousElementSibling.textContent), 'choice_title');
    }
    for (const [i,card] of cards.entries()) {
      if (steps) {
        const arrow = card.querySelector('.arrow');
        check(i ? (vertical ? arrow?.tagName === 'svg' : arrow?.textContent === '→') : !arrow, 'step_arrow');
        if (vertical && i && arrow) {
          const upper = rect(arrow).top - rect(cards[i-1]).bottom;
          const lower = rect(card).top - rect(arrow).bottom;
          check(upper >= 2 && lower >= 2 && close(upper, lower) && rect(arrow).height === 20 &&
                rect(arrow).width === 20 && getComputedStyle(arrow).strokeWidth === '3px', 'arrow_spacing');
        }
      }
      for (const line of all('.actions>div',card)) checkLines(line, steps && !vertical);
      const box = rect(card);
      const title = card.querySelector('.cap strong');
      check(getComputedStyle(card).borderLeftWidth === '1px', 'card_border');
      if (!vertical) {
        check(close(box.height,rect(cards[0]).height) &&
              close(rect(title).top,rect(cards[0].querySelector('.cap strong')).top), 'card_alignment');
        if (steps) {
          const num = rect(card.querySelector('.order'));
          check(close(num.left-box.left-1,20) && close(num.top-box.top-1,16) &&
                close(midX(title),midX(card)), 'step_alignment');
          checkLines(title, true);
        }
      }
      if (choice && i) {
        const marker = card.querySelector('.either');
        const style = marker && getComputedStyle(marker);
        check(marker && marker.textContent === '或' && close(rect(marker).width,48) &&
              close(rect(marker).height,48) && close(midY(marker),midY(card)) &&
              close(midX(marker),box.left-9) && close(midX(marker),rect(cards[i-1]).right+9) &&
              style.backgroundColor === 'rgb(26, 27, 23)' && style.borderLeftWidth === '2px',
              'choice_marker');
      }
    }
  }
  for (const board of all('.rune-board,.master-grid')) {
    const cells = [...board.children];
    check(cells.length === 12 && new Set(cells.map(el => rect(el).left)).size === 3 &&
          new Set(cells.map(el => rect(el).top)).size === 4, 'master_grid');
  }
  for (const el of all('.cells')) {
    check(all('span',el).length === all('b',el).length+1 &&
          all('b',el).every(b => ['>', '=', '+', '或'].includes(b.textContent)), 'cell_separator');
  }
  for (const money of all('.amount .money')) {
    check(close(midX(money),midX(money.closest('.hourly'))), 'rate_alignment');
  }
  for (const el of all('.tile,.val,.key,.brief>div,.actions,.money,.rune-board span,.cells span,.node-key li,.metric')) {
    check(el.scrollWidth <= el.clientWidth + 1 && el.scrollHeight <= el.clientHeight + 1, 'layout_overflow');
  }
  return [...errors];
}
