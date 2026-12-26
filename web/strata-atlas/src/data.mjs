// Canonical conceptual plan data, in metres; origin at building centre,
// +X east, +Z south. Areas are rectangular schematic zones, not certified net areas.
const room=(id,label,type,x0,z0,x1,z1,note)=>Object.freeze({id,label,type,x0,z0,x1,z1,note,area:Number(((x1-x0)*(z1-z0)).toFixed(6))});
const levels=[
 {id:"garden",level:1,code:"01",name:"Garden",bedrooms:1,aspect:"Сад",terrace:17.5,width:14,depth:9,description:"Первый этаж · приватный сад",story:"Открытая дневная зона и отдельная спальня. Прямой выход к террасе.",
  rooms:[
   room("living","Гостиная","living",-6.75,-4.25,-.1,.4,"Большое окно на северо-запад и свободная зона отдыха."),
   room("kitchen","Кухня-столовая","kitchen",-6.75,.4,-.1,4.25,"Общая зона с островом и столом у выхода на террасу."),
   room("hall","Галерея","hall",-.1,-4.25,2.1,4.25,"Связывает все комнаты и вход с лестничной площадкой."),
   room("bedroom","Спальня","bed",2.1,-4.25,6.75,.7,"Двуспальная кровать и отдельный шкаф."),
   room("bath","Ванная","bath",2.1,.7,4.3,4.25,"Отдельный санузел у приватной зоны."),
   room("utility","Гардероб","utility",4.3,.7,6.75,4.25,"Гардероб с доступом из основной спальни.")
  ],openPairs:[["living","kitchen"]],doors:[["living","hall"],["kitchen","hall"],["hall","bedroom"],["hall","bath"],["bedroom","utility"]]},
 {id:"canopy",level:2,code:"02",name:"Canopy",bedrooms:2,aspect:"Кроны",terrace:12.0,width:14,depth:9,description:"Второй этаж · окна в кронах",story:"Две независимые спальни и большая общая гостиная. Балкон вдоль фасада.",
  rooms:[
   room("living","Гостиная","living",-6.75,-4.25,0,1.3,"Гостиная с двумя группами посадки и панорамным остеклением."),
   room("kitchen","Кухня-столовая","kitchen",-6.75,1.3,0,4.25,"Линейная кухня и обеденный стол рядом с балконом."),
   room("hall","Галерея","hall",0,-4.25,1.8,4.25,"Распределительный коридор для приватных и общих комнат."),
   room("bedroom","Спальня 1","bed",1.8,-4.25,6.75,-.2,"Основная спальня с нишей шкафа."),
   room("bedroom2","Спальня 2","bed",1.8,-.2,6.75,2.8,"Отдельная спальня с доступом из галереи."),
   room("bath","Ванная","bath",1.8,2.8,6.75,4.25,"Компактная ванная вдоль южной стены.")
  ],openPairs:[["living","kitchen"]],doors:[["living","hall"],["kitchen","hall"],["hall","bedroom"],["hall","bedroom2"],["hall","bath"]]},
 {id:"sky",level:3,code:"03",name:"Sky",bedrooms:2,aspect:"Панорама",terrace:26.0,width:12,depth:7.8,description:"Третий этаж · открытая терраса",story:"Отступ верхнего объёма освобождает широкую террасу. Две компактные спальни.",
  rooms:[
   room("living","Гостиная","living",-5.75,-3.65,-.5,.9,"Окна в двух направлениях и компактная зона отдыха."),
   room("kitchen","Кухня-столовая","kitchen",-5.75,.9,-.5,3.65,"Кухня рядом с выходом на широкую террасу."),
   room("hall","Галерея","hall",-.5,-3.65,1.15,3.65,"Переход между спальнями и общей зоной."),
   room("bedroom","Спальня 1","bed",1.15,-3.65,5.75,-.25,"Основная спальня с видом на город."),
   room("bedroom2","Спальня 2","bed",1.15,-.25,5.75,2.15,"Гостевая комната с компактной кроватью."),
   room("bath","Ванная","bath",1.15,2.15,5.75,3.65,"Санузел с прямым входом из галереи.")
  ],openPairs:[["living","kitchen"]],doors:[["living","hall"],["kitchen","hall"],["hall","bedroom"],["hall","bedroom2"],["hall","bath"]]}
];
export const LEVELS=Object.freeze(levels.map(v=>Object.freeze({...v,rooms:Object.freeze(v.rooms),area:Number(v.rooms.reduce((sum,r)=>sum+r.area,0).toFixed(6))})));
export const TYPE_COLORS=Object.freeze({living:"#b6bca2",kitchen:"#d4b99e",hall:"#dcd8c7",bed:"#acb9aa",bath:"#9eafbc",utility:"#c7bbaa"});
export const fmt=n=>Number(n.toFixed(5)).toLocaleString("ru-RU",{minimumFractionDigits:1,maximumFractionDigits:1});
export const levelOf=id=>LEVELS.find(x=>x.id===id)||LEVELS[0];
export const terraceOf=l=>Object.freeze({width:10,depth:l.terrace/10,x0:-5,x1:5,z0:l.depth/2,z1:l.depth/2+l.terrace/10});
export const roomOf=(id,rid)=>levelOf(id).rooms.find(x=>x.id===rid)||levelOf(id).rooms[0];
const pairMatch=(pairs,a,b)=>pairs.some(p=>p.includes(a)&&p.includes(b));
export function wallSegments(level){
 const walls=[];
 for(let i=0;i<level.rooms.length;i++)for(let j=i+1;j<level.rooms.length;j++){
  const a=level.rooms[i],b=level.rooms[j];if(pairMatch(level.openPairs,a.id,b.id))continue;
  let axis, fixed,lo,hi;
  const eq=(x,y)=>Math.abs(x-y)<1e-6;
  if(eq(a.x1,b.x0)||eq(b.x1,a.x0)){axis="z";fixed=eq(a.x1,b.x0)?a.x1:b.x1;lo=Math.max(a.z0,b.z0);hi=Math.min(a.z1,b.z1)}
  else if(eq(a.z1,b.z0)||eq(b.z1,a.z0)){axis="x";fixed=eq(a.z1,b.z0)?a.z1:b.z1;lo=Math.max(a.x0,b.x0);hi=Math.min(a.x1,b.x1)}
  if(!axis||hi-lo<.001)continue;
  let intervals=[[lo,hi]];
  if(pairMatch(level.doors,a.id,b.id)&&hi-lo>1.1){let centre=(lo+hi)/2;intervals=[[lo,centre-.45],[centre+.45,hi]]}
  for(const [from,to] of intervals)if(to-from>.01)walls.push({axis,fixed,from,to});
 }
 return walls;
}
export function planSvg(level,selected=null,mini=false){
 const terrace=terraceOf(level),vW=level.width+1.6,vH=level.depth+1.6+terrace.depth,ox=-vW/2,oz=-level.depth/2-.8;
 const rooms=level.rooms.map(r=>{
  const w=r.x1-r.x0,h=r.z1-r.z0,d=h,cx=(r.x0+r.x1)/2,cz=(r.z0+r.z1)/2;
  const code=r.id==="bedroom2"?"С2":{living:"Г",kitchen:"К",hall:"Х",bed:"С",bath:"В",utility:"Ш"}[r.type];
  const rect=(x,y,w,h,rx=.05)=>`<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${rx}"/>`;
  let furniture="";
  if(r.type==="living"){
   const sw=Math.min(3.2,w-1.1);furniture=rect(r.x0+.55,r.z0+.5,sw,.92)+rect(r.x0+.62,r.z0+.55,sw-.14,.24)+rect(cx-.675,cz-.35,1.35,.70)+rect(r.x1-1.19,r.z1-1.02,1.05,.44);
  }else if(r.type==="kitchen"){
   const run=Math.min(w-.35,4.4),tw=Math.min(2,w*.45),td=Math.min(.85,d*.26);
   furniture=rect(r.x0+.18,r.z1-.64,run,.64)+rect(cx-tw/2,cz-td/2,tw,td)+rect(cx-tw/2-.48,cz-.215,.43,.43)+rect(cx+tw/2+.05,cz-.215,.43,.43);
  }else if(r.type==="bed"){
   if(d>=2.6){const bw=Math.min(1.7,w-.45),bl=Math.min(2.1,d-.5),bx=cx-bw/2,bz=r.z0+.30;furniture=rect(bx,bz,bw,bl)+rect(bx+.09,bz+.10,bw*.42,.47)+rect(bx+bw*.51,bz+.10,bw*.42,.47)}
   else{const bw=Math.min(1.7,d-.45),bl=Math.min(2.1,w-.5),bx=r.x0+.25,bz=cz-bw/2;furniture=rect(bx,bz,bl,bw)+rect(bx+.10,bz+.09,.47,bw*.42)+rect(bx+.10,bz+bw*.51,.47,bw*.42)}
  }else if(r.type==="bath"){furniture=rect(r.x0+.14,r.z0+.12,Math.min(w-.35,1.6),Math.min(d-.30,.68),.16)+rect(r.x1-.825,cz-.235,.75,.47)+`<ellipse cx="${cx+.35}" cy="${r.z1-.34}" rx=".25" ry=".3"/>`}
  else if(r.type==="utility")furniture=rect(r.x1-.60,r.z0+.125,.58,d-.25);
  return `<g${mini?"":` data-plan-room="${r.id}"`}><rect x="${r.x0}" y="${r.z0}" width="${w}" height="${h}" rx=".025" fill="${selected===r.id?"#a8674f":TYPE_COLORS[r.type]}" stroke="#6b7b6b" stroke-width=".023"/><g fill="${selected===r.id?"#f3d9c8":"#f2eee1"}" fill-opacity=".72" stroke="#71806f" stroke-width=".027">${furniture}</g>${mini?"":`<rect x="${cx-.73}" y="${cz-.27}" width="1.46" height=".54" rx=".06" fill="${selected===r.id?"#8b4e3b":"#f2eee1"}" opacity=".94"/><text x="${cx}" y="${cz+.12}" text-anchor="middle" fill="${selected===r.id?"#fff":"#26332c"}" font-size=".33" font-weight="700">${code} · ${fmt(r.area)}</text>`}</g>`
 }).join("");
 const wall=wallSegments(level).map(s=>s.axis==="x"?`<path d="M${s.from} ${s.fixed}H${s.to}"/>`:`<path d="M${s.fixed} ${s.from}V${s.to}"/>`).join("");
 return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="${ox} ${oz} ${vW} ${vH}" role="img" aria-label="Схематический план ${level.name}"><rect x="${terrace.x0}" y="${terrace.z0}" width="${terrace.width}" height="${terrace.depth}" fill="#ddd9c8" stroke="#879684" stroke-width=".06"/><path d="M${terrace.x0} ${terrace.z0+.05}V${terrace.z1}H${terrace.x1}V${terrace.z0+.05}" fill="none" stroke="#a8674f" stroke-width=".085" stroke-dasharray=".25 .12"/>${mini?"":`<text x="0" y="${(terrace.z0+terrace.z1)/2+.11}" text-anchor="middle" fill="#534c3e" font-size=".33" font-weight="650">Терраса · ${fmt(level.terrace)} м²</text>`}<rect x="${-level.width/2}" y="${-level.depth/2}" width="${level.width}" height="${level.depth}" fill="#f3f0e2" stroke="#516455" stroke-width=".065"/>${rooms}<g fill="none" stroke="#5b6d5e" stroke-width=".105" pointer-events="none">${wall}</g><path d="M${-level.width/2} ${-level.depth/2-.28}h${level.width} M${-level.width/2} ${-level.depth/2-.42}v.28 M${level.width/2} ${-level.depth/2-.42}v.28" stroke="#879684" stroke-width=".025" fill="none"/><text x="0" y="${-level.depth/2-.36}" text-anchor="middle" fill="#3c5143" font-size=".32" font-family="sans-serif">${level.width.toString().replace(".",",")} м</text></svg>`;
}
