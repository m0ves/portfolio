export const CONFIG_KEYS = ['product','size','shade','metal','kelvin','brightness'];
export const MONEY = new Intl.NumberFormat('ru-RU',{style:'currency',currency:'RUB',maximumFractionDigits:0});
export const FORMAT = n => MONEY.format(n);
export function find(cat,group,id){return cat[group].find(v=>group==='light'?v.kelvin===id:v.id===id);}
export function normalize(cat,c){
  if(!c||typeof c!=='object'||Array.isArray(c)||!CONFIG_KEYS.every(k=>Object.hasOwn(c,k))) throw new Error('Ожидался объект конфигурации со всеми обязательными полями.');
  const product=find(cat,'products',c.product);
  if(!product || !product.sizes.some(s=>s.id===c.size)||!find(cat,'shades',c.shade)||!find(cat,'metals',c.metal)||!find(cat,'light',c.kelvin)||!Number.isInteger(c.brightness)||c.brightness<0||c.brightness>100) throw new Error('Один или несколько параметров отсутствуют в каталоге.');
  return Object.fromEntries(CONFIG_KEYS.map(k=>[k,c[k]]));
}
export function defaultFor(cat,product){return normalize(cat,Object.hasOwn(cat.defaults,product)?cat.defaults[product]:cat.defaults.mira);}
export function resolve(cat,c){
  const cfg=normalize(cat,c);
  const p=find(cat,'products',cfg.product);
  return {cfg,p,s:p.sizes.find(s=>s.id===cfg.size),shade:find(cat,'shades',cfg.shade),metal:find(cat,'metals',cfg.metal),light:find(cat,'light',cfg.kelvin)};
}
export function code(cat,c){const {cfg:p}=resolve(cat,c);return [p.product.toUpperCase(),p.size.toUpperCase(),p.shade.slice(0,2).toUpperCase(),p.metal.slice(0,2).toUpperCase(),p.kelvin,p.brightness].join('–');}
export function scale(cat,c){
  const {p,s}=resolve(cat,c);
  const maxr=Math.max(...p.parts.flatMap(o=>o.points.map(x=>x[0]))),maxh=Math.max(...p.parts.flatMap(o=>o.points.map(x=>x[1])));
  return {radius:s.diameter/2000/maxr,height:s.height/1000/maxh,maxr,maxh};
}
export function lines(cat,c){
  const {p,s,shade,metal,light}=resolve(cat,c);
  return [
    {label:'Светильник / '+p.name,price:p.basePrice},
    {label:'Габарит '+s.label+' · Ø'+s.diameter+' × '+s.height+' мм',price:s.premium},
    {label:'Плафон / '+shade.label,price:shade.premium},
    {label:'Металл / '+metal.label,price:metal.premium},
    {label:'LED / '+light.kelvin+' К',price:light.premium}
  ];
}
export function total(cat,c){return lines(cat,c).reduce((a,v)=>a+v.price,0);}
export function startingPrice(cat,product){
  const p=find(cat,'products',product);
  if(!p)throw new Error('Неизвестная модель.');
  const min=options=>Math.min(...options.map(x=>x.premium));
  return p.basePrice+min(p.sizes)+min(cat.shades)+min(cat.metals)+min(cat.light);
}
export function specification(cat,c,comment=''){
  const {p,s,shade,metal,light,cfg}=resolve(cat,c);
  return {schema:'LUMEN-LIGHTING/1',demo:true,configuration:cfg,code:code(cat,cfg),product:p.name,dimensions_mm:{diameter:s.diameter,height_or_drop:s.height},finish:{shade:shade.label,metal:metal.label},light:{temperature_K:light.kelvin,dimming_percent:cfg.brightness,nominal_lumens:p.lumen,nominal_watts:p.watt},estimate:{currency:'RUB',lines:lines(cat,cfg),total:total(cat,cfg)},comment:String(comment).slice(0,1000),notice:'Концепт. Условные цены и характеристики, без фотометрических испытаний, заказа или отправки данных.'};
}
export function extractSpec(cat,json){
  if(json?.schema!=='LUMEN-LIGHTING/1')throw new Error('Неподдерживаемый формат спецификации.');
  return normalize(cat,json.configuration);
}
export function equal(a,b){return CONFIG_KEYS.every(k=>a?.[k]===b?.[k]);}
export function addSnapshot(cat,list,c,max=3){
  const normalized=normalize(cat,c);
  if(list.some(x=>equal(x,normalized))) return {list:[...list],status:'duplicate'};
  if(list.length>=max) return {list:[...list],status:'full'};
  return {list:[...list,normalized],status:'added'};
}
export function restore(cat,raw){
  try{
    const j=JSON.parse(raw);
    if(j?.schema!==1)throw new Error('schema');
    let config;try{config=normalize(cat,j.config);}catch{config=defaultFor(cat,'mira');}
    const list=[];
    for(const c of (Array.isArray(j.compare)?j.compare:[]).slice(0,32)){
      try{const x=normalize(cat,c);if(!list.some(k=>equal(k,x)))list.push(x);}catch{}
      if(list.length===3)break;
    }
    return {config,list};
  }catch{return {config:defaultFor(cat,'mira'),list:[]};}
}
export function stateJSON(cat,config,list){
  return JSON.stringify({schema:1,config:normalize(cat,config),compare:list.slice(0,3).map(c=>normalize(cat,c))});
}
export function encodeURL(cat,c,url){
  const u=new URL(url);u.searchParams.delete('lumen');u.searchParams.set('lumen',JSON.stringify(normalize(cat,c)));u.hash='lab';return u.href;
}
export function decodeURL(cat,url){
  try{const str=new URL(url).searchParams.get('lumen');return str&&str.length<=4096?normalize(cat,JSON.parse(str)):null;}catch{return null;}
}
function csvCell(value){
  let s=String(value);
  // CSV is opened in spreadsheets. Quoting alone does not neutralize formulas.
  // Prefix potentially executable text, including leading control whitespace.
  if(typeof value==='string'&&(/^\s*[=+\-@]/.test(s)||/^[\t\r\n]/.test(s)))s="'"+s;
  return '"'+s.replaceAll('"','""')+'"';
}
export function csv(cat,c,comment=''){
  const {p,s,cfg}=resolve(cat,c);
  const rows=[['LUMEN / демонстрационная спецификация',code(cat,c)],['Модель',p.name],['Диаметр, мм',s.diameter],['Высота/длина подвеса, мм',s.height],['Температура, К',cfg.kelvin],['Яркость, %',cfg.brightness],[],['Позиция','Стоимость, ₽'],...lines(cat,c).map(v=>[v.label,v.price]),['Итого',total(cat,c)],['Примечание','Условные цены, не заказ.']];
  if(String(comment).trim())rows.push(['Комментарий',String(comment).slice(0,1000)]);
  return '\uFEFF'+rows.map(line=>line.map(csvCell).join(';')).join('\r\n')+'\r\n';
}
