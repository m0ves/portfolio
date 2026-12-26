'use strict';
// Local catalog; no real checkout, no API, no personal data persistence.
const products = Object.freeze({
  'bread-1':Object.freeze({name:'Деревенский хлеб',price:250}),
  'pastry-1':Object.freeze({name:'Круассан с миндалём',price:180}),
  'dessert-1':Object.freeze({name:'Ягодный тарт',price:320}),
  'bread-2':Object.freeze({name:'Багет с чесноком',price:190})
});
const KEY='m0ves-pretzel-demo-v1';
const MAX=99;
function readCart(value){
  const res=new Map();
  if(!Array.isArray(value)||value.length>100)return res;
  for(const item of value){
    if(!item||typeof item!=='object'||!Object.hasOwn(products,item.id)||!Number.isInteger(item.quantity)||item.quantity<1||item.quantity>MAX)continue;
    res.set(item.id,Math.min(MAX,(res.get(item.id)||0)+item.quantity));
  }
  return res;
}
function encodeCart(cart){return [...cart].map(([id,quantity])=>({id,quantity}));}
function summary(cart){let count=0,total=0;for(const [id,n] of cart){count+=n;total+=products[id].price*n;}return {count,total};}
document.addEventListener('DOMContentLoaded',()=>{
  const fmt=n=>new Intl.NumberFormat('ru-RU').format(n)+' ₽';
  const q=(sel)=>document.querySelector(sel);
  const panel=q('#navbarNav');
  panel?.querySelectorAll('a[href^="#"]').forEach(a=>a.addEventListener('click',()=>{
    if(panel.classList.contains('show')&&window.bootstrap)bootstrap.Collapse.getOrCreateInstance(panel,{toggle:false}).hide();
  }));
  document.addEventListener('keydown',e=>{if(e.key==='Escape'&&panel?.classList.contains('show')&&window.bootstrap){bootstrap.Collapse.getOrCreateInstance(panel,{toggle:false}).hide();q('.navbar-toggler').focus();}});

  const rail=q('.menu-gallery'),cards=[...rail.querySelectorAll('.product-card')],filters=[...document.querySelectorAll('.category-btn')],prev=q('.prev-btn'),next=q('.next-btn');
  let selected='all';
  const motion=()=>matchMedia('(prefers-reduced-motion: reduce)').matches;
  const updateRail=()=>{prev.disabled=rail.scrollLeft<2;next.disabled=rail.scrollLeft>=rail.scrollWidth-rail.clientWidth-2;};
  const step=()=>{const visible=cards.filter(c=>!c.hidden);return visible.length>1?visible[1].offsetLeft-visible[0].offsetLeft:(visible[0]?.getBoundingClientRect().width||rail.clientWidth);};
  filters.forEach(btn=>btn.addEventListener('click',()=>{
    selected=btn.dataset.category;
    filters.forEach(b=>{b.classList.toggle('active',b===btn);b.setAttribute('aria-pressed',String(b===btn));});
    cards.forEach(c=>c.hidden=selected!=='all'&&c.dataset.category!==selected);
    rail.scrollTo({left:0,behavior:'instant'});q('#menuCount').textContent='Показано: '+cards.filter(c=>!c.hidden).length+' из '+cards.length;
    requestAnimationFrame(updateRail);
  }));
  prev.addEventListener('click',()=>rail.scrollBy({left:-step(),behavior:motion()?'instant':'smooth'}));
  next.addEventListener('click',()=>rail.scrollBy({left:step(),behavior:motion()?'instant':'smooth'}));
  rail.addEventListener('scroll',updateRail,{passive:true});
  if('ResizeObserver'in window)new ResizeObserver(updateRail).observe(rail);
  q('#menuCount').textContent='Показано: '+cards.length+' из '+cards.length;updateRail();

  let cart=new Map(),storageOK=true;
  try {const raw=localStorage.getItem(KEY);if(raw)cart=readCart(JSON.parse(raw));}
  catch {cart=new Map();storageOK=false;}
  function save(){
    try {localStorage.setItem(KEY,JSON.stringify(encodeCart(cart)));storageOK=true;}
    catch {storageOK=false;}
  }
  function message(text){
    [q('#cartNote'),q('#menuStatus')].forEach(n=>{if(n)n.textContent=text;});
  }
  function node(tag,className,text){const el=document.createElement(tag);if(className)el.className=className;if(text!==undefined)el.textContent=text;return el;}
  function qtyButton(id,text,action,label,disabled=false){
    const b=node('button','btn btn-outline-secondary qty-btn',text);b.type='button';b.dataset.cartAction=action;b.dataset.id=id;b.setAttribute('aria-label',label);b.disabled=disabled;return b;
  }
  function render(focus){
    const {count,total}=summary(cart);
    const badge=q('.cart-counter');badge.hidden=count===0;badge.textContent=String(count);q('#orderCount').textContent=count?'('+count+')':'';
    q('#cartEmpty').hidden=count!==0;q('#cartFilled').hidden=count===0;q('#orderTotal').textContent=fmt(total);
    cards.forEach(c=>{const b=c.querySelector('.btn-add'),active=cart.has(c.dataset.product);b.classList.toggle('added',active);b.setAttribute('aria-label','Добавить '+products[c.dataset.product].name+(active?', в корзине '+cart.get(c.dataset.product):''));b.firstElementChild.className='fas '+(active?'fa-check':'fa-plus');});
    const rows=q('#cartItems');rows.replaceChildren();
    for(const [id,n] of cart){
      const p=products[id],row=node('div','order-item'),info=node('div','item-info'),controls=node('div','item-controls');
      info.append(node('div','fw-semibold',p.name),node('div','small text-muted',fmt(p.price)+' × '+n));
      controls.append(node('strong','item-total',fmt(p.price*n)),qtyButton(id,'−','minus','Уменьшить количество: '+p.name,n<=1),node('span','cart-qty',String(n)),qtyButton(id,'+','plus','Увеличить количество: '+p.name,n>=MAX),qtyButton(id,'×','remove','Удалить: '+p.name));
      row.append(info,controls);rows.append(row);
    }
    // When quantity is changed by a keyboard user, restore focus to the rebuilt control.
    if(focus){
      const candidates=[...rows.querySelectorAll('button')];let target=candidates.find(b=>b.dataset.id===focus.id&&b.dataset.cartAction===focus.action&&!b.disabled);
      if(!target)target=candidates.find(b=>b.dataset.id===focus.id&&!b.disabled);
      (target||(count?q('#checkOrder'):q('#cartEmpty button')))?.focus({preventScroll:true});
    }
  }
  function commit(text,focus){
    save();render(focus);q('#orderStatus').textContent='';
    message(text+(storageOK?'':' Браузер не разрешил постоянное сохранение; корзина действует до закрытия страницы.'));
  }
  document.querySelectorAll('[data-product-id]').forEach(b=>b.addEventListener('click',()=>{
    const id=b.dataset.productId;if(!Object.hasOwn(products,id))return;
    if((cart.get(id)||0)>=MAX){message('Максимум 99 единиц одного товара.');return;}
    cart.set(id,(cart.get(id)||0)+1);commit('Добавлено: '+products[id].name+'. '+summary(cart).count+' шт. · '+fmt(summary(cart).total));
  }));
  q('#cartItems').addEventListener('click',e=>{
    const b=e.target.closest('button[data-cart-action]');if(!b)return;
    const id=b.dataset.id,n=cart.get(id);if(!n)return;
    const action=b.dataset.cartAction;
    if(action==='remove')cart.delete(id);
    if(action==='minus'&&n>1)cart.set(id,n-1);
    if(action==='plus'&&n<MAX)cart.set(id,n+1);
    commit('Корзина обновлена: '+fmt(summary(cart).total),{id,action});
  });
  q('#checkOrder').addEventListener('click',()=>{
    const s=summary(cart);if(!s.count)return;
    q('#orderStatus').textContent='Проверено '+s.count+' шт., '+fmt(s.total)+'. Реальный заказ не оформлен, оплаты нет.';
  });
  q('#clearCart').addEventListener('click',()=>{cart.clear();commit('Корзина очищена.');q('#cartEmpty button').focus();});
  const orderModal=q('#orderModal'), full=q('#fullMenuModal');
  q('#menuToCart').addEventListener('click',()=>{
    if(!window.bootstrap)return;
    full.addEventListener('hidden.bs.modal',()=>bootstrap.Modal.getOrCreateInstance(orderModal).show(),{once:true});
    bootstrap.Modal.getOrCreateInstance(full).hide();
  });
  orderModal.addEventListener('show.bs.modal',()=>{q('#orderStatus').textContent='';render();});
  const form=q('#contactForm'),name=q('#pbName');form.querySelector('button[type=submit]').disabled=false;
  name.addEventListener('input',()=>name.setCustomValidity(''));
  form.addEventListener('submit',e=>{
    e.preventDefault();name.setCustomValidity(name.value.trim()?'':'Введите условное имя.');
    if(!form.reportValidity())return;q('#pbStatus').textContent='Демо-форма проверена. Сообщение не отправлено.';form.reset();
  });
  render();
});
