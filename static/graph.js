// Сервер передаёт вершины и рёбра. Координаты нужны только для отображения.
const { nodes, edges, focus, path, end, book } = JSON.parse(
  document.querySelector('#network').textContent,
);
const viewport = document.querySelector('.viewport');
const plane = document.querySelector('.plane');
const svg = document.querySelector('.edges');
const byId = new Map(nodes.map((node) => [node.id, node]));
const degree = new Map(nodes.map((node) => [node.id, 0]));
for (const { a, b } of edges) {
  degree.set(a, degree.get(a) + 1);
  degree.set(b, degree.get(b) + 1);
}
const hub =
  focus || nodes.reduce((top, n) => (degree.get(n.id) > degree.get(top) ? n.id : top), nodes[0].id);
let width, height, zoom, dx, dy, drag;
const layoutKey = 'sun-layout-' + book + (focus ? 'full' : 'preview');
let positions = {};
try {
  positions = JSON.parse(localStorage.getItem(layoutKey)) || {};
} catch {}

// Для стартового набора задана раскладка без пересечений в центральной части.

const demo = [
  [370, 172],
  [207, 112],
  [510, 139],
  [480, 258],
  [64, 78],
  [325, 43],
  [336, 298],
  [475, 40],
  [90, 218],
  [218, 230],
  [649, 207],
  [645, 78],
  [208, 327],
  [603, 324],
];

const compact = [
  [207, 199],
  [210, 95],
  [320, 276],
  [78, 241],
  [331, 47],
  [330, 153],
  [123, 323],
  [399, 234],
  [108, 36],
  [79, 130],
  [36, 353],
  [383, 368],
  [225, 409],
  [87, 434],
];

// Начальное положение остальных адресных книг рассчитываем по связям.
// Близкие вершины расталкиваем, концы длинных рёбер притягиваем.
function autoLayout(ratio) {
  const count = nodes.length;
  const cols = Math.max(1, Math.round(Math.sqrt(count * ratio * 0.92)));
  const rows = Math.ceil(count / cols);
  width = cols * 130 + 40;
  height = rows * 126 + 40;
  nodes.forEach((n, i) => {
    const row = Math.floor(i / cols),
      col = i % cols;
    n.x =
      width / 2 + (col - (Math.min(count - row * cols, cols) - 1) / 2) * 124 + Math.sin(i * 12) * 16;
    n.y = row * 126 + 70 + Math.cos(col * 9) * 13;
  });
  // Для больших книг оставляем сетку, чтобы не перебирать все пары.
  if (count > 120 || count < 3) return;
  function shift(a, b, k) {
    const x = (b.x - a.x) * k,
      y = (b.y - a.y) * k;
    a.x += x;
    a.y += y;
    b.x -= x;
    b.y -= y;
  }
  for (let step = 0; step < 90; step++) {
    for (const { a, b } of edges) shift(byId.get(a), byId.get(b), 0.025 * (1 - step / 90));
    nodes.forEach((a, i) => {
      for (let j = 0; j < i; j++) {
        const b = nodes[j];
        const d = Math.hypot(a.x - b.x, a.y - b.y) || 0.01;
        if (d < 120) shift(a, b, (-0.32 * (120 - d)) / d);
      }
    });
    for (const n of nodes) {
      n.x = Math.max(57, Math.min(width - 57, n.x));
      n.y = Math.max(43, Math.min(height - 65, n.y));
    }
  }
}

