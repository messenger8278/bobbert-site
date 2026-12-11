(() => {
  const exercise = document.querySelector('.classroom');
  const choices = exercise.querySelector('.classroom-choices');
  const cash = new Intl.NumberFormat('en-US', {
    style: 'currency', currency: 'USD', maximumFractionDigits: 0,
  });
  const tasks = [
    {
      name: 'Landing page',
      options: [
        { name: 'Build it yourselves', cost: 50, hours: 10 },
        { name: 'Hire a freelancer', cost: 450, hours: 2 },
        { name: 'Ask a designer you know', cost: 50, hours: 4, partnerHours: 6, partner: 'designer' },
      ],
    },
    {
      name: 'Product photo',
      options: [
        { name: 'Shoot it yourselves', cost: 20, hours: 5 },
        { name: 'Book a photographer', cost: 110, hours: 1 },
        { name: 'Ask the photography club', cost: 20, hours: 2, partnerHours: 3, partner: 'photography club' },
      ],
    },
    {
      name: 'Demo video',
      options: [
        { name: 'Film and edit it yourselves', cost: 30, hours: 7 },
        { name: 'Hire a video editor', cost: 180, hours: 2 },
        { name: 'Ask the campus media lab', cost: 30, hours: 3, partnerHours: 4, partner: 'media lab' },
      ],
    },
  ];
  const scenarios = {
    normal: { budget: 500 },
    cut: { budget: 200 },
    delay: { budget: 500, unavailable: 'designer' },
  };
  const hoursAvailable = 12;
  const maxPartnerHours = 13;

  choices.innerHTML = tasks.map((task, taskIndex) => `
    <fieldset class="classroom-task">
      <legend>${task.name}</legend>
      ${task.options.map((option, optionIndex) => `
        <label>
          <input type="radio" name="task-${taskIndex}" value="${optionIndex}" ${optionIndex === 0 ? 'checked' : ''}>
          <span><strong>${option.name}</strong>
            <small>${cash.format(option.cost)} · ${option.hours} team hr${option.partnerHours ? ` · ${option.partnerHours} partner hr` : ''}</small>
          </span>
        </label>`).join('')}
      <p class="classroom-trade"></p>
      ${task.options.some(option => option.partner) ? `
        <label class="classroom-confirm" hidden>
          <input type="checkbox" name="confirm-${taskIndex}">
          <span></span>
        </label>` : ''}
    </fieldset>`).join('');

  const taskFields = [...choices.querySelectorAll('.classroom-task')];
  const status = exercise.querySelector('#classroom-status');

  function update() {
    const scenario = scenarios[exercise.querySelector('[name="scenario"]:checked').value];
    let cost = 0;
    let hours = 0;
    let partnerHours = 0;
    const dependencies = [];

    for (const [index, task] of tasks.entries()) {
      const field = taskFields[index];
      const selectedIndex = Number(field.querySelector('input[type="radio"]:checked').value);
      const option = task.options[selectedIndex];
      const baseline = task.options[0];
      const extraCost = option.cost - baseline.cost;
      const freedHours = baseline.hours - option.hours;
      const confirmation = field.querySelector('.classroom-confirm');
      const unavailable = option.partner && scenario.unavailable === option.partner;

      cost += option.cost;
      hours += option.hours;
      partnerHours += option.partnerHours ?? 0;

      if (confirmation) {
        confirmation.hidden = !option.partner || Boolean(unavailable);
        confirmation.querySelector('span').textContent = `The ${option.partner} has committed`;
      }

      const trade = field.querySelector('.classroom-trade');
      trade.textContent = selectedIndex === 0 ? '' : [
        extraCost ? `Spend ${cash.format(extraCost)} more to free ${freedHours} team hr (${cash.format(extraCost / freedHours)}/hr).`
          : `Free ${freedHours} team hr at the same cash cost.`,
        option.partner ? `Depends on ${option.partnerHours} hr from the ${option.partner}.` : '',
      ].filter(Boolean).join(' ');

      if (unavailable) {
        dependencies.push(`The ${option.partner} is unavailable by Friday.`);
      } else if (option.partner && !confirmation.querySelector('input').checked) {
        dependencies.push(`Confirm the ${option.partner}.`);
      }
    }

    const cashLeft = scenario.budget - cost;
    const timeLeft = hoursAvailable - hours;
    exercise.querySelector('#cash-left').textContent = `${cash.format(cashLeft)} of ${cash.format(scenario.budget)}`;
    exercise.querySelector('#time-left').textContent = `${timeLeft} of ${hoursAvailable} hr`;
    exercise.querySelector('#partner-time').textContent = `${partnerHours} hr planned`;

    const blockers = [];
    if (cashLeft < 0) blockers.push(`${cash.format(-cashLeft)} over budget.`);
    if (timeLeft < 0) blockers.push(`${-timeLeft} team hr over capacity.`);
    blockers.push(...dependencies);
    status.textContent = blockers.length ? blockers.join(' ') : 'Your plan fits the budget and team time, and all selected partners are committed.';
    status.dataset.ready = String(blockers.length === 0);
    const diagram = exercise.querySelector('.classroom-diagram');
    diagram.dataset.ready = status.dataset.ready;
    positionEquilibrium(diagram, cost / scenario.budget, hours / hoursAvailable, partnerHours / maxPartnerHours);

    for (const [capital, used, scale] of [
      ['money', cost, scenario.budget],
      ['human', hours, hoursAvailable],
      ['social', partnerHours, maxPartnerHours],
    ]) {
      const diameter = 50 + 12 * used / (used + scale);
      diagram.querySelector(`.${capital}`).style.setProperty('--diameter', `${diameter}%`);
    }
  }

  exercise.addEventListener('change', update);
  update();
})();
