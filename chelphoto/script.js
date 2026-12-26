'use strict';
document.addEventListener('DOMContentLoaded',()=>{
  const year=document.querySelector('#currentYear');if(year)year.textContent=new Date().getFullYear();
  if(window.Swiper)new Swiper('.gallery-swiper',{
    slidesPerView:1,spaceBetween:16,loop:false,
    speed:matchMedia('(prefers-reduced-motion: reduce)').matches?0:250,
    pagination:{el:'.swiper-pagination',clickable:true},
    navigation:{nextEl:'.swiper-button-next',prevEl:'.swiper-button-prev'},
    a11y:{prevSlideMessage:'Предыдущий кадр',nextSlideMessage:'Следующий кадр',firstSlideMessage:'Первый кадр',lastSlideMessage:'Последний кадр',paginationBulletMessage:'Кадр {{index}}',slideLabelMessage:'{{index}} из {{slidesLength}}'},
    keyboard:{enabled:true,onlyInViewport:true},breakpoints:{768:{slidesPerView:2},992:{slidesPerView:3}}
  });
  else document.querySelector('.gallery-swiper')?.classList.add('gallery-static');
  const panel=document.querySelector('#navbarNav');
  const closeMenu=()=>panel?.classList.contains('show')&&window.bootstrap&&bootstrap.Collapse.getOrCreateInstance(panel,{toggle:false}).hide();
  panel?.querySelectorAll('a[href^="#"],button[data-bs-toggle]').forEach(a=>a.addEventListener('click',closeMenu));
  document.addEventListener('keydown',e=>{if(e.key==='Escape'&&panel?.classList.contains('show')){closeMenu();document.querySelector('.navbar-toggler').focus();}});
  const modal=document.querySelector('#contactModal'),form=document.querySelector('#contactForm'),name=document.querySelector('#name'),phone=document.querySelector('#phone');
  const choice=document.querySelector('#package'),status=document.querySelector('#photoStatus');
  document.querySelector('#photoSubmit').disabled=false;
  modal.addEventListener('show.bs.modal',e=>{
    const packageId=e.relatedTarget?.dataset.package;
    choice.value=['standard','premium','express'].includes(packageId)?packageId:'';
    status.textContent='';
  });
  [name,phone].forEach(field=>field.addEventListener('input',()=>field.setCustomValidity('')));
  form.addEventListener('submit',e=>{
    e.preventDefault();name.setCustomValidity(name.value.trim()?'':'Введите условное имя.');
    const digits=phone.value.replace(/\D/g,'');
    phone.setCustomValidity(/^[+0-9()\s-]+$/.test(phone.value)&&digits.length>=7&&digits.length<=15?'':'Введите условный номер (7–15 цифр).');
    if(!form.reportValidity())return;
    status.textContent='Демо-форма проверена. Реальное сообщение не отправлено.';form.reset();
  });
  modal.addEventListener('hidden.bs.modal',()=>{form.reset();[name,phone].forEach(f=>f.setCustomValidity(''));status.textContent='';});
});