function layout() {
  const ratio = viewport.clientWidth / viewport.clientHeight;
  const narrow = ratio <= 1.15;
  const initial = nodes.filter((n) => n.id <= demo.length && n.photo?.startsWith('/static/portraits/'));
  const added = nodes.filter((n) => n.id > demo.length);
  if (initial.length >= 10 && added.length <= 6) {
    width = narrow ? 445 : 720;
    height = narrow ? 500 : 385;
    const points = narrow ? compact : demo;
    nodes.filter((n) => n.id <= demo.length).forEach((n) => ([n.x, n.y] = points[n.id - 1]));
    // Новые люди не сдвигают знакомые группы в середине карты.
    if (added.length) {
      const cols = narrow ? 4 : 6;
      added.forEach((n, i) => {
        const slots = Math.min(cols, added.length - Math.floor(i / cols) * cols);
        n.x = (width * ((i % cols) + 0.5)) / slots;
        n.y = height + 40 + Math.floor(i / cols) * 110;
      });
      height += Math.ceil(added.length / cols) * 110;
    }
  } else {
    autoLayout(ratio);
  }
  for (const n of nodes) {
    const saved = positions[n.id];
    if (
      saved &&
      saved.width === width &&
      saved.height === height &&
      Number.isFinite(saved.x) &&
      Number.isFinite(saved.y) &&
      !nodes.some(
        (other) =>
          other.id !== n.id && Math.abs(other.x - saved.x) < 60 && Math.abs(other.y - saved.y) < 74,
      )
    ) {
      n.x = saved.x;
      n.y = saved.y;
    }
  }
}
// При перемещении не даём всей сети уйти за край экрана.
function constrain(value, visible, length) {
  const middle = (visible - length) / 2;
  const travel = Math.max(0, length - visible) / 2;
  return Math.max(middle - travel, Math.min(middle + travel, value));
}

function render() {
  plane.classList.toggle('dense', zoom < 0.58);
  viewport.style.touchAction = zoom > 1 ? 'none' : 'pan-y';
  dx = constrain(dx, viewport.clientWidth, width * zoom);
  dy = constrain(dy, viewport.clientHeight, height * zoom);
  for (const n of nodes) {
    n.el.style.setProperty('--reading', Math.min(2.4, Math.max(1, 0.82 / zoom)));
    n.el.style.left = n.x + 'px';
    n.el.style.top = n.y + 'px';
  }
  for (const edge of edges) {
    const a = byId.get(edge.a),
      b = byId.get(edge.b);
    // Длинную поперечную связь проводим дугой, в обход подписей соседей.
    const long = Math.abs(b.x - a.x) > width * 0.6 && Math.abs(b.y - a.y) < height * 0.2;
    const bend = Math.max(a.y, b.y) < height / 2 ? -1 : 1;
    const controlY =
      (a.y + b.y) / 2 +
      bend *
        Math.min(
          height * 0.32,
          bend < 0 ? Math.min(a.y, b.y) * 1.6 : (height - Math.max(a.y, b.y)) * 1.6,
        );
    const command = long ? 'Q ' + (a.x + b.x) / 2 + ' ' + controlY : 'L';
    edge.el.setAttribute('d', 'M' + a.x + ' ' + a.y + ' ' + command + ' ' + b.x + ' ' + b.y);
  }
  plane.style.transform = 'translate(' + dx + 'px,' + dy + 'px) scale(' + zoom + ')';
}

let minimum;
function fit() {
  layout();
  zoom = Math.min(1.38, viewport.clientWidth / width, viewport.clientHeight / height);
  minimum = Math.min(zoom, 0.82);
  dx = (viewport.clientWidth - width * zoom) / 2;
  dy = (viewport.clientHeight - height * zoom) / 2;
  render();
}

function scale(factor, x, y) {
  const next = Math.min(3, Math.max(minimum, zoom * factor));
  dx = x - ((x - dx) * next) / zoom;
  dy = y - ((y - dy) * next) / zoom;
  zoom = next;
  render();
}

