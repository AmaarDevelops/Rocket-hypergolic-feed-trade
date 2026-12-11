"""Embed meshes.json into a self-contained three.js viewer (cad/viewer.html). Run in results/ after build_cad.py."""
import json, os
OUT = os.environ.get("CAD_OUT", "../cad")
meshes = json.load(open(f"{OUT}/meshes.json"))
def pack(items):  # flatten to compact arrays; round for size
    return [dict(n=i["name"], c=i["color"], p=[round(x, 3) for v in i["v"] for x in v], i=[x for t in i["t"] for x in t]) for i in items]
data = json.dumps({k: pack(v) for k, v in meshes.items()}, separators=(",", ":"))
html = """<!doctype html><html lang="en"><head><meta charset="utf-8"><title>R/R vs R/B tank geometry (schematic)</title>
<meta name="claude:search" content="Interactive 3D viewer comparing two conceptual pressure-fed rocket tank stacks: regulated (R/R) and blowdown (R/B) Stage 2. Drag to rotate, scroll to zoom. Also has a Stage-2 propellant/ullage cutaway. Schematic geometry only.">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<style>
:root{--bg:#f4f5f7;--fg:#1c1f24;--panel:#ffffffcc;--bd:#c9ced6}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]){--bg:#15181d;--fg:#e6e8eb;--panel:#1f242bcc;--bd:#3a4250}}
:root{box-sizing:border-box;padding-top:env(safe-area-inset-top,0px);padding-bottom:env(safe-area-inset-bottom,0px)}
html,body{height:100%;margin:0;background:var(--bg);color:var(--fg);font:14px system-ui,sans-serif}
#c{position:fixed;inset:0;width:100%;height:100%;touch-action:none}
.panel{position:fixed;left:10px;top:calc(10px + env(safe-area-inset-top,0px));background:var(--panel);border:1px solid var(--bd);border-radius:8px;padding:10px;max-width:min(340px,calc(100% - 20px))}
button{margin:2px;padding:6px 10px;border:1px solid var(--bd);background:transparent;color:var(--fg);border-radius:6px;cursor:pointer}
button.on{background:var(--fg);color:var(--bg)} .sw{display:inline-block;width:10px;height:10px;border-radius:2px;margin:0 4px 0 8px}
small{display:block;margin-top:6px;opacity:.8;line-height:1.35}
</style></head><body><canvas id="c"></canvas>
<div class="panel"><b>R/R vs R/B tank stacks</b><br>
<button id="b0" class="on">Side by side</button><button id="b1">Stage-2 cutaway</button>
<div id="leg"></div><small id="note"></small></div>
<script src="https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js"></script>
<script>
const DATA=__DATA__;
const NOTES={side_by_side:"Left: regulated Stage 2 (11.6 t vehicle). Right: blowdown n=1.30 (13.1 t). Bottom-to-top: S1 ox, S1 fuel, S1 He bottle, S2 ox, S2 fuel. Schematic: gaps, engines, skirts, interstage length not modeled. Drag = rotate, scroll = zoom.",
cutaway:"Half-section of Stage-2 tanks. Orange = propellant, blue = ullage gas. Left: blowdown (ullage 116% of propellant volume). Right: regulated (5%)."};
const cv=document.getElementById('c');const R=new THREE.WebGLRenderer({canvas:cv,antialias:true});
const S=new THREE.Scene();const cam=new THREE.PerspectiveCamera(35,1,0.05,200);
S.add(new THREE.HemisphereLight(0xffffff,0x556070,0.9));const dl=new THREE.DirectionalLight(0xffffff,0.8);dl.position.set(3,-4,6);S.add(dl);
let grp=null,az=-0.9,el=0.18,dist=24,tgt=new THREE.Vector3();
function bg(){return getComputedStyle(document.documentElement).getPropertyValue('--bg').trim()}
function load(key){
 if(grp)S.remove(grp);grp=new THREE.Group();const box=new THREE.Box3();
 for(const m of DATA[key]){const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute(m.p,3));g.setIndex(m.i);g.computeVertexNormals();
  const mat=new THREE.MeshStandardMaterial({color:new THREE.Color(m.c[0],m.c[1],m.c[2]),roughness:.55,metalness:.1,side:THREE.DoubleSide});
  const me=new THREE.Mesh(g,mat);grp.add(me);box.expandByObject(me);}
 // Z-up data -> Y-up scene
 grp.rotation.x=-Math.PI/2;S.add(grp);grp.updateMatrixWorld(true);const b=new THREE.Box3().setFromObject(grp);
 b.getCenter(tgt);const sz=b.getSize(new THREE.Vector3());dist=Math.max(sz.y,sz.x*1.6)*1.7;
 document.getElementById('note').textContent=NOTES[key];
 const cols={side_by_side:[['Tanks S1','#a6adb8'],['Tanks S2','#7390bf'],['He bottle','#40b359']],cutaway:[['Propellant','#f28c26'],['Ullage','#99d9f2']]}[key];
 document.getElementById('leg').innerHTML=cols.map(c=>'<span class=sw style="background:'+c[1]+'"></span>'+c[0]).join('');
 b0.classList.toggle('on',key=='side_by_side');b1.classList.toggle('on',key=='cutaway');
 if(key=='cutaway'){az=Math.PI;el=0.05}else{az=-0.9;el=0.18}}
function size(){const w=innerWidth,h=innerHeight;R.setPixelRatio(Math.min(devicePixelRatio,2));R.setSize(w,h,false);cam.aspect=w/h;cam.updateProjectionMatrix()}
function frame(){S.background=new THREE.Color(bg());
 cam.position.set(tgt.x+dist*Math.sin(az)*Math.cos(el),tgt.y+dist*Math.sin(el),tgt.z+dist*Math.cos(az)*Math.cos(el));cam.lookAt(tgt);R.render(S,cam);requestAnimationFrame(frame)}
let drag=null;cv.addEventListener('pointerdown',e=>{drag=[e.clientX,e.clientY];cv.setPointerCapture(e.pointerId)});
cv.addEventListener('pointerup',()=>drag=null);
cv.addEventListener('pointermove',e=>{if(!drag)return;az-=(e.clientX-drag[0])*.008;el=Math.max(-1.4,Math.min(1.4,el+(e.clientY-drag[1])*.008));drag=[e.clientX,e.clientY]});
cv.addEventListener('wheel',e=>{e.preventDefault();dist*=Math.exp(e.deltaY*.001)},{passive:false});
const b0=document.getElementById('b0'),b1=document.getElementById('b1');
b0.onclick=()=>load('side_by_side');b1.onclick=()=>load('cutaway');
addEventListener('resize',size);size();load('side_by_side');frame();
</script></body></html>""".replace("__DATA__", data)
open(f"{OUT}/viewer.html", "w").write(html); print("viewer.html", round(len(html) / 1e6, 2), "MB")
