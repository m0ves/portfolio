'use strict';
document.addEventListener('DOMContentLoaded', () => {
  const panel = document.querySelector('#navbarNav');
  const menuButton = document.querySelector('.navbar-toggler');
  const closeMenu = () => {
    if (panel?.classList.contains('show') && window.bootstrap) bootstrap.Collapse.getOrCreateInstance(panel, {toggle:false}).hide();
  };
  panel?.querySelectorAll('a[href^="#"]').forEach(a => a.addEventListener('click', closeMenu));
  document.addEventListener('keydown', e => {
    if (e.key === 'Escape' && panel?.classList.contains('show')) { closeMenu();menuButton?.focus(); }
  });

  // One carousel, using actual responsive geometry instead of a fixed 320 px step.
  const rail = document.querySelector('.trainers-container');
  const cards = [...rail.querySelectorAll('.trainer-card')];
  const dots = [...document.querySelectorAll('.gallery-dots button')];
  const prev = document.querySelector('.prev-btn'), next = document.querySelector('.next-btn');
  const offsets = () => cards.map(c => Math.max(0, Math.min(rail.scrollWidth - rail.clientWidth, c.offsetLeft-cards[0].offsetLeft)));
  const reduced = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
  const sync = () => {
    const positions = offsets();
    const available = positions.map((x,i) => i===0 || Math.abs(x-positions[i-1]) > 1);
    let active = 0;
    positions.forEach((v,i)=>{ if(available[i] && Math.abs(rail.scrollLeft-v)<Math.abs(rail.scrollLeft-positions[active]))active=i; });
    dots.forEach((b,i)=> {
      b.hidden = !available[i];b.classList.toggle('active',i===active);
      b.setAttribute('aria-pressed',String(i===active));
    });
    prev.disabled=rail.scrollLeft < 2;
    next.disabled=rail.scrollLeft >= rail.scrollWidth-rail.clientWidth-2;
  };
  const go = x => rail.scrollTo({left:x,behavior:reduced()?'instant':'smooth'});
  prev.addEventListener('click',()=>{
    const earlier=offsets().filter(x=>x<rail.scrollLeft-2);go(earlier.length?earlier.at(-1):0);
  });
  next.addEventListener('click',()=>go(offsets().find(x=>x>rail.scrollLeft+2)??rail.scrollWidth-rail.clientWidth));
  dots.forEach((dot,i)=>dot.addEventListener('click',()=>go(offsets()[i])));
  rail.addEventListener('scroll',sync,{passive:true});
  if ('ResizeObserver' in window) new ResizeObserver(sync).observe(rail);else window.addEventListener('resize',sync);
  sync();

  const form=document.querySelector('#contactForm');
  const name=document.querySelector('#sfName'), phone=document.querySelector('#sfPhone');
  const button=form.querySelector('button[type="submit"]');
  const status=document.querySelector('#sfStatus');
  button.disabled=false;
  [name,phone].forEach(field=>field.addEventListener('input',()=>field.setCustomValidity('')));
  form.addEventListener('submit',e=>{
    e.preventDefault();
    name.setCustomValidity(name.value.trim()?'':'Введите условное имя.');
    const digits=phone.value.replace(/\D/g,'');
    phone.setCustomValidity(/^[+0-9()\s-]+$/.test(phone.value)&&digits.length>=7&&digits.length<=15?'':'Введите условный номер (7–15 цифр).');
    if(!form.reportValidity())return;
    status.textContent='Демо-запись проверена. Реальная заявка не отправлена.';
    form.reset();
  });
});
