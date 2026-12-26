// FORMA System 01 — pure configuration domain. No DOM, WebGL or storage dependencies.
export const WIDTHS = Object.freeze([1200, 1400, 1600, 1800, 2000]);
export const DEPTHS = Object.freeze([650, 750]);
export const HEIGHT = 740;
export const TOP_THICKNESS = 30;
export const WOODS = Object.freeze({
  oak: { label: 'Дуб', color: '#b18a58', edge: '#a07e57', roughness: .48, priceM2: 12400, riser: 3600, code: 'O' },
  walnut: { label: 'Орех', color: '#65432c', edge: '#503321', roughness: .39, priceM2: 16900, riser: 4600, code: 'W' },
  ash: { label: 'Ясень', color: '#cfb99a', edge: '#b69f7e', roughness: .61, priceM2: 11200, riser: 3300, code: 'A' },
});
export const FRAMES = Object.freeze({
  graphite: { label: 'Графит', color: '#333a37', roughness: .34, surcharge: 0, code: 'G' },
  chalk: { label: 'Мел', color: '#d8d6ca', roughness: .47, surcharge: 350, code: 'C' },
  olive: { label: 'Олива', color: '#777e65', roughness: .42, surcharge: 500, code: 'V' },
});
export const BASES = Object.freeze({
  portal: { label: 'Рамная', price: 7250, code: 'P' },
  central: { label: 'Т-образная', price: 8400, code: 'T' },
});
export const MODULES = Object.freeze({
  riser: { label: 'Полка для монитора', detail: '760 × 230 мм · в цвет столешницы', price: null },
  tray: { label: 'Кабельный лоток', detail: 'под столешницей · металл', price: 2450 },
  drawer: { label: 'Выдвижной лоток', detail: '320 × 260 мм · металл', price: 3700 },
});
export const SCHEMA = 'forma-kit/v1';
export const DEFAULT_CONFIG = Object.freeze({ width: 1400, depth: 750, wood: 'walnut', frame: 'graphite', base: 'portal', modules: Object.freeze(['riser', 'tray']) });
const keys = Object.keys(DEFAULT_CONFIG);
const own = (o,k) => Object.hasOwn(o,k);
export function createDefault() {
  return {...DEFAULT_CONFIG, modules: [...DEFAULT_CONFIG.modules]};
}
export function normalize(input) {
  const clean = createDefault();
  if (!input || typeof input !== 'object' || Array.isArray(input)) return clean;
  if (WIDTHS.includes(input.width)) clean.width = input.width;
  if (DEPTHS.includes(input.depth)) clean.depth = input.depth;
  if (typeof input.wood === 'string' && own(WOODS,input.wood)) clean.wood = input.wood;
  if (typeof input.frame === 'string' && own(FRAMES,input.frame)) clean.frame = input.frame;
  if (typeof input.base === 'string' && own(BASES,input.base)) clean.base = input.base;
  if (Array.isArray(input.modules)) clean.modules = Object.keys(MODULES).filter(m => input.modules.includes(m));
  return clean;
}
export function validate(input) {
  if (!input || typeof input !== 'object' || Array.isArray(input)) return 'Некорректный объект параметров.';
  if (Object.keys(input).some(k => !keys.includes(k)) || keys.some(k => !own(input,k))) return 'Набор параметров не соответствует версии схемы.';
  if (!WIDTHS.includes(input.width) || !DEPTHS.includes(input.depth)) return 'Размеры вне доступного ряда.';
  if (typeof input.wood !== 'string' || !own(WOODS,input.wood) ||
      typeof input.frame !== 'string' || !own(FRAMES,input.frame) ||
      typeof input.base !== 'string' || !own(BASES,input.base)) return 'Недопустимый материал или тип опор.';
  if (!Array.isArray(input.modules) || input.modules.some(m => typeof m !== 'string' || !own(MODULES,m)) || new Set(input.modules).size !== input.modules.length) return 'Некорректный список дополнений.';
  return null;
}
export function modulePrice(id, config) {
  const c = normalize(config);
  if (!own(MODULES,id)) throw new Error('Unknown module');
  return id === 'riser' ? WOODS[c.wood].riser : MODULES[id].price;
}
export function billOfMaterials(input) {
  const c = normalize(input);
  const wood = WOODS[c.wood], frame = FRAMES[c.frame], base = BASES[c.base];
  // Price steps of 100 RUB for simple catalog examples; integer arithmetic after area calculation.
  const tablePrice = Math.round((wood.priceM2 * c.width * c.depth / 1e6)/100)*100;
  const items = [
    { id: 'top', name: `Столешница · ${wood.label.toLowerCase()} ${c.width} × ${c.depth} × ${TOP_THICKNESS} мм`, quantity: 1, unitPrice: tablePrice },
    { id: 'supports', name: `Опора · ${base.label.toLowerCase()}, ${frame.label.toLowerCase()}`, quantity: 2, unitPrice: base.price + frame.surcharge },
    { id: 'beam', name: 'Связующий профиль', quantity: 1, unitPrice: 1900 + Math.round((c.width-1200)/200)*200 },
    { id: 'hardware', name: 'Крепёж и подпятники · комплект', quantity: 1, unitPrice: 1050 },
    ...c.modules.map(id => ({ id, name: MODULES[id].label, quantity: 1, unitPrice: modulePrice(id,c) })),
  ].map(item => ({ ...item, amount: item.quantity * item.unitPrice }));
  return {currency: 'RUB', demonstrationPrices: true, items, total: items.reduce((s,i)=>s+i.amount,0)};
}
export function derive(input) {
  const c = normalize(input), area = c.width*c.depth/1e6;
  return { config: c, area, size: `${c.width} × ${c.depth} × ${HEIGHT} мм`,
    code: `F01-${c.width/10}-${c.depth/10}-${WOODS[c.wood].code}${FRAMES[c.frame].code}${BASES[c.base].code}-${c.modules.map(m=>m[0].toUpperCase()).join('') || '0'}`,
    bill: billOfMaterials(c),
  };
}
export function fromURL(url) {
  const p = new URL(url, 'https://example.invalid/').searchParams;
  const c = {};
  if (p.has('w')) c.width = Number(p.get('w'));
  if (p.has('d')) c.depth = Number(p.get('d'));
  for (const [k,v] of [['wood','surface'],['frame','metal'],['base','base']]) if (p.has(v)) c[k] = p.get(v);
  if (p.has('kit')) c.modules = p.get('kit').split(',').filter(Boolean);
  return normalize(c);
}
export function toURL(config, url) {
  const c = normalize(config);
  const parsed = new URL(url, 'https://example.invalid/');
  parsed.searchParams.set('w',String(c.width));
  parsed.searchParams.set('d',String(c.depth));
  parsed.searchParams.set('surface', c.wood);
  parsed.searchParams.set('metal', c.frame);
  parsed.searchParams.set('base', c.base);
  parsed.searchParams.set('kit', c.modules.join(','));
  parsed.hash = '';
  return parsed.href;
}
export function exportConfiguration(config) {
  const d = derive(config);
  return {schema: SCHEMA, project: 'FORMA / System 01', configuration: d.config,
    dimensions: {width_mm:d.config.width,depth_mm:d.config.depth,height_mm:HEIGHT,overall_height_mm:d.config.modules.includes('riser')?851:HEIGHT,top_thickness_mm:TOP_THICKNESS},
    reference: d.code, estimate: d.bill,
    note: 'Демонстрационная конфигурация. Не заказ, не производственная документация.'};
}
export function importConfiguration(text) {
  if (typeof text!=='string' || text.length>65536) throw new Error('Файл слишком большой.');
  let obj;
  try {obj=JSON.parse(text.replace(/^\uFEFF/,''));} catch {throw new Error('Неверный формат JSON.');}
  if (!obj || obj.schema!==SCHEMA) throw new Error('Нужен файл FORMA System 01 версии forma-kit/v1.');
  const issue=validate(obj.configuration);
  if (issue) throw new Error(issue);
  // Calculated fields are not trusted. Recalculate after import.
  return normalize(obj.configuration);
}
export function billCSV(config) {
  const bill=billOfMaterials(config);
  const quote=s=>'"'+String(s).replaceAll('"','""')+'"';
  const lines=[['Компонент','Кол-во','Цена, руб.','Сумма, руб.'],...bill.items.map(i=>[i.name,i.quantity,i.unitPrice,i.amount]),['ИТОГО','','',bill.total],['Демонстрационные цены; не заказ','','','']];
  return '\uFEFF'+lines.map(row=>row.map(quote).join(';')).join('\r\n')+'\r\n';
}
