'use strict';
document.addEventListener('DOMContentLoaded',()=>{
  const menu=document.querySelector('#navLinks'),toggle=document.querySelector('#menuToggle');
  const close=()=>{menu.classList.remove('active');toggle.setAttribute('aria-expanded','false');toggle.setAttribute('aria-label','Открыть меню');};
  toggle.addEventListener('click',()=>{
    const open=menu.classList.toggle('active');toggle.setAttribute('aria-expanded',String(open));toggle.setAttribute('aria-label',open?'Закрыть меню':'Открыть меню');
  });
  menu.querySelectorAll('a').forEach(a=>a.addEventListener('click',close));
  document.addEventListener('keydown',e=>{if(e.key==='Escape'&&menu.classList.contains('active')){close();toggle.focus();}});
  const desktop=matchMedia('(min-width:901px)');desktop.addEventListener('change',close);

  // Local demo ticket configuration: displayed totals and validation derive from one price table.
  const form=document.querySelector('#ticketForm'),type=document.querySelector('#ticketType'),qty=document.querySelector('#gfQty'),total=document.querySelector('#gfTotal'),status=document.querySelector('#gfStatus');
  const price={oneday:600,allinclusive:1500,group:400};
  const cards=[...document.querySelectorAll('.select-ticket')];
  const format=n=>new Intl.NumberFormat('ru-RU').format(n)+' ₽';
  const sync=()=>{
    const min=type.value==='group'?5:1; qty.min=String(min);
    const n=qty.valueAsNumber, valid=Number.isInteger(n)&&n>=min&&n<=20;
    qty.setCustomValidity(valid?'':'Количество гостей: '+min+'–20.');
    total.textContent=(Object.hasOwn(price,type.value)&&valid)?format(price[type.value]*n):'—';
    cards.forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.ticket===type.value)));
    status.textContent='';
  };
  cards.forEach(b=>b.addEventListener('click',()=>{
    if(!Object.hasOwn(price,b.dataset.ticket))return;
    type.value=b.dataset.ticket;const min=type.value==='group'?5:1;
    if(!Number.isInteger(qty.valueAsNumber)||qty.valueAsNumber<min||qty.valueAsNumber>20)qty.value=String(min);
    sync();type.focus({preventScroll:true});form.scrollIntoView({block:'start',behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth'});
  }));
  type.addEventListener('change',()=>{
    if(type.value==='group'&&qty.valueAsNumber<5)qty.value='5';sync();
  });
  qty.addEventListener('input',sync);
  const name=document.querySelector('#gfName');
  name.addEventListener('input',()=>name.setCustomValidity(''));
  form.querySelector('button[type="submit"]').disabled=false;
  form.addEventListener('submit',e=>{
    e.preventDefault();sync();name.setCustomValidity(name.value.trim()?'':'Введите условное имя.');
    if(!form.reportValidity())return;
    status.textContent='Демо-расчёт: '+format(price[type.value]*qty.valueAsNumber)+'. Билеты не куплены, данные не отправлены.';
    name.value='';document.querySelector('#gfEmail').value='';
  });
  sync();

  const dialog=document.querySelector('#galleryDialog'),full=document.querySelector('#galleryFull'),caption=document.querySelector('#galleryCaption'),closeBtn=dialog.querySelector('.lightbox-close');
  let previous=null;
  document.querySelectorAll('.masonry-item').forEach(b=>b.addEventListener('click',()=>{
    const img=b.querySelector('img');previous=b;
    full.src=img.getAttribute('src');full.alt=img.alt;caption.textContent=img.alt+' · иллюстрация демонстрационной галереи';
    dialog.showModal();closeBtn.focus();
  }));
  closeBtn.addEventListener('click',()=>dialog.close());
  dialog.addEventListener('click',e=>{if(e.target===dialog){const r=dialog.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)dialog.close();}});
  dialog.addEventListener('close',()=>{previous?.focus();previous=null;});
});
