const capitalsForm = document.querySelector('.capitals-form');
const estimateLists = [
  {
    rows: document.querySelector('#task-rows'),
    template: document.querySelector('#task-row'),
    total: document.querySelector('#time'),
    addButton: document.querySelector('#add-task'),
    format: new Intl.NumberFormat('en-US', { maximumSignificantDigits: 15 }),
    example: ['Build the project', '40'],
  },
  {
    rows: document.querySelector('#expense-rows'),
    template: document.querySelector('#expense-row'),
    total: document.querySelector('#money'),
    addButton: document.querySelector('#add-expense'),
    format: new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' }),
    example: ['Project supplies', '1000'],
  },
];
const [timeEstimates, cashEstimates] = estimateLists;
const contributionRows = document.querySelector('#contribution-rows');
const contributionTemplate = document.querySelector('#contribution-row');
const addContributionButton = document.querySelector('#add-contribution');
const pendingPlan = document.querySelector('#pending-plan');
const remainingCash = document.querySelector('#remaining-cash');
const remainingHours = document.querySelector('#remaining-hours');
const projectedCash = document.querySelector('#projected-cash');
const projectedHours = document.querySelector('#projected-hours');

function readAmount(input) {
  return input.validity.valid && Number.isFinite(input.valueAsNumber) ? input.valueAsNumber : 0;
}

function sumEstimates({ rows, total, format }) {
  let sum = 0;
  for (const input of rows.querySelectorAll('input[type="number"]')) sum += readAmount(input);
  total.value = format.format(sum);
  return sum;
}

function applySavings(baseline, contributions) {
  const savings = { cash: 0, hours: 0, coordination: 0 };
  for (const contribution of contributions) {
    savings.cash += contribution.cash;
    savings.hours += contribution.hours;
    savings.coordination += contribution.coordination;
  }
  return {
    cash: Math.max(0, baseline.cash - savings.cash),
    hours: Math.max(0, baseline.hours - savings.hours) + savings.coordination,
  };
}

function positionEquilibrium(diagram, financial, human, social) {
  // Circle centers are (70.7846, 67), (29.2154, 67), and (50, 31).
  const total = financial + human + social;
  const x = total > 0 ? 50 + 20.7846 * ((financial - human) / total) : 50;
  const y = total > 0 ? 55 + 12 * ((financial + human - 2 * social) / total) : 55;

  // Connect the dot to the anchor beneath the upper-right label.
  const dx = 82 - x;
  const dy = -y;
  diagram.style.setProperty('--point-x', `${x}%`);
  diagram.style.setProperty('--point-y', `${y}%`);
  diagram.style.setProperty('--leader-length', `${Math.hypot(dx, dy)}%`);
  diagram.style.setProperty('--leader-angle', `${Math.atan2(dy, dx)}rad`);
}

function resizeCircle(capital, usage, pending = false) {
  const circle = document.querySelector(`.capitals-figure .capital-circle.${capital}`);
  circle.classList.toggle('capital-preview', pending);
  // Logarithmic growth makes large multiples visible. The minimum preserves the shared center.
  const diameter = Math.min(90, 50 + 6 * Math.log2(1 + usage));
  circle.style.setProperty('--diameter', `${diameter}%`);
}

const cashLimit = document.querySelector('#cash-limit');
const hoursLimit = document.querySelector('#hours-limit');
const recommendation = document.querySelector('#capital-recommendation');

function recommendNextMove(current, projected, budget, availableHours) {
  const money = value => cashEstimates.format.format(value);
  const hours = value => timeEstimates.format.format(value);
  const cashGap = budget === null ? 0 : Math.round((current.cash - budget) * 100) / 100;
  const hoursGap = availableHours === null ? 0 : Number((current.hours - availableHours).toPrecision(12));
  const projectedFits = (budget === null || projected.cash <= budget + 0.000001)
    && (availableHours === null || projected.hours <= availableHours + 0.000001);

  if ((cashGap > 0 || hoursGap > 0) && projectedFits) {
    return 'Confirm the pending outside help first. If it comes through as estimated, the plan fits your entered limits, including coordination time.';
  }
  if (cashGap > 0 && hoursGap > 0) {
    return `You’re ${money(cashGap)} over budget and ${hours(hoursGap)} team hours over capacity. Ask a partner to cover a paid expense or take ownership of a task. If help falls short, trim the scope or revisit your limits.`;
  }
  if (cashGap > 0) {
    const timeTrade = hoursGap < 0
      ? `You have ${hours(-hoursGap)} team hours available. Compare doing a paid task in-house with asking a partner to cover it.`
      : 'Ask a partner to cover a paid expense or take on a task. Check team capacity before bringing paid work in-house.';
    return `You’re ${money(cashGap)} over budget. ${timeTrade}`;
  }
  if (hoursGap > 0) {
    const cashTrade = cashGap < 0
      ? `You have ${money(-cashGap)} left. Compare hiring out a task with asking a partner for help, including coordination time.`
      : 'Ask a partner to take on a task, including any coordination time. Check your budget before hiring help.';
    return `You need to free up ${hours(hoursGap)} team hours. ${cashTrade}`;
  }
  return budget !== null && availableHours !== null ? 'Your plan fits both entered limits.' : '';
}

