export function configError(c){
 const required=['name','frame_width_mm','frame_depth_mm','height_mm','pitch_mm','shelf_slots','finish'];
 const problem=(field,message)=>({field,message});
 if(!c||typeof c!=='object'||Array.isArray(c)||Object.keys(c).length!==required.length||required.some(k=>!Object.hasOwn(c,k)))return problem(null,'Неполный набор параметров.');
 if(typeof c.name!=='string'||c.name.trim()!==c.name||!/^[a-z][a-z0-9_-]{0,24}$/.test(c.name))return problem('name','Недопустимое имя файла.');
 for(const [k,min,max,label] of [['frame_width_mm',620,1240,'Ширина'],['frame_depth_mm',380,520,'Глубина'],['height_mm',1000,1900,'Высота'],['pitch_mm',64,96,'Шаг']]){
  if(typeof c[k]!=='number'||!Number.isFinite(c[k])||c[k]<min||c[k]>max)return problem(k,label+': допустимо '+min+'–'+max+' мм.');
 }
 if(!['pearl','graphite','moss'].includes(c.finish))return problem('finish','Выберите отделку.');
 if(!Array.isArray(c.shelf_slots)||c.shelf_slots.length<2||c.shelf_slots.length>5||c.shelf_slots.some((s,i)=>!Number.isSafeInteger(s)||(i>0&&s<=c.shelf_slots[i-1])))return problem('shelf_slots','Укажите 2–5 разных целых номеров по возрастанию.');
 const max=maxSlot(c);
 if(c.shelf_slots[0]<0||c.shelf_slots.at(-1)>max)return problem('shelf_slots','Допустимые номера уровней: 0–'+max+'.');
 if(c.shelf_slots.some((s,i)=>i>0&&(s-c.shelf_slots[i-1])*c.pitch_mm<180))return problem('shelf_slots','Между центрами соседних полок должно быть ≥180 мм.');
 return null;
}
export function validateConfig(c){return configError(c)?.message??null;}
export function maxSlot(c){return Math.floor((c.height_mm-390)/c.pitch_mm);}
export function envelope(c){return [c.frame_width_mm+74,c.frame_depth_mm+110,c.height_mm];}
export function deckHeights(c){return c.shelf_slots.map(i=>290+i*c.pitch_mm);}
export function readSlots(s){if(typeof s!=='string'||!/^\s*-?\d+(?:\s*,\s*-?\d+)*\s*$/.test(s))return [];return s.split(',').map(x=>Number(x.trim()));}
export function numbersOkay(c){
 return [['frame_width_mm',620,1240],['frame_depth_mm',380,520],['height_mm',1000,1900],['pitch_mm',64,96]].every(([k,min,max])=>typeof c[k]==='number'&&Number.isFinite(c[k])&&c[k]>=min&&c[k]<=max);
}
