// Exports the actual default browser assembly to OBJ + material metadata.
// Usage from repository folder: node export-poster.mjs /tmp/forma-poster
import fs from 'node:fs';
import path from 'node:path';
import * as THREE from '../../assets/vendor/three/build/three.module.js';
import {createDesk,disposeDesk} from './desk-model.mjs';
import {createDefault} from './config.mjs';
const out=path.resolve(process.argv[2]||'poster-build');
fs.mkdirSync(out,{recursive:true});
const model=createDesk(createDefault());
model.updateMatrixWorld(true);
const mats=new Map(),entries=[];
const obj=['# FORMA System 01 — exact default browser assembly'];
let offset=1,meshCount=0,triangles=0;
function matId(mat){
  if(mats.has(mat))return mats.get(mat);
  const id='MAT_'+mats.size;mats.set(mat,id);
  entries.push({name:id,color:[mat.color.r,mat.color.g,mat.color.b],roughness:mat.roughness,metalness:mat.metalness,useGrain:mats.size<=2});
  return id;
}
model.traverse(mesh=>{
  if(!mesh.isMesh)return;
  // Three world (x,y,z) -> Blender world (x,-z,y), proper rigid rotation.
  obj.push('o '+String(mesh.name).replace(/[^a-zA-Z0-9_]/g,'_')+'_'+meshCount++);
  const g=mesh.geometry,pos=g.getAttribute('position'),normal=g.getAttribute('normal'),uv=g.getAttribute('uv');
  const normalMatrix=new THREE.Matrix3().getNormalMatrix(mesh.matrixWorld);
  const posV=new THREE.Vector3(),normV=new THREE.Vector3();
  for(let i=0;i<pos.count;i++){
    posV.fromBufferAttribute(pos,i).applyMatrix4(mesh.matrixWorld);
    normV.fromBufferAttribute(normal,i).applyNormalMatrix(normalMatrix).normalize();
    obj.push(`v ${posV.x.toFixed(8)} ${(-posV.z).toFixed(8)} ${posV.y.toFixed(8)}`);
    obj.push(`vt ${uv?.getX(i)||0} ${uv?.getY(i)||0}`);
    obj.push(`vn ${normV.x.toFixed(8)} ${(-normV.z).toFixed(8)} ${normV.y.toFixed(8)}`);
  }
  const faceCount=g.index?.count||pos.count;
  const matList=Array.isArray(mesh.material)?mesh.material:[mesh.material];
  // Assign IDs by traversal to ensure the first two are the tabletop edge and top.
  for(const mat of matList)matId(mat);
  let groupMat=null;
  for(let i=0;i<faceCount;i+=3){
    const materialIndex=(g.groups.find(s=>i>=s.start&&i<s.start+s.count)?.materialIndex||0);
    const mid=matId(matList[materialIndex]||matList[0]);
    if(mid!==groupMat){obj.push('usemtl '+mid);groupMat=mid;}
    const v=j=>offset+(g.index?g.index.getX(j):j);
    obj.push('f '+[v(i),v(i+1),v(i+2)].map(idx=>`${idx}/${idx}/${idx}`).join(' '));
    triangles++;
  }
  offset+=pos.count;
});
obj.splice(1,0,'mtllib forma.mtl');
const mtl=entries.map(m=>`newmtl ${m.name}\nKd ${m.color.join(' ')}\nKs .2 .2 .2\nNs 150\nd 1\nillum 2\n`).join('\n');
fs.writeFileSync(path.join(out,'forma.obj'),obj.join('\n')+'\n');
fs.writeFileSync(path.join(out,'forma.mtl'),mtl);
fs.writeFileSync(path.join(out,'materials.json'),JSON.stringify({entries,meshCount,triangles,dimensions:model.userData.dimensions},null,2));
console.log(JSON.stringify({meshCount,triangles,dimensions:model.userData.dimensions},null,2));
disposeDesk(model);
