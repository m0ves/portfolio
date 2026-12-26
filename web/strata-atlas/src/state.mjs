import {LEVELS,levelOf,roomOf} from "./data.mjs";
const valid=id=>LEVELS.some(l=>l.id===id);
export function initialState(saved=[]){
 return {level:LEVELS[0].id,room:LEVELS[0].rooms[0].id,mode:"building",filter:"all",selection:[...new Set(Array.isArray(saved)?saved.filter(valid):[])]};
}
export function reduce(state,event){
 switch(event.type){
  case "level":if(!valid(event.id))return state;return {...state,level:event.id,room:levelOf(event.id).rooms[0].id,mode:"floor"};
  case "room":if(!levelOf(state.level).rooms.some(r=>r.id===event.id))return state;return {...state,room:event.id,mode:"floor"};
  case "mode":if(!["building","floor"].includes(event.mode))return state;return {...state,mode:event.mode};
  case "filter":if(!["all","1","2"].includes(event.filter))return state;return {...state,filter:event.filter};
  case "toggle":if(!valid(event.id))return state;return {...state,selection:state.selection.includes(event.id)?state.selection.filter(x=>x!==event.id):[...state.selection,event.id]};
  default:return state;
 }
}
export const matchingLevels=state=>LEVELS.filter(l=>state.filter==="all"||l.bedrooms===Number(state.filter));
export const selectedRoom=state=>roomOf(state.level,state.room);
export function makeBrief(state){
 return {schema:"strata-atlas/brief@1",project:"STRATA ATLAS — демонстрационный архитектурный концепт (не предложение продажи)",units:"м², схематические зоны без вычета перегородок",residences:state.selection.map(id=>{const l=levelOf(id);return {id:l.id,level:l.level,name:l.name,bedrooms:l.bedrooms,area:Number(l.area.toFixed(2)),terrace:l.terrace,aspect:l.aspect,rooms:l.rooms.map(r=>({name:r.label,area:Number(r.area.toFixed(2))}))}})};
}
