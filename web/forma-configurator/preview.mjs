import {normalize, WOODS, FRAMES, HEIGHT} from './config.mjs';

// A genuine current orthographic design sketch for WebGL-off and before activation.
// The front and top views share the same world dimensions. Dashed modules lie under
// the desktop; this is deliberately not a depth-sorted or photoreal perspective.
export function makeDiagram(input) {
  const c=normalize(input), w=c.width/1000,d=c.depth/1000,h=HEIGHT/1000;
  const wood=WOODS[c.wood],metal=FRAMES[c.frame].color;
  // Same actual drawing scale for the two views, adjusted only to fit the chosen width.
  const s=Math.min(142,232/w);
  const x1=153,x2=447,floor=257,cy=196;
  const x0=x1-w*s/2, xEnd=x1+w*s/2,top=floor-h*s, planX=x2-w*s/2,planY=cy-d*s/2;
  const stroke='#555e50',thin='#727869',txt='#41473b';
  const n=v=>v.toFixed(2);
  const rect=(x,y,a,b,fill,attr='')=>`<rect x="${n(x)}" y="${n(y)}" width="${n(a)}" height="${n(b)}" rx=".7" fill="${fill}" stroke="${stroke}" stroke-width=".8" ${attr}/>`;
  const line=(x,y,a,b,attr='')=>`<path d="M${n(x)} ${n(y)}L${n(a)} ${n(b)}" fill="none" stroke="${thin}" stroke-width=".8" ${attr}/>`;
  const text=(x,y,t,anchor='middle',size=13)=>`<text x="${n(x)}" y="${n(y)}" font-family="sans-serif" font-size="${size}" fill="${txt}" text-anchor="${anchor}">${t}</text>`;
  const bodies=[];
  for(const sign of [-1,1]){
    const x=x1+sign*(w/2-.105)*s;
    const legWidth=(c.base==='portal'?.048:.075)*s;
    bodies.push(rect(x-legWidth/2,top+.035*s,legWidth,(h-.044)*s,metal));
    const footWidth=(c.base==='portal'?.054:.066)*s;
    bodies.push(rect(x-footWidth/2,floor-.008*s,footWidth,.008*s,'#363a33'));
  }
  bodies.push(rect(x0,top,w*s,.030*s,wood.color));
  if(c.modules.includes('riser')){
    const y=top-.100*s;
    for(const sign of [-1,1])bodies.push(rect(x1+sign*.307*s-.0165*s,y+.011*s,.033*s,.087*s,metal));
    bodies.push(rect(x1-.38*s,y-.011*s,.760*s,.022*s,wood.color));
  }
  if(c.modules.includes('tray'))bodies.push(rect(x1-Math.min(.91,w-.32)*s/2,top+.079*s,Math.min(.91,w-.32)*s,.056*s,metal,'stroke-dasharray="3 2" opacity=".65"'));
  if(c.modules.includes('drawer'))bodies.push(rect(x1+w*.225*s-.16*s,top+.0545*s,.32*s,.073*s,metal));
  // Plan: surface and visible riser, dashed underside locations.
  bodies.push(rect(planX,planY,w*s,d*s,wood.color));
  if(c.modules.includes('tray')){
    const tw=Math.min(.91,w-.32);
    bodies.push(rect(x2-tw*s/2,cy-d*.31*s-.058*s,tw*s,.116*s,'none','stroke-dasharray="4 3"'));
  }
  if(c.modules.includes('drawer'))bodies.push(rect(x2+w*.225*s-.16*s,cy+d*.16*s-.13*s,.320*s,.260*s,'none','stroke-dasharray="4 3"'));
  if(c.modules.includes('riser'))bodies.push(rect(x2-.38*s,cy+(-d/2+.172-.115)*s,.760*s,.230*s,wood.edge));
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 470" preserveAspectRatio="xMidYMid meet" role="img" aria-label="Размерная схема: ${c.width} на ${c.depth} миллиметров, высота ${HEIGHT} миллиметров, ${wood.label}">
  <defs><pattern id="grid" width="23" height="23" patternUnits="userSpaceOnUse"><path d="M23 0H0V23" fill="none" stroke="#969a8b" stroke-width=".35" opacity=".22"/></pattern></defs>
  <rect x="0" y="0" width="600" height="470" fill="url(#grid)"/>
  ${text(153,101,'ВИД СПЕРЕДИ', 'middle',15)}${text(447,101,'ВИД СВЕРХУ','middle',15)}
  ${line(300,106,300,297,'stroke-dasharray="3 5" opacity=".5"')}
  ${bodies.join('')}
  ${line(31,floor,278,floor)}
  ${line(x0,floor+18,xEnd,floor+18)}
  ${line(x0,floor+12,x0,floor+24)}${line(xEnd,floor+12,xEnd,floor+24)}
  ${text(x1,floor+37,`${c.width} мм`,'middle',15)}
  ${line(planX,planY+d*s+15,planX+w*s,planY+d*s+15)}
  ${line(planX,planY+d*s+9,planX,planY+d*s+21)}${line(planX+w*s,planY+d*s+9,planX+w*s,planY+d*s+21)}
  ${text(x2,planY+d*s+35,`${c.width} × ${c.depth} мм`,'middle',15)}
  ${text(153,319,'Высота стола: 740 мм','middle',12)}
  ${text(447,319,'Пунктир — под столешницей','middle',12)}
  <text x="300" y="359" font-family="sans-serif" font-size="12" letter-spacing="2" text-anchor="middle" fill="#70766a">АКТУАЛЬНАЯ СХЕМА</text>
  </svg>`;
}
