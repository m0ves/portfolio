import {resolve,scale,code} from './domain.mjs';
let id=0;
function rgb(hex,factor){
  const n=hex.slice(1).match(/../g).map(a=>Math.round(Math.min(255,parseInt(a,16)*factor)));
  return '#'+n.map(a=>a.toString(16).padStart(2,'0')).join('');
}
function silhouette(points,sx,sy,cx,by){
  const heights=[...new Set(points.map(x=>x[1]))].sort((a,b)=>a-b);
  const outer=heights.map(y=>{
    let radii=[];
    for(let i=0;i<points.length-1;i++){
      const [r1,h1]=points[i],[r2,h2]=points[i+1];
      if(y<Math.min(h1,h2)||y>Math.max(h1,h2))continue;
      if(h1===h2)radii.push(r1,r2);else radii.push(r1+(r2-r1)*(y-h1)/(h2-h1));
    }
    return [Math.max(0,...radii)*sx,by-y*sy];
  });
  const a=outer.map(([r,y])=>[cx+r,y]);
  const b=outer.slice().reverse().map(([r,y])=>[cx-r,y]);
  return 'M'+a.concat(b).map(([x,y])=>x.toFixed(2)+' '+y.toFixed(2)).join('L')+'Z';
}
export function diagram(cat,c,night=false,mini=false){
  const {p,s,shade,metal,light,cfg}=resolve(cat,c);const sc=scale(cat,c);
  const k=++id,prefix='lu'+k,w=mini?420:660,h=mini?180:520;
  const cx=w/2-(mini?0:12),bottom=mini?163:427,space=mini?140:340;
  const pxper=Math.min(space/(s.height/1000),(mini?220:350)/(s.diameter/1000));
  const sx=pxper*sc.radius,sy=pxper*sc.height;
  const top=bottom-(s.height/1000)*pxper,left=cx-(s.diameter/2000)*pxper,right=cx+(s.diameter/2000)*pxper;
  const color={shade:shade.hex,metal:metal.hex,black:'#353531',diffuser:cfg.brightness?light.hex:'#d4d0c4'};
  const bg=night?'#34362f':mini?'#dedacb':'#9d9685',stroke=night?'#d9d4c3':'#f3edde';
  const lines=mini?'':`<g stroke="${stroke}" stroke-opacity=".65" fill="none" stroke-width="1"><path d="M${right+18} ${top}H${Math.min(w-27,right+40)}V${bottom}H${right+18}M${left} ${bottom+19}v12H${right}v-12"/><path d="M${left-4} ${bottom+26}l8 8m${right-left-8} -8l8 8"/></g><g fill="${stroke}" font-family="Arial,sans-serif" font-size="12" font-weight="600"><text x="${Math.min(w-13,right+47)}" y="${(top+bottom)/2}" transform="rotate(-90 ${Math.min(w-13,right+47)} ${(top+bottom)/2})" text-anchor="middle">${s.height} mm</text><text x="${cx}" y="${bottom+48}" text-anchor="middle">Ø ${s.diameter} mm</text></g>`;
  const diffus=p.parts.find(i=>i.material==='diffuser'),dy=bottom-Math.min(...diffus.points.map(a=>a[1]))*sy;
  const title=mini?'':`<g fill="${stroke}" opacity=".94" font-family="Arial,sans-serif"><text x="20" y="500" font-size="10" letter-spacing="2">ORTHO / FRONT — ${p.name.toUpperCase()}</text><text x="640" y="500" text-anchor="end" font-size="10">${cfg.kelvin} K · ${cfg.brightness}%</text></g>`;
  return `<svg viewBox="0 0 ${w} ${h}" role="img" aria-label="Схема ${p.name}: диаметр ${s.diameter}, высота ${s.height} миллиметров; ${shade.label}, ${metal.label}; ${cfg.kelvin} К, ${cfg.brightness} процентов" preserveAspectRatio="xMidYMid meet"><defs>
  <radialGradient id="${prefix}bg"><stop stop-color="${night?'#515044':'#bcb2a0'}"/><stop offset="1" stop-color="${bg}"/></radialGradient>
  <radialGradient id="${prefix}glow"><stop stop-color="${light.hex}" stop-opacity="${cfg.brightness/100*.78}"/><stop offset="1" stop-color="${light.hex}" stop-opacity="0"/></radialGradient>
  ${Object.entries(color).map(([k,v])=>`<linearGradient id="${prefix}${k}"><stop stop-color="${rgb(v,.68)}"/><stop offset=".25" stop-color="${rgb(v,1.15)}"/><stop offset=".56" stop-color="${v}"/><stop offset=".88" stop-color="${rgb(v,.78)}"/><stop offset="1" stop-color="${rgb(v,.57)}"/></linearGradient>`).join('')}
  </defs><rect width="${w}" height="${h}" fill="url(#${prefix}bg)"/>${p.id==='vesper'?'':`<ellipse cx="${cx}" cy="${bottom+2}" rx="${Math.min(190,(right-left)*.65)}" ry="${mini?5:12}" fill="#22231a" opacity=".14"/>`}
  ${cfg.brightness?`<ellipse cx="${cx}" cy="${dy+(mini?15:35)}" rx="${Math.min(w*.42,(right-left)*.95)}" ry="${mini?42:120}" fill="url(#${prefix}glow)"/>`:''}
  ${p.parts.filter(i=>i.material!=='diffuser').map(x=>`<path d="${silhouette(x.points,sx,sy,cx,bottom)}" fill="url(#${prefix}${x.material})" stroke="#36362d" stroke-opacity=".25" stroke-width=".5"/>`).join('')}
  <path d="${silhouette(diffus.points,sx,sy,cx,bottom)}" fill="url(#${prefix}diffuser)" opacity=".92"/>${lines}${title}</svg>`;
}
