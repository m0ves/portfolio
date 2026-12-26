'use strict';
(() => {
  const $ = selector => document.querySelector(selector);
  const scenarios = {
    intake: {
      title: 'Приём заявок', prompt: 'С чего начнём? Выберите задачу.', detailPrompt: 'В какой срок нужен первый результат?', detailLabel: 'Срок',
      details: ['В течение недели', 'В течение месяца', 'Срок обсуждается'],
      choices: {
        web: {label:'Нужен сайт', task:'Веб-сайт', next:'Собрать структуру и референсы', route:[['Вопросы','тип и срок','Получаем тип сайта и желаемый срок. Эти вводные определяют дальнейшие вопросы.'],['Материалы','контент и примеры','Составляем список страниц, текстов и референсов, которые понадобятся для работы.'],['Карточка','единый бриф','Сохраняем ответы в карточку задачи. Подготовленный JSON можно скачать без отправки данных.'],['Дальше','обсуждение объёма','Исполнитель оценивает объём, уточняет детали и согласует следующий шаг.']]},
        cad: {label:'Нужна CAD-модель', task:'CAD-модель', next:'Уточнить параметры и формат', route:[['Параметры','размеры и ограничения','Уточняем размеры, расположение узлов и параметры, которые должны меняться.'],['Референс','чертёж или модель','Определяем, какие исходные материалы описывают задачу. Файлы в этой демонстрации не запрашиваются.'],['Карточка','вводные для модели','Собираем тип задачи и срок в один документ для дальнейшей проработки.'],['Дальше','модель и проверка','После согласования задачи строится модель и выбираются геометрические проверки.']]},
        bot: {label:'Хочу автоматизацию', task:'Автоматизация', next:'Описать повторяющийся процесс', route:[['Сценарий','событие и действие','Выясняем, с какого события начинается процесс и какой результат нужен человеку.'],['Связи','сервисы и данные','Определяем, какие сервисы и данные участвуют. Реальных подключений в демонстрации нет.'],['Карточка','границы процесса','Фиксируем задачу и срок. Список интеграций уточняется отдельно.'],['Дальше','схема и прототип','Разбираем исключения, проектируем сценарий и проверяем прототип на примерах.']]}
      }
    },
    documents: {
      title:'Документы', prompt:'Что нужно подготовить? Покажу маршрут на демонстрационных данных.', detailPrompt:'Какой результат удобнее для первого шага?', detailLabel:'Результат',
      details:['Краткий конспект','Структура документа','Список вопросов'],
      choices:{
        instruction:{label:'Инструкция',task:'Техническая инструкция',next:'Собрать структуру и список исходных материалов',route:[['Задача','цель и читатель','Уточняем, для кого предназначена инструкция и что человек должен сделать после её прочтения.'],['Источники','описание процесса','Определяем, какие описания, схемы и примеры потребуются. Здесь показан подготовленный демонстрационный маршрут.'],['Структура','порядок действий','Намечаем разделы, последовательность действий и места для иллюстраций.'],['Проверка','вопросы автору','Отмечаем недостающие сведения и собираем вопросы к автору процесса.']]},
        document:{label:'Документ',task:'Сводка документа',next:'Подготовить план сводки и вопросы к источнику',route:[['Вход','тип документа','Определяем назначение документа и ожидаемую глубину сводки.'],['Разбор','текст и структура','Разделяем подготовленный пример на разделы, факты и ссылки на исходные фрагменты.'],['Сводка','главное и вопросы','Собираем структуру краткого пересказа, отмечаем неоднозначные места.'],['Проверка','сверка с источником','Каждый вывод должен опираться на исходный текст. Недостающие сведения остаются вопросами.']]},
        calculation:{label:'Расчёт',task:'Пояснительная записка к расчёту',next:'Собрать исходные величины, допущения и вопросы для проверки',route:[['Вводные','величины и единицы','Фиксируем входные величины и единицы измерения в подготовленном примере.'],['Основание','формулы и допущения','Отмечаем использованные зависимости, допущения и сведения, которые нужно уточнить у специалиста.'],['Записка','структура объяснения','Строим план документа: исходные данные, порядок расчёта, пояснения и ссылки на материалы.'],['Проверка','вопросы специалисту','Собираем вопросы по недостающим данным и принятым допущениям для отдельной проверки.']]}
      }
    },
    order:{
      title:'Маршрут заказа',prompt:'С какой задачей по заказу вы пришли?',detailPrompt:'Когда нужен ответ?',detailLabel:'Ответ',details:['Сегодня','На этой неделе','Не срочно'],
      choices:{
        new:{label:'Новый заказ',task:'Новый заказ',next:'Собрать вводные перед оценкой',route:[['Вход','новый запрос','Создаём отдельное обращение, чтобы не потерять контекст задачи.'],['Вводные','объём и сроки','Уточняем предмет работы и ожидаемый срок ответа.'],['Карточка','обращение','Подготавливаем структурированную запись. В рабочей интеграции она могла бы попасть в таблицу.'],['Дальше','обсуждение','Исполнитель получает полный контекст для первого ответа.']]},
        clarification:{label:'Уточнить задачу',task:'Уточнение задачи',next:'Зафиксировать изменение требований',route:[['Вход','уточнение','Отделяем новое уточнение от первоначальной формулировки задачи.'],['Контекст','что изменилось','В рабочем боте здесь были бы номер заказа и текст изменения. В демонстрации личные данные не запрашиваются.'],['Карточка','изменение','Фиксируем отдельное событие, чтобы сохранить историю договорённостей.'],['Дальше','подтверждение','Исполнитель проверяет влияние изменения на объём и сроки.']]},
        status:{label:'Узнать статус',task:'Запрос статуса',next:'Проверить состояние заказа',route:[['Вход','вопрос о статусе','Определяем, что пользователю нужен статус существующей задачи.'],['Контекст','поиск заказа','В реальной системе здесь потребовалась бы проверка доступа к заказу.'],['Карточка','запрос','Создаём запрос статуса. Никакая внешняя база в демонстрации не читается.'],['Дальше','ответ','Статус должен браться из системы учёта. Здесь он не выдумывается.']]}
      }
    }
  };
  const state={scenario:'intake',choice:null,detail:null,node:0};
  const icons=['?','+','=','✓'];
  function button(text,handler){const el=document.createElement('button');el.type='button';el.textContent=text;el.addEventListener('click',handler);return el;}
  function focusFirstReply(){ $('#replies button')?.focus(); }
  function activeChoice(){const scenario=scenarios[state.scenario];return scenario.choices[state.choice] || Object.values(scenario.choices)[0];}
  function showNode(index){
    state.node=index;
    const node=activeChoice().route[index];
    const label=document.createElement('span');label.className='a-section-label';label.textContent=node[0];
    const copy=document.createElement('p');copy.textContent=node[2];
    $('#node-detail').replaceChildren(label,copy);
    document.querySelectorAll('.a-route-node').forEach((el,i)=>el.setAttribute('aria-pressed',String(i===index)));
    document.querySelectorAll('#mini-route-steps > span').forEach((el,i)=>el.classList.toggle('is-current',i===index));
  }
  function updateRoute(){
    const nodes=activeChoice().route.map((node,index)=>{
      const el=button('',()=>showNode(index));el.className='a-route-node';el.setAttribute('aria-pressed',String(state.node===index));
      if(state.choice && (index===0 || state.detail)) el.classList.add('is-passed');
      const glyph=document.createElement('span');glyph.className='a-node-glyph';glyph.textContent=icons[index];glyph.setAttribute('aria-hidden','true');
      const copy=document.createElement('span');const title=document.createElement('span');title.className='a-node-label';title.textContent=node[0];
      const subtitle=document.createElement('span');subtitle.className='a-node-subtitle';subtitle.textContent=node[1];copy.append(title,subtitle);el.append(glyph,copy);return el;
    });
    $('#route').replaceChildren(...nodes);
    $('#mini-route-title').textContent=state.choice?activeChoice().task:'Маршрут заявки';
    $('#mini-route-steps').replaceChildren(...activeChoice().route.map((node,index)=>{const el=document.createElement('span');el.setAttribute('role','listitem');el.textContent=node[0];el.classList.toggle('is-current',index===state.node);return el;}));
    showNode(state.node);
  }
  function selectTask(key){
    state.choice=key;state.detail=null;state.node=1;
    const scenario=scenarios[state.scenario],choice=scenario.choices[key];
    $('#task-answer').textContent=choice.label;$('#task-message').hidden=false;
    $('#second-prompt').textContent=scenario.detailPrompt;$('#second-message').hidden=false;
    $('#detail-message').hidden=true;$('#final-message').hidden=true;
    $('#replies').replaceChildren(...scenario.details.map(label=>button(label,()=>selectDetail(label))));
    $('#chat-progress').textContent='Остался один ответ';
    updateResult();updateRoute();
    focusFirstReply();
  }
  function selectDetail(label){
    state.detail=label;state.node=2;
    $('#detail-answer').textContent=label;$('#detail-message').hidden=false;
    $('#final-answer').textContent='Вводные собраны. Карточка готова: '+activeChoice().next.toLowerCase()+'.';$('#final-message').hidden=false;
    $('#replies').replaceChildren(button('Посмотреть карточку',()=>{
      $('#result-title').focus({preventScroll:true});
      $('#result-title').scrollIntoView({behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'auto':'smooth',block:'center'});
    }));
    $('#chat-progress').textContent='Разговор завершён';
    updateResult();updateRoute();
    focusFirstReply();
  }
  function updateResult(){
    const scenario=scenarios[state.scenario],choice=activeChoice();
    $('#result-task').textContent=state.choice?choice.task:'Выберите в диалоге';
    $('#result-detail-label').textContent=scenario.detailLabel;
    $('#result-detail').textContent=state.detail || 'Ещё не указан';
    $('#result-next').textContent=state.choice?choice.next:'Собрать вводные';
    $('#result-state').textContent=state.detail?'Готово':state.choice?'Заполняется':'Пока пусто';
    $('#download-result').disabled=!state.detail;
  }
  function reset(){
    state.choice=null;state.detail=null;state.node=0;
    const scenario=scenarios[state.scenario];
    $('#conversation-title').textContent=scenario.title;$('#first-prompt').textContent=scenario.prompt;
    ['task-message','second-message','detail-message','final-message'].forEach(id=>$('#'+id).hidden=true);
    $('#replies').replaceChildren(...Object.entries(scenario.choices).map(([key,choice])=>button(choice.label,()=>selectTask(key))));
    $('#chat-progress').textContent='Сначала выберите задачу';
    updateResult();updateRoute();
  }
  document.querySelectorAll('[data-scenario]').forEach(el=>el.addEventListener('click',()=>{
    state.scenario=el.dataset.scenario;
    document.querySelectorAll('[data-scenario]').forEach(other=>{const active=other===el;other.classList.toggle('is-active',active);other.setAttribute('aria-pressed',String(active));});
    reset();$('#conversation-title').focus({preventScroll:true});$('#conversation').scrollIntoView({behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'auto':'smooth',block:'start'});
  }));
  $('#reset-chat').addEventListener('click',()=>{reset();focusFirstReply();});
  $('#download-result').addEventListener('click',()=>{
    if(!state.detail) return;
    const scenario=scenarios[state.scenario],choice=activeChoice();
    const data={type:'portfolio_demo',scenario:scenario.title,task:choice.task,detail:{label:scenario.detailLabel,value:state.detail},next_step:choice.next,route:choice.route.map(node=>node[0]),sent:false};
    const url=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)+'\n'],{type:'application/json;charset=utf-8'}));
    const anchor=document.createElement('a');anchor.href=url;anchor.download='automation-demo.json';document.body.append(anchor);anchor.click();anchor.remove();setTimeout(()=>URL.revokeObjectURL(url),2000);
  });
  reset();
})();
