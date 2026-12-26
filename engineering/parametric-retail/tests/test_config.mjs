import assert from 'node:assert/strict';
import {validateConfig,deckHeights,envelope,maxSlot,readSlots,numbersOkay} from '../config.mjs';
let n=0;
const good={name:'tessera-custom',frame_width_mm:777,frame_depth_mm:413,height_mm:1298,pitch_mm:72,shelf_slots:[1,5,10],finish:'pearl'};
function check(name,fn){fn();n++;console.log('PASS',name);}
check('valid',()=>assert.equal(validateConfig(good),null));
check('envelope',()=>assert.deepEqual(envelope(good),[851,523,1298]));
check('shelf heights',()=>assert.deepEqual(deckHeights(good),[362,650,1010]));
check('last slot',()=>assert.equal(maxSlot(good),12));
check('parse valid',()=>assert.deepEqual(readSlots('1, 5, 10'),[1,5,10]));
check('parse invalid decimals',()=>assert.deepEqual(readSlots('1, 2.5'),[]));
check('parse invalid text',()=>assert.deepEqual(readSlots('foo, 5'),[]));
for(const [k,v] of [['name','../tmp'],['frame_width_mm',345],['frame_depth_mm',900],['height_mm',800],['height_mm',NaN],['pitch_mm',10],['shelf_slots',[2,1]],['shelf_slots',[1,1]],['shelf_slots',[-1,5]],['shelf_slots',[1,2]],['shelf_slots',[1,100]],['finish','wrong']]){
 check(k+': invalid '+v,()=>assert.ok(validateConfig({...good,[k]:v})));
}
check('numeric subset',()=>{assert.equal(numbersOkay(good),true);assert.equal(numbersOkay({...good,pitch_mm:Infinity}),false);});
check('unexpected property',()=>assert.ok(validateConfig({...good,unexpected:'x'})));
console.log(n+' tests passed');
