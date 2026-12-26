// Pure input-domain contract shared by the configurator and Node tests.
export const fieldNames=['base_width_mm','base_depth_mm','base_thickness_mm','work_width_mm','work_depth_mm','work_height_mm','reach_mm'];
const limits={base_width_mm:[250,520],base_depth_mm:[190,390],base_thickness_mm:[10,20],work_width_mm:[100,360],work_depth_mm:[70,230],work_height_mm:[28,60],reach_mm:[25,34]};
export function validate(g){
 const errors=[];
 if(!g||typeof g!=='object'||Array.isArray(g))return [['base_width_mm','Неполный набор параметров.']];
 for(const k of fieldNames){const [lo,hi]=limits[k];if(!Number.isFinite(g[k])||g[k]<lo||g[k]>hi)errors.push([k,'Диапазон '+lo+'–'+hi+' мм.'])}
 if(errors.length)return errors;
 for(const [b,w] of [['base_width_mm','work_width_mm'],['base_depth_mm','work_depth_mm']]){
  if(g[b]/2-19<g[w]/2+Math.max(29,g.reach_mm+13)+.5)errors.push([b,'Недостаточная длина паза для выбранной заготовки.']);
  if(g[b]/2-8<g[w]/2+g.reach_mm+20)errors.push([b,'Прижим выходит за допустимую границу плиты.']);
  if(g[w]/2+29<37)errors.push([w,'Недостаточный размер заготовки.'])
 }
 if(g.work_depth_mm*.32<22)errors.push(['work_depth_mm','Между прижимами слишком мало места.']);
 if(g.base_depth_mm/2-g.work_depth_mm*.32<46)errors.push(['base_depth_mm','Ряд прижимов близко к опорам плиты.']);
 return errors;
}
export function validConfig(g){
 if(!g||typeof g!=='object'||Array.isArray(g)||Object.keys(g).length!==fieldNames.length+1||
    !fieldNames.every(k=>Object.hasOwn(g,k))||!Object.hasOwn(g,'name')||
    typeof g.name!=='string'||g.name.trim()!==g.name||!/^[a-z][a-z0-9_-]{0,31}$/.test(g.name))return false;
 return validate(g).length===0;
}
