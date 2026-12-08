const capitalsForm = document.querySelector('.capitals-form');
const capitals = [
  { input: document.querySelector('#time'), circle: document.querySelector('.capitals-figure .capital-circle.human'), reference: 40 },
  { input: document.querySelector('#money'), circle: document.querySelector('.capitals-figure .capital-circle.money'), reference: 1000 },
  { input: document.querySelector('#social'), circle: document.querySelector('.capitals-figure .capital-circle.social'), reference: 1000 },
];

function resizeCircles() {
  for (const { input, circle, reference } of capitals) {
    const estimate = input.valueAsNumber;
    const share = Number.isFinite(estimate)
      ? 1 / (1 + reference / Math.max(0, estimate))
      : input.id === 'social' ? 0.5 : 0;
    // Diameter stays between 36% and 68% so all circles contain the center.
    circle.style.setProperty('--diameter', `${36 + 32 * share}%`);
  }
}

capitalsForm.addEventListener('input', resizeCircles);
capitalsForm.addEventListener('reset', () => requestAnimationFrame(resizeCircles));
capitalsForm.addEventListener('submit', event => event.preventDefault());
resizeCircles();
