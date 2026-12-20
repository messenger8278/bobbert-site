'use strict';

const settings = document.getElementById('settings');
const inputs = ['width', 'depth', 'height', 'thickness', 'finger', 'kerf'].map(id => document.getElementById(id));
const style = document.getElementById('style');
const units = document.getElementById('units');
const preview = document.getElementById('preview');
const artwork = document.getElementById('artwork-wrap');
const layoutWidth = document.getElementById('layout-width');
const layoutHeight = document.getElementById('layout-height');
const panelCount = document.getElementById('panel-count');
const panelCountLabel = document.getElementById('panel-count-label');
const unitLabels = document.querySelectorAll('.box-unit');
const summary = document.getElementById('summary');
const downloadSvg = document.getElementById('export');
const downloadDxf = document.getElementById('export-dxf');
const status = document.getElementById('export-status');
const formatter = new Intl.NumberFormat(undefined, { maximumFractionDigits: 3 });
const millimeters = { mm: 1, in: 25.4 };
let previousUnit = units.value;
let layout;

function update() {
  status.textContent = '';
  for (const label of unitLabels) label.textContent = units.value;
  try {
    const box = Object.fromEntries(inputs.map(input => [input.id, input.valueAsNumber * millimeters[units.value]]));
    box.open = style.value === 'open';
    layout = BoxGeometry.build(box);
    preview.innerHTML = BoxGeometry.svg(layout, true);
    const display = value => formatter.format(value / millimeters[units.value]);
    summary.classList.remove('warning');
    summary.textContent = display(layout.width) + ' × ' + display(layout.height) + ' ' + units.value;
    layoutWidth.textContent = display(layout.width) + ' ' + units.value;
    layoutHeight.textContent = display(layout.height) + ' ' + units.value;
    panelCountLabel.textContent = layout.panels.length + ' panels generated';
    artwork.style.setProperty('--layout-ratio', layout.width / layout.height);
  } catch (error) {
    layout = null;
    preview.replaceChildren();
    summary.classList.add('warning');
    summary.textContent = error.message;
  }
  artwork.hidden = panelCount.hidden = !layout;
  downloadSvg.disabled = downloadDxf.disabled = !layout;
}

settings.addEventListener('input', () => {
  if (previousUnit !== units.value) {
    const conversion = millimeters[previousUnit] / millimeters[units.value];
    for (const input of inputs) {
      if (Number.isFinite(input.valueAsNumber)) {
        input.value = Number((input.valueAsNumber * conversion).toPrecision(14));
      }
    }
    previousUnit = units.value;
  }
  update();
});
settings.addEventListener('submit', event => event.preventDefault());
settings.addEventListener('reset', () => {
  requestAnimationFrame(() => {
    previousUnit = units.value;
    update();
  });
});
function download(format, type) {
  if (!layout) return;
  const url = URL.createObjectURL(new Blob([BoxGeometry[format](layout)], { type }));
  const link = document.createElement('a');
  link.href = url;
  link.download = 'box-' + style.value + '-' + inputs.slice(0, 3).map(input => Number(input.valueAsNumber.toFixed(4))).join('x') + units.value + '.' + format;
  document.body.append(link);
  link.click();
  link.remove();
  status.textContent = format.toUpperCase() + ' download started.';
  setTimeout(() => URL.revokeObjectURL(url), 30000);
}
downloadSvg.addEventListener('click', () => download('svg', 'image/svg+xml'));
downloadDxf.addEventListener('click', () => download('dxf', 'application/dxf'));
update();