function describeBalance(financial, human, social, cashSaved, netHoursSaved, hasPending) {
  const legs = [
    { name: 'Financial Capital', weight: financial },
    { name: 'Human Capital', weight: human },
    { name: 'Social Capital', weight: social },
  ];
  const largest = Math.max(financial, human, social);
  if (largest === 0) return 'Add project expenses or tasks to see how the three legs compare.';

  const stronger = legs.filter(leg => leg.weight >= largest * 0.75);
  const lighter = legs.filter(leg => leg.weight < largest * 0.75);
  const notes = lighter.length ? [
    `Your plan leans most on ${stronger.map(leg => leg.name).join(' and ')}. It draws less on ${lighter.map(leg => leg.name).join(' and ')}.`,
  ] : ['The three legs are relatively balanced on the diagram’s scales.'];

  const savings = [];
  if (cashSaved > 0) savings.push(`${cashEstimates.format.format(cashSaved)} in cash`);
  if (netHoursSaved > 0) savings.push(`${timeEstimates.format.format(netHoursSaved)} team hours after coordination`);
  if (savings.length) {
    notes.push(`${hasPending ? 'With pending help, your network could save' : 'Your committed network support saves'} ${savings.join(' and ')}.`);
  }
  if (netHoursSaved < 0) {
    notes.push(`This help adds ${timeEstimates.format.format(-netHoursSaved)} net team hours in coordination.`);
  }
  if (social < Math.max(financial, human) * 0.75) {
    notes.push(financial >= human
      ? 'Which paid expense could a partner cover by lending equipment, donating space, or providing a service?'
      : 'Which task could a volunteer take on, and how much team time would it take to coordinate?');
  }
  return notes.join(' ');
}

function updateEstimates() {
  const baseline = { cash: sumEstimates(cashEstimates), hours: sumEstimates(timeEstimates) };
  const contributions = [...contributionRows.children].map(row => ({
    cash: readAmount(row.querySelector('[data-cash]')),
    hours: readAmount(row.querySelector('[data-hours]')),
    coordination: readAmount(row.querySelector('[data-coordination]')),
    committed: row.querySelector('[data-committed]').checked,
  }));
  const active = contributions.filter(({ cash, hours, coordination }) => cash || hours || coordination);
  const current = applySavings(baseline, active.filter(contribution => contribution.committed));
  const projected = applySavings(baseline, active);

  remainingCash.value = cashEstimates.format.format(current.cash);
  remainingHours.value = timeEstimates.format.format(current.hours);
  projectedCash.value = cashEstimates.format.format(projected.cash);
  projectedHours.value = timeEstimates.format.format(projected.hours);
  pendingPlan.hidden = active.every(contribution => contribution.committed);
  const budget = cashLimit.validity.valid && cashLimit.value !== '' ? cashLimit.valueAsNumber : null;
  const availableHours = hoursLimit.validity.valid && hoursLimit.value !== '' ? hoursLimit.valueAsNumber : null;
  const hasPending = !pendingPlan.hidden;
  const socialPlan = hasPending ? projected : current;
  const cashSaved = baseline.cash - socialPlan.cash;
  const netHoursSaved = baseline.hours - socialPlan.hours;
  const financial = current.cash / 1000;
  const human = current.hours / 40;
  const social = 4 * (cashSaved / 1000 + Math.max(0, netHoursSaved) / 40);
  const balance = describeBalance(financial, human, social, cashSaved, netHoursSaved, hasPending);
  const nextMove = recommendNextMove(current, projected, budget, availableHours);
  const advice = [balance, nextMove].filter(Boolean).join(' ');
  if (recommendation.textContent !== advice) recommendation.textContent = advice;

  resizeCircle('money', financial);
  resizeCircle('human', human);
  resizeCircle('social', social, hasPending);
  positionEquilibrium(document.querySelector('.capitals-figure .capitals-diagram'), financial, human, social);
}

function addContribution(example = {}) {
  const row = contributionTemplate.content.firstElementChild.cloneNode(true);
  for (const [field, value] of Object.entries(example)) {
    row.querySelector(`[data-${field}]`).value = value;
  }
  row.querySelector('button').addEventListener('click', () => {
    row.remove();
    addContributionButton.focus();
    updateEstimates();
  });
  contributionRows.append(row);
  return row.querySelector('[data-topic]');
}

function addEstimateRow(list, name = '', amount = '') {
  const row = list.template.content.firstElementChild.cloneNode(true);
  const title = row.querySelector('input[type="text"]');
  title.value = name;
  row.querySelector('input[type="number"]').value = amount;
  row.querySelector('button').addEventListener('click', () => {
    row.remove();
    list.addButton.focus();
    updateEstimates();
  });
  list.rows.append(row);
  return title;
}

function resetEstimates() {
  for (const list of estimateLists) {
    list.rows.replaceChildren();
    addEstimateRow(list, ...list.example);
  }
  contributionRows.replaceChildren();
  addContribution({ topic: 'Volunteer design help', hours: '8', coordination: '2' });
  updateEstimates();
}

addContributionButton.addEventListener('click', () => addContribution().focus());
for (const list of estimateLists) {
  list.addButton.addEventListener('click', () => addEstimateRow(list).focus());
}
capitalsForm.addEventListener('input', updateEstimates);
capitalsForm.addEventListener('reset', () => requestAnimationFrame(resetEstimates));
capitalsForm.addEventListener('submit', event => event.preventDefault());
resetEstimates();