for (const edge of edges) {
  const { a, b, label } = edge;
  const link = document.createElementNS(svg.namespaceURI, 'path');
  const title = document.createElementNS(svg.namespaceURI, 'title');
  title.textContent = byId.get(a).name + ' · ' + label + ' · ' + byId.get(b).name;
  link.append(title);
  const isStep =
    path.includes(a) && path.includes(b) && Math.abs(path.indexOf(a) - path.indexOf(b)) === 1;
  if (end ? isStep : a === hub || b === hub) link.classList.add('lit');
  svg.append(link);
  edge.el = link;
}
for (const n of nodes) {
  const el = document.createElement('a');
  el.href = '/graph?focus=' + n.id;
  el.draggable = false;
  el.title = n.name;
  el.setAttribute('aria-label', n.name);
  el.className = 'node';
  el.style.setProperty(
    '--diameter',
    (n.id === hub ? 68 : 35 + Math.min(4, degree.get(n.id)) * 4) + 'px',
  );
  if (n.id === hub || n.id === end || path.includes(n.id)) el.classList.add('hub');
  if (end && n.id !== end && n.id !== hub && !path.includes(n.id)) el.classList.add('dim');
  const face = document.createElement(n.photo ? 'img' : 'span');
  if (n.photo) {
    face.src = n.photo;
    face.alt = '';
    face.draggable = false;
  } else {
    face.textContent = n.name
      .split(/\s+/)
      .slice(0, 2)
      .map((word) => word[0])
      .join('')
      .toUpperCase();
  }
  const caption = document.createElement('b');
  const [first, surname] = n.name.split(/\s+/);
  const same = nodes.filter((other) => other.name.split(/\s+/)[0] === first);
  let extra = '';
  if (same.length > 1) {
    const unique = surname && !same.some((o) => o !== n && o.name.split(/\s+/)[1]?.[0] === surname[0]);
    extra = unique ? ' ' + surname[0] + '.' : ' · ' + n.id;
  }
  caption.textContent = (first.length > 10 ? first.slice(0, 8) + '…' : first) + extra;
  if (same.some((o) => o !== n && o.name === n.name)) {
    el.title = n.name + ' · ' + n.id;
    el.setAttribute('aria-label', el.title);
  }
  el.append(face, caption);
  el.onpointerenter = () => {
    for (const edge of edges) {
      if (edge.a === n.id || edge.b === n.id) edge.el.classList.add('hover');
    }
  };
  el.onpointerleave = () => edges.forEach((edge) => edge.el.classList.remove('hover'));
  el.onclick = (event) => {
    if (event.detail && drag?.moved) event.preventDefault();
  };
  n.el = el;
  plane.append(el);
}

new ResizeObserver(fit).observe(viewport);
document.querySelectorAll('[data-zoom]').forEach((button) => {
  button.onclick = () => {
    const command = button.dataset.zoom;
    if (command === 'reset') {
      positions = {};
      try {
        localStorage.removeItem(layoutKey);
      } catch {}
      fit();
    } else
      scale(command === 'in' ? 1.24 : 1 / 1.24, viewport.clientWidth / 2, viewport.clientHeight / 2);
  };
});
viewport.addEventListener(
  'wheel',
  (event) => {
    if (!event.ctrlKey && !event.metaKey) return;
    event.preventDefault();
    const bounds = viewport.getBoundingClientRect();
    scale(Math.exp(-event.deltaY * 0.002), event.clientX - bounds.left, event.clientY - bounds.top);
  },
  { passive: false },
);

viewport.onpointerdown = (event) => {
  if (event.button !== 0 || !event.isPrimary) return;
  const el = event.target.closest('.node');
  const node = nodes.find((n) => n.el === el);
  if (!node && event.pointerType === 'touch' && zoom <= 1) return;
  const target = node ? node.el : viewport;
  target.setPointerCapture(event.pointerId);
  drag = {
    node,
    startX: event.clientX,
    startY: event.clientY,
    x: node ? node.x : dx,
    y: node ? node.y : dy,
    moved: false,
    active: true,
  };
};
viewport.onpointermove = (event) => {
  if (!drag?.active) return;
  const x = event.clientX - drag.startX,
    y = event.clientY - drag.startY;
  if (!drag.moved && Math.hypot(x, y) < 4) return;
  drag.moved = true;
  if (drag.node) {
    drag.node.x = Math.min(width - 40, Math.max(40, drag.x + x / zoom));
    drag.node.y = Math.min(height - 58, Math.max(36, drag.y + y / zoom));
  } else {
    dx = drag.x + x;
    dy = drag.y + y;
  }
  render();
};
viewport.onpointerup = viewport.onpointercancel = () => {
  if (!drag) return;
  drag.active = false;
  if (drag.node && drag.moved) {
    const { id, x, y } = drag.node;
    // Отпущенный поверх другого портрет возвращается на прежнее место.
    if (nodes.some((n) => n.id !== id && Math.abs(n.x - x) < 70 && Math.abs(n.y - y) < 85)) {
      drag.node.x = drag.x;
      drag.node.y = drag.y;
      render();
      return;
    }
    positions[id] = { width, height, x, y };
    try {
      localStorage.setItem(layoutKey, JSON.stringify(positions));
    } catch {}
  }
};
