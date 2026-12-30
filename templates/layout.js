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
      chart.style.setProperty('--map-w', rect(map).width + 'px');
      chart.style.setProperty('--map-h', rect(map).height + 'px');
    }
    let free = Math.max(0, rect(map).height - rect(chart.querySelector('.node-key')).height);
    const gap = free / Math.max(rows.length, 1);
    for (const [index, row] of rows.entries()) {
      const point = points.get(row.dataset.node);
      const mark = row.querySelector('.node-mark');
      const x = midX(point), y = midY(point), right = midX(mark);
      const valid = line => lines.every(prev => {
        const start = Math.max(prev.x, x);
        return at(prev, start) < at(line, start);
      }) && circles.every(c => c.parentElement === point || midX(c) <= x ||
          Math.abs(at(line, midX(c)) - midY(c)) > 5);
      if (prepare) {
        const preferred = Math.min(free, Math.max(0, rows.length >= 4 ?
          (index ? gap : gap/2) : y - midY(mark)));
        const offsets = [preferred, 0, free];
        for (let k = 4; k < free; k += 4) offsets.push(k);
        offsets.sort((a,b) => Math.abs(a-preferred) - Math.abs(b-preferred));
        const offset = offsets.find(d => valid({x,y,right,end:midY(mark)+d})) ?? preferred;
        row.style.marginTop = offset + 'px';
        free -= offset;
        const line = document.createElementNS('http://www.w3.org/2000/svg','line');
        for (const [name,value] of Object.entries({x1:x-origin.x, y1:y-origin.y,
            x2:right-origin.x, y2:midY(mark)-origin.y})) line.setAttribute(name, value);
        layer.append(line);
      }
      const segment = layer.children[index];
      const target = {x,y,right,end:midY(mark)};
      check(segment?.tagName === 'line' && getComputedStyle(segment).strokeDasharray === '8px, 6px' &&
        close(segment.x1.baseVal.value, x-origin.x) && close(segment.y1.baseVal.value, y-origin.y) &&
        close(segment.x2.baseVal.value, right-origin.x) && close(segment.y2.baseVal.value, target.end-origin.y) &&
        valid(target), 'tree_leader');
      lines.push(target);
    }
    check(layer.children.length === rows.length, 'tree_leader');
  }
  // Examine glyph positions so a soft wrap is checked like an explicit newline.
  function trailingMark(el) {
    const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    const range = document.createRange();
    let previous;
    for (let node; (node = walker.nextNode());) {
      for (let i = 0; i < node.length; i++) {
        if (!node.data[i].trim()) continue;
        range.setStart(node, i);
        range.setEnd(node, i+1);
        const top = range.getBoundingClientRect().top;
        if (previous !== undefined && top > previous + 12) return true;
        previous = '，。,.'.includes(node.data[i]) ? top : undefined;
      }
    }
    return previous !== undefined;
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
        check(card.querySelector('.arrow')?.textContent === (i ? (vertical ? '↓' : '→') : undefined),
              'step_arrow');
      }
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
          for (const line of all('.actions>div,.cap strong',card)) {
            check(!trailingMark(line), 'trailing_punctuation');
          }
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
