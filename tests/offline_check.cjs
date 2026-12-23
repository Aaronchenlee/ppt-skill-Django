'use strict';
// Local regression for the single-file browser fallback. Node 18+; no npm install.
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),assert=require('node:assert/strict');
const source=fs.readFileSync(path.join(__dirname,'..','assets','offline.html'),'utf8');
assert.doesNotMatch(source,/<script\s+src|fetch\(|XMLHttpRequest|localStorage|sessionStorage|indexedDB|document\.cookie/i);
const js=[...source.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(m=>m[1]).join('\n');
const nodes=Object.create(null);
const ctx={
  measureText(t){return {width:[...t].reduce((acc,ch)=>acc+(ch.charCodeAt(0)<128?.55:1),0)*Number(this.font.match(/(\d+)px/)[1])}},
  createLinearGradient(){return {addColorStop(){}}},
  fillRect(){},fillText(){},ellipse(){},beginPath(){},moveTo(){},lineTo(){},bezierCurveTo(){},quadraticCurveTo(){},closePath(){},stroke(){},fill(){},clearRect(){}
};
const document={getElementById(id){return nodes[id]??=({value:'',getContext:()=>ctx})}};
const env=vm.createContext({document,TextEncoder,Blob});
const core=vm.runInContext(js+'\n;({compose,sample,contours,paint,slide,deck,pages})',env,{timeout:10000});
assert.equal(core.pages.length,core.sample.pages.length,nodes.status.textContent);
const seed=core.sample.pages[0];
const keys=Object.keys(core.contours);
assert.equal(keys.length,12);
const check=(p,profile='ict')=>{
  const page=core.compose(p,profile,1);
  core.paint(page);
  const xml=core.slide(page);
  assert.doesNotMatch(xml,/undefined|NaN|Infinity|<p:pic>|<a:blip/);
  for(const g of page.groups)for(const i of g.items){
    assert(i.x>=0&&i.y>=0&&i.w>0&&i.h>0&&i.x+i.w<=1920.01&&i.y+i.h<=1080.01,g.name+' bounds');
  }
  return {page,xml};
};
const inputs=[];
for(const [i,relation] of ['中心构成','共同支撑','范围展开','双向交换'].entries()){
  for(const profile of ['ict','strategy','bnc','stage']){
    const items=seed.items.slice(0,i===3?2:3).map((o,j)=>({...o,icon:keys[(3*i+j)%keys.length]}));
    const {xml,page}=check({...seed,relation,items,keep:[items[0].title]},profile);
    assert.match(xml,/<a:gradFill/);
    assert.match(xml,/<a:custGeom>/);
    assert.match(xml,/<a:ln w=/);
    assert.match(xml,/<a:cubicBezTo>|<a:quadBezTo>/);
    inputs.push(page);
  }
}
for(const key of keys)check({...seed,items:seed.items.map(o=>({...o,icon:key}))});
for(const o of core.sample.pages)check(o);
const existing=JSON.parse(fs.readFileSync(path.join(__dirname,'..','assets','example.json'),'utf8'));
for(const o of existing.pages)check(o);
const shared=JSON.parse(fs.readFileSync(path.join(__dirname,'..','assets','framework.json'),'utf8'));
for(const o of shared.pages){
  const {xml}=check(o,shared.profile);
  assert.ok(xml.includes(o.center));
  for(const i of o.items)assert.ok(xml.includes(i.title));
}
assert.throws(()=>check({...seed,relation:'双向交换'}),/恰有两个/);
assert.throws(()=>check({...seed,items:seed.items.map(o=>({...o,icon:'constructor'}))}),/无法识别图标/);
assert.throws(()=>check({...seed,keep:[seed.title]}),/正文缺少/);
assert.throws(()=>check({...seed,center:'保留核验依据'.repeat(50)}),/超出可用空间/);
assert.throws(()=>check({...seed,draw:[['group','no']]}),/自定义绘图/);
assert.match(check({...seed,center:'<A&B>'}).xml,/&lt;A&amp;B&gt;/);
const sample=core.sample.pages[1];
const plain=check({...sample,kind:'auto',relation:'权责',note:''});
assert(!plain.page.groups.some(g=>g.items.some(i=>!i.str&&!i.fill)),'默认权责不使用表格');
const zip=core.deck(inputs);
assert(zip.size>50000);
zip.arrayBuffer().then(raw=>{
  const bytes=Buffer.from(raw);
  assert.equal(bytes.readUInt32LE(0),0x04034b50);
  assert.equal(bytes.readUInt32LE(bytes.length-22),0x06054b50);
  assert(bytes.includes('ppt/slides/slide16.xml'));
  console.log('Offline preview, four framework relations, four palettes, twelve vector icons and PPTX package passed');
});

// Pure semantic input must preserve graph, evidence, units and source locations.
const hub=core.sample.pages.find(p=>p.kind==='brief');
assert.ok(hub);
const brief={
 ...hub, heading:'从单独受理转向共用工单',keep:['调度中心','40分钟','按时交付'],
 sources:[['演练','公开样例', [1,'4–6']],{use:'演练',id:'案例说明',pages:9}]
};
const generated=[];
for(const profile of ['ict','strategy','bnc','stage']){
 const {page,xml}=check(brief,profile);
 for(const term of ['中心环','双侧展开','前后变化','共用承载面','演练 公开样例(1、4–6)、案例说明(9)','调度中心','40分钟','仅为单次演练结果']){
   assert.ok(xml.includes(term),term);
 }
 assert.match(xml,/<a:pPr algn="r"/);
 assert.match(xml,/<a:pPr algn="ctr"/);
 assert.match(xml,/<a:pPr algn="l"/);
 assert.match(xml,/<a:gradFill/);
 assert.match(xml,/<a:custGeom>/);
 generated.push(page);
}
for(let n=1;n<=6;n++){
 const items=Array.from({length:n},(_,i)=>({subject:'试验组'+(i+1),action:'检查质量',art:i%2?'agent':'team'}));
 const {page,xml}=check({kind:'brief',title:'核验分工',center:'批次合格',items});
 assert.ok(xml.includes('试验组'+n+'检查质量'));
 assert.equal(page.groups.filter(g=>g.name.startsWith('主体 ·')).length,n);
 assert.ok(!xml.includes('前后变化'));
 generated.push(page);
}
assert.ok(core.deck(generated).size>50000);
const simple={kind:'brief',title:'确认方案',center:'决策依据',items:['质量','成本']};
for(const art of 'team person agent target platform data process shield finance product network building'.split(' ')){
 check({...simple,items:[{title:'处理方',art},'决策人']});
}
check({...simple,stats:[{value:'90%',label:'交付达成率'}],constraint:'质量由主管签字',
  case:{title:'样本',metric:['试验周期','5周']},foundation:['联合评审','确认范围']});
for(const [change,reason] of [
 [{mode:'branch'},/Python/],[{mode:'unknown'},/Python/],
 [{example:{}},/字段/],[{kind:'framework'},/复合区域/],
 [{items:[{title:'团队',icon:'access',art:'team'}]},/只选一种/],
 [{items:[{title:'团队',art:'unknown'}]},/插图/],
 [{case:{title:'观察到的变化',before:'旧版'}},/成对/],
 [{case:{title:'变化',before:'相同',after:'相同'}},/相同/],
 [{keep:['不能遗漏的限定']},/正文缺少/],
 [{foot:'来源页码见正文旁标注'},/来源/],
 [{sources:[['演练','样例','9–3']]},/页码/],
 [{sources:[['演练','样例','待补']]},/页码/],
 [{sources:[['演练','样例','1'],['演练','样例',1]]},/来源重复/],
 [{foundation:[{title:'公共条件',detail:'长期约束'.repeat(90)}]},/超出可用空间/]
])assert.throws(()=>check({...brief,...change}),reason);
console.log('Offline semantic hub, optional evidence, varied subjects, source checks and unsupported-input guards passed');
const semanticExample=JSON.parse(fs.readFileSync(path.join(__dirname,'..','assets','brief.json'),'utf8'));
for(const page of semanticExample.pages){
 const {xml}=check(page,semanticExample.profile);
 assert.ok(xml.includes('中心环'));
 assert.ok(xml.includes('共用承载面'));
}
