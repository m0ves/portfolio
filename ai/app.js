'use strict';
(() => {
  const $=selector=>document.querySelector(selector);
  const format=value=>typeof value==='string'?value:JSON.stringify(value,null,2);
  const jobs={
    document:{
      title:'Разобрать документ',tool:'extract',input:'Демонстрационный бриф\n\nНужен сайт-портфолио с разделами: веб, инженерия и автоматизация. Исходники должны храниться в GitHub. Первый результат — интерактивная концепция.',
      result:{document_type:'project_brief',project:'Портфолио',sections:['Веб','Инженерия','Автоматизация'],source:'GitHub',first_deliverable:'Интерактивная концепция'},
      steps:{
        input:{title:'Вход',description:'Принимаем текст. Это демонстрационный бриф, подготовленный для страницы.',input:'brief.txt · демонстрационный текст',output:{type:'text',language:'ru',source:'demo_fixture'},inputFormat:'file',outputFormat:'metadata'},
        router:{title:'Маршрут',description:'Задача про содержание документа. Выбран инструмент извлечения структуры, а CAD и речь не участвуют.',input:{task:'Извлечь требования',content_type:'text'},output:{tool:'extract',next:'verify',reason:'Требования находятся в тексте'},inputFormat:'json',outputFormat:'route'},
        extract:{title:'Извлечение',description:'В рабочей системе здесь может быть парсер или модель. Для демонстрации подготовлен согласованный результат.',input:'Сайт-портфолио; разделы: веб, инженерия, автоматизация; исходники: GitHub.',output:{project:'Портфолио',sections:['Веб','Инженерия','Автоматизация'],source:'GitHub'},inputFormat:'text',outputFormat:'json'},
        verify:{title:'Проверка',description:'Сопоставляем извлечённые поля с демонстрационным источником. Не добавляем срок, бюджет или контакты, которых в нём нет.',input:{required:['project','sections','source'],unsupported:['deadline','budget','contacts']},output:{required_fields:'present',unsupported_fields:'not_added',status:'demo_check_passed'},inputFormat:'rules',outputFormat:'checks'},
        output:{title:'Результат',description:'Структурированный пример можно скачать и использовать как образец формата данных.',input:'Проверенная структура демонстрационного брифа',output:null,inputFormat:'verified data',outputFormat:'json'}
      }
    },
    cad:{
      title:'Подготовить CAD',tool:'build',input:{length:740,width:345,height:470,wall:3.2,corner_radius:55,main_flange:{x:-22.2,y:0}},
      result:{example:'tall',body_dimensions_mm:[740,345,470],wall_mm:3.2,flange_xy_mm:[-22.2,0],solids:102,source:'engineering/parametric-tank-generator',execution:'prebuilt_example'},
      steps:{
        input:{title:'Вход',description:'Используем параметры высокого бака из опубликованного кейса. Это существующий пример, а не новый расчёт.',input:'examples/tall.json',output:{length:740,width:345,height:470,wall:3.2},inputFormat:'JSON file',outputFormat:'parameters'},
        router:{title:'Маршрут',description:'Геометрию строит специализированный Python/CadQuery-скрипт. Маршрут идёт к построению, затем к проверке.',input:{task:'Построить параметрическую сборку',format:'STEP'},output:{tool:'build',engine:'Python / CadQuery',next:'verify'},inputFormat:'json',outputFormat:'route'},
        build:{title:'Построение',description:'В реальном кейсе неизменённый скрипт построил сборку из JSON. Здесь показан уже полученный результат; Python в браузере не запускается.',input:{script:'generate.py',config:'examples/tall.json'},output:{file:'tall.step',solids:102,body_dimensions_mm:[740,345,470]},inputFormat:'command inputs',outputFormat:'existing artifact'},
        verify:{title:'Проверка',description:'Данные взяты из опубликованного кейса. Геометрическая проверка не заменяет расчёты прочности или подготовку производства.',input:{artifact:'tall.step',checks:['valid solids','intersections','flange position']},output:{valid_solids:102,collisions_above_0_01_mm3:0,flange_xy_mm:[-22.2,0],checked_with:['CadQuery','FreeCAD']},inputFormat:'check plan',outputFormat:'case results'},
        output:{title:'Результат',description:'Готовые STEP, исходники и протоколы доступны в инженерном разделе. JSON ниже — сводка существующего примера.',input:'Проверенная сборка из опубликованного кейса',output:null,inputFormat:'existing case',outputFormat:'json summary'}
      }
    },
    meeting:{
      title:'Обработать встречу',tool:'transcribe',input:'Демонстрационный фрагмент разговора\n\n— Сначала покажем два варианта бака.\n— Я подготовлю JSON.\n— После построения нужно открыть STEP и проверить геометрию.\n— Срок пока не назначаем.',
      result:{source:'demo_transcript',decisions:['Показать два варианта бака'],tasks:[{action:'Подготовить JSON',assignee:'Не указан по имени',deadline:null},{action:'Открыть STEP и проверить геометрию',assignee:null,deadline:null}],unresolved:['Ответственные','Сроки']},
      steps:{
        input:{title:'Вход',description:'Для этой демонстрации используется готовый фрагмент текста. Микрофон не запрашивается, реальная встреча не записывается.',input:'demo-transcript.txt',output:{type:'transcript',source:'prepared_example',audio_uploaded:false},inputFormat:'text file',outputFormat:'metadata'},
        router:{title:'Маршрут',description:'Нужны решения и задачи из разговора. Выбираем ветку обработки речи и расшифровок.',input:{task:'Найти решения и задачи',content_type:'transcript'},output:{tool:'transcribe',next:'verify'},inputFormat:'json',outputFormat:'route'},
        transcribe:{title:'Расшифровка',description:'В рабочей системе эта ветка включает распознавание речи. В примере текст уже подготовлен, поэтому показываем выделение решений.',input:'«Сначала покажем два варианта бака… Подготовлю JSON… Открыть STEP и проверить геометрию. Срок пока не назначаем».',output:{decision:'Показать два варианта бака',actions:['Подготовить JSON','Проверить STEP'],deadline:null},inputFormat:'demo transcript',outputFormat:'structured notes'},
        verify:{title:'Проверка',description:'Не назначаем имена и сроки, которых нет в разговоре. Неясные поля остаются открытыми вопросами.',input:{check:['Не выдумывать ответственных','Не назначать срок без основания']},output:{invented_names:0,invented_dates:0,unresolved:['Ответственные','Сроки']},inputFormat:'rules',outputFormat:'checks'},
        output:{title:'Результат',description:'Пример протокола содержит решения, задачи и явные пробелы. Внешние календари или трекеры не используются.',input:'Структура демонстрационного разговора',output:null,inputFormat:'reviewed notes',outputFormat:'json'}
      }
    }
  };
  Object.values(jobs).forEach(job=>{job.steps.output.output=job.result;});
  const unused={extract:{title:'Извлечение',description:'Работа с текстами и структурой документов.'},build:{title:'Построение',description:'Специализированный инструмент для скриптов и параметрической геометрии.'},transcribe:{title:'Расшифровка',description:'Работа с речью, расшифровками и решениями из разговора.'}};
  const state={task:'document',step:0,node:'input',running:false,timer:null};
  const route=()=>['input','router',jobs[state.task].tool,'verify','output'];
  function syncRunButton(){
    $('#run-example').textContent=state.running?'Пауза':state.step===route().length-1?'Повторить пример':state.step>0?'Продолжить':'Пройти пример';
  }
  function stop(){clearTimeout(state.timer);state.timer=null;state.running=false;syncRunButton();}
  function revealCurrentNode(){
    const container=$('.n-map-scroll'),node=$('.n-node.is-current');
    if(!container||!node||container.scrollWidth<=container.clientWidth)return;
    const frame=container.getBoundingClientRect(),box=node.getBoundingClientRect();
    if(box.left<frame.left || box.right>frame.right){
      const x=container.scrollLeft+box.left-frame.left+box.width/2-frame.width/2;
      container.scrollLeft=Math.max(0,x);
    }
  }
  function inspect(node){
    state.node=node;
    const job=jobs[state.task],active=route().includes(node),data=job.steps[node] || unused[node];
    $('#inspector-title').textContent=data.title;
    $('#node-mode').textContent=active?'В маршруте':'Не участвует';
    $('#node-description').textContent=active?data.description:data.description+' Этот инструмент не участвует в выбранном примере.';
    $('#node-input').textContent=active?format(node==='input'?job.input:data.input):'Для этого сценария данные не передаются.';
    $('#node-output').textContent=active?format(data.output):'Выберите другую задачу, чтобы исследовать эту ветку.';
    $('#input-format').textContent=active?data.inputFormat:'—';$('#output-format').textContent=active?data.outputFormat:'—';
    document.querySelectorAll('[data-node]').forEach(el=>el.setAttribute('aria-pressed',String(el.dataset.node===node)));
  }
  function render(){
    const steps=route(),activeEdges=steps.slice(1).map((id,index)=>steps[index]+'-'+id);
    document.querySelectorAll('[data-task]').forEach(el=>el.setAttribute('aria-pressed',String(el.dataset.task===state.task)));
    document.querySelectorAll('[data-node]').forEach(el=>{
      const index=steps.indexOf(el.dataset.node),inRoute=index>=0,done=inRoute&&index<state.step,current=index===state.step;
      el.classList.toggle('is-unused',!inRoute);el.classList.toggle('is-done',done);el.classList.toggle('is-current',current);
      el.querySelector('.n-node-state').textContent=!inRoute?'Не участвует':current?'Текущий шаг':done?'Пройдено':'Ожидает';
    });
    document.querySelectorAll('[data-edge]').forEach(el=>{
      const index=activeEdges.indexOf(el.dataset.edge),inRoute=index>=0;
      el.classList.toggle('is-route',inRoute);el.classList.toggle('is-done',inRoute&&index<state.step);el.classList.toggle('is-flow',state.running&&inRoute&&index===state.step);
    });
    $('#step-progress').textContent='Шаг '+(state.step+1)+' из '+steps.length+(state.step===steps.length-1?' · пример пройден':'');
    $('#next-step').disabled=state.step===steps.length-1;
    $('#real-case').hidden=state.task!=='cad';
    inspect(state.node);syncRunButton();
  }
  function next(){
    const steps=route();
    if(state.step<steps.length-1){state.step+=1;state.node=steps[state.step];render();revealCurrentNode();}
  }
  function tick(){
    if(!state.running)return;
    if(state.step===route().length-1){stop();render();return;}
    state.timer=setTimeout(()=>{if(!state.running)return;next();tick();},matchMedia('(prefers-reduced-motion: reduce)').matches?300:1050);
  }
  document.querySelectorAll('[data-task]').forEach(el=>el.addEventListener('click',()=>{stop();state.task=el.dataset.task;state.step=0;state.node='input';render();revealCurrentNode();}));
  document.querySelectorAll('[data-node]').forEach(el=>el.addEventListener('click',()=>{stop();inspect(el.dataset.node);render();}));
  $('#next-step').addEventListener('click',()=>{stop();next();});
  $('#reset-example').addEventListener('click',()=>{stop();state.step=0;state.node='input';render();revealCurrentNode();});
  $('#run-example').addEventListener('click',()=>{
    if(state.running){stop();render();return;}
    if(state.step===route().length-1){state.step=0;state.node='input';}
    state.running=true;state.node=route()[state.step];render();revealCurrentNode();tick();
  });
  $('#export-example').addEventListener('click',()=>{
    const job=jobs[state.task],data={type:'portfolio_demo',scenario:job.title,route:route(),input:job.input,result:job.result,model_called:false};
    const url=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)+'\n'],{type:'application/json;charset=utf-8'}));
    const anchor=document.createElement('a');anchor.href=url;anchor.download='navigator-'+state.task+'-example.json';document.body.append(anchor);anchor.click();anchor.remove();setTimeout(()=>URL.revokeObjectURL(url),2000);
  });
  document.addEventListener('visibilitychange',()=>{if(document.hidden){stop();render();}});
  render();
})();
