(() => {
  'use strict';
  const script = document.currentScript;
  const base = new URL('../', script.src);
  const category = document.body.dataset.navCategory || document.body.dataset.category || 'home';
  const telegramURL = 'https://t.me/EugenePB';
  const items = [
    ['web', 'Веб', 'Дизайн и разработка', 'Веб-дизайн'],
    ['engineering', 'CAD / инженерия', 'Параметры, модели, STEP', 'Инженерный инструмент'],
    ['automation', 'Автоматизация', 'Telegram и маршруты задач', 'Автоматизация'],
    ['visual', '3D-графика', 'Моделирование, материалы, рендеры', '3D-графика'],
    ['robotics', 'Робототехника', 'Кинематика и траектории', 'Робототехника'],
    ['media', 'Motion', 'Монтаж и визуальные истории', 'Motion']
  ];
  const here = items.find(item => item[0] === category);
  const nav = document.getElementById('global-nav');
  if (nav) nav.innerHTML = `<nav class="global-bar" aria-label="Основная навигация"><a class="global-brand" href="${base.href}" aria-label="m0ves — главная">m0ves<span>.</span></a><span class="global-category">${here ? here[1] : 'Евгений Молдованов'}</span><div class="global-spacer"></div><div class="global-links"><a href="https://github.com/m0ves/portfolio" target="_blank" rel="noopener">GitHub</a><button type="button" class="global-brief-button" data-brief="${here ? here[3] : 'Веб-дизайн'}">Собрать бриф</button><button type="button" class="global-menu-button" id="global-menu-open" aria-haspopup="dialog">Направления<span class="global-menu-symbol" aria-hidden="true"><i></i><i></i></span></button></div></nav>`;
  const menu = document.createElement('dialog');
  menu.className = 'global-dialog';
  menu.id = 'global-menu';
  menu.setAttribute('aria-labelledby', 'global-menu-title');
  menu.innerHTML = `<div class="global-dialog-head"><span id="global-menu-title">Выберите направление</span><button type="button" class="global-close" aria-label="Закрыть направления">×</button></div><div class="global-menu-grid">${items.map((item, index) => `<a href="${new URL(item[0] + '/', base).href}"${item[0] === category ? ' aria-current="page"' : ''}><small>0${index + 1}</small><div><strong>${item[1]}</strong><span>${item[2]}</span></div></a>`).join('')}</div><div class="global-dialog-foot"><span>Кейсы, веб-демо и интерактивные концепты.</span><div class="global-dialog-foot-links"><a href="${base.href}">Открыть весь каталог</a><button type="button" class="menu-brief-link" data-brief="${here ? here[3] : 'Веб-дизайн'}">Собрать бриф</button><a class="global-contact-link" href="${telegramURL}" target="_blank" rel="noopener" aria-label="Написать Евгению Молдованову в Telegram; откроется новая вкладка">Написать в Telegram <span aria-hidden="true">↗</span></a></div></div>`;
  document.body.append(menu);
  const brief = document.createElement('dialog');
  brief.className = 'global-dialog';
  brief.id = 'global-brief';
  brief.setAttribute('aria-labelledby', 'brief-title');
  brief.innerHTML = `<div class="global-dialog-head"><span>Начало проекта</span><button type="button" class="global-close" aria-label="Закрыть бриф">×</button></div><div class="brief-layout"><div><h2 id="brief-title">Что будем делать?</h2><p>Несколько деталей — и готов текст, с которого можно начать разговор.</p><div class="brief-reference" id="brief-reference-row" hidden><span>Пример: <strong id="brief-reference-label"></strong></span><button type="button" id="brief-reference-clear">Убрать пример</button></div><form class="brief-form"><label>Направление<select name="direction">${items.map(item => `<option>${item[3]}</option>`).join('')}</select></label><label>Задача<textarea name="task" placeholder="Что должно получиться и для кого?" maxlength="2500"></textarea></label><label>Исходные материалы<input name="materials" placeholder="Ссылка, модель, текст, примеры" maxlength="500"></label><label>Ориентир по сроку<input name="timing" placeholder="Например: обсудим после оценки" maxlength="160"></label></form></div><div class="brief-preview"><label for="brief-text">Ваш бриф</label><textarea id="brief-text" readonly spellcheck="false"></textarea><div class="brief-actions"><button type="button" id="brief-copy">Скопировать</button><button type="button" id="brief-download">Скачать .txt</button></div><div class="brief-status" role="status" aria-live="polite"></div><a class="brief-contact" href="${telegramURL}" target="_blank" rel="noopener" aria-label="Открыть Telegram Евгения Молдованова, @EugenePB; откроется новая вкладка"><span>Открыть Telegram<small>@EugenePB</small></span><span aria-hidden="true">↗</span></a><p class="brief-contact-note">Скопируйте бриф и отправьте Евгению в Telegram. Текст остаётся у вас до отправки.</p></div></div>`;
  document.body.append(brief);
  const form = brief.querySelector('form');
  const output = brief.querySelector('#brief-text');
  const status = brief.querySelector('.brief-status');
  let caseReference = '';
  let caseName = '';
  function updateBrief() {
    const data = new FormData(form);
    output.value = `Задача: ${data.get('direction')}\n\n${String(data.get('task')).trim() || '[Опишите ожидаемый результат]'}\n\nИсходные материалы: ${String(data.get('materials')).trim() || 'Обсудим'}\nСрок: ${String(data.get('timing')).trim() || 'После оценки задачи'}\n\nПортфолио: https://m0ves.github.io/portfolio/${category === 'home' ? '' : category + '/'}`;
    if (caseReference) output.value += '\nПример для обсуждения: ' + caseName + '\nhttps://m0ves.github.io/portfolio/' + caseReference;
    status.textContent = '';
  }
  let returnFocus, activeDialog=null, previousOverflow='';
  function updateReference(){
    const row=brief.querySelector('#brief-reference-row');
    row.hidden=!caseReference;
    brief.querySelector('#brief-reference-label').textContent=caseName;
  }
  function show(dialog) {
    if(activeDialog===dialog)return;
    const previous=activeDialog;
    if(!previous){returnFocus=document.activeElement;previousOverflow=document.body.style.overflow;}
    activeDialog=dialog;
    if(previous?.open)previous.close();
    dialog.showModal();document.body.style.overflow='hidden';
  }
  for (const dialog of [menu, brief]) {
    dialog.querySelector('.global-close').addEventListener('click', () => dialog.close());
    dialog.addEventListener('click', event => { if (event.target === dialog) { const r = dialog.getBoundingClientRect(); if (event.clientX < r.left || event.clientX > r.right || event.clientY < r.top || event.clientY > r.bottom) dialog.close(); } });
    dialog.addEventListener('close', () => { if(activeDialog!==dialog)return;activeDialog=null;document.body.style.overflow=previousOverflow;returnFocus?.focus(); });
  }
  document.getElementById('global-menu-open')?.addEventListener('click', () => show(menu));
  document.addEventListener('click', event => {
    const button = event.target.closest('[data-brief]');
    if (!button) return;
    const value = button.dataset.brief;
    const path = button.dataset.briefReference || '';
    caseReference = /^(?:[a-zA-Z0-9_-]+\/)+$/.test(path) ? path : '';
    caseName = caseReference ? (button.dataset.briefCase || 'Выбранный кейс') : '';
    const selected = items.find(item => item[3] === value || item[1] === value);
    if (selected) form.elements.direction.value = selected[3];
    updateReference();updateBrief();show(brief);
  });
  brief.querySelector('#brief-reference-clear').addEventListener('click',()=>{
    caseReference='';caseName='';updateReference();updateBrief();form.elements.direction.focus();
  });
  form.addEventListener('input', updateBrief);
  form.addEventListener('submit', event => event.preventDefault());
  brief.querySelector('#brief-copy').addEventListener('click', async () => {
    try { await navigator.clipboard.writeText(output.value); status.textContent = 'Бриф скопирован. Откройте Telegram и вставьте текст.'; }
    catch { output.focus(); output.select(); status.textContent = 'Выделил текст. Скопируйте его сочетанием Ctrl+C или ⌘C.'; }
  });
  brief.querySelector('#brief-download').addEventListener('click', () => {
    const url = URL.createObjectURL(new Blob([output.value], {type:'text/plain;charset=utf-8'}));
    const link = document.createElement('a'); link.href = url; link.download = 'project-brief.txt'; document.body.append(link);link.click();link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000); status.textContent = 'Файл брифа подготовлен. Его можно прикрепить в Telegram.';
  });
  updateBrief();
})();
