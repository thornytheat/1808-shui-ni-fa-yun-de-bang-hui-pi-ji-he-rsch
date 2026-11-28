const categories=['scheduled','manual','waiting','monitor','held'];
const states=['已排入','人工复核','容量不足','持续观测','分区暂停'];
const colors=['#2b9480','#d47a56','#e5b352','#8a9ab6','#8d77b5'];

function context(canvas){
  const ratio=window.devicePixelRatio||1;
  const {width:w,height:h}=canvas.getBoundingClientRect();
  canvas.width=Math.max(1,Math.round(w*ratio));canvas.height=Math.max(1,Math.round(h*ratio));
  const ctx=canvas.getContext('2d');ctx.scale(ratio,ratio);
  ctx.font='11px system-ui';ctx.textBaseline='middle';
  const style=getComputedStyle(canvas);
  const theme={ink:style.getPropertyValue('--ink').trim(),line:style.getPropertyValue('--line').trim(),
    accent:style.getPropertyValue('--accent').trim(),paper:style.getPropertyValue('--paper').trim()};
  function line(x,y,x2,y2,paint=theme.line,width=1){
    ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(x2,y2);ctx.strokeStyle=paint;ctx.lineWidth=width;ctx.stroke();
  }
  function label(text,x,y,paint=theme.ink){ctx.fillStyle=paint;ctx.fillText(text,x,y);}
  function rect(x,y,width,height,fill){ctx.fillStyle=fill;ctx.fillRect(x,y,width,height);}
  function dot(x,y,r=3,fill=theme.accent){ctx.beginPath();ctx.arc(x,y,r,0,Math.PI*2);ctx.fillStyle=fill;ctx.fill();}
  function border(x,y,width,height,paint=theme.line){ctx.strokeStyle=paint;ctx.lineWidth=1;ctx.strokeRect(x,y,width,height);}
  return {ctx,w,h,theme,line,label,rect,dot,border};
}
function classColor(item){return colors[categories.indexOf(item.state)];}
const short=(number)=>number.toLocaleString('zh-CN',{maximumFractionDigits:1});
const maximum=(rows,field)=>Math.max(1,...rows.map(item=>item[field]));

function control(g,rows,areas){
  const {w,h,label,line,rect,theme}=g;
  const ceiling=maximum(rows,'request');
  for(let i=0;i<5;i++){const x=87+(w-102)*i/4;line(x,18,x,h-14);label(short(ceiling*i/4),x,10);}
  areas.forEach((area,i)=>{
    const baseline=42+i*(h-52)/3;label(area,5,baseline);
    rows.filter(row=>row.area===area).slice(0,10).forEach((row,j)=>{
      const x=88+row.request/ceiling*(w-105),y=baseline-16+4*j;
      line(88,y,x,y,classColor(row),2);rect(x,y-2,4,4,theme.accent);
    });
  });
}
function versus(g,rows,areas){
  const {w,h,label,line,rect,theme}=g; const center=w*.53;
  label('需巡检分钟',center-77,13);label('已预留',center+16,13);line(center,27,center,h-9);
  const max=Math.max(1,...areas.map(area=>rows.filter(row=>row.area===area).reduce((a,b)=>a+b.request,0)));
  areas.forEach((area,index)=>{
    const local=rows.filter(row=>row.area===area);
    const need=local.reduce((acc,row)=>acc+row.request,0),assigned=local.reduce((acc,row)=>acc+row.units,0);
    const y=44+index*(h-32)/3;const size=(w*.37)/max;
    rect(center-need*size,y-10,need*size,18,theme.line);rect(center,y-10,assigned*size,18,theme.accent);
    label(area,3,y+16);label(`${need} / ${assigned}`,center+8,y+16);
  });
}
function folio(g,rows,areas){
  const {w,h,label,line,dot,theme}=g;const top=maximum(rows,'prediction');
  for(let i=0;i<6;i++){const x=20+i*(w-38)/5;line(x,25,x,h-24);label(short(top*i/5),x,15);}
  areas.forEach((area,i)=>{
    const y=53+i*(h-60)/3; label(area,2,y-15);line(20,y,w-16,y,theme.ink);
    rows.filter(item=>item.area===area).forEach(row=>dot(20+row.prediction/top*(w-38),y,3.2,classColor(row)));
  });
}
function quadrants(g,rows){
  const {w,h,label,line,dot,theme,rect}=g;const max=maximum(rows,'request');
  rect(18,16,(w-32)/2,(h-29)/2,theme.paper);
  line(w*.5,10,w*.5,h-20,theme.accent);line(12,h*.5,w-10,h*.5,theme.accent);
  rows.forEach(item=>dot(25+item.prediction*(w-51), h-25-item.request/max*(h-49),4,classColor(item)));
  label('较高风险 / 工时多',w*.51,13);label('较低风险 / 工时少',15,h-11);
}
function matrix(g,rows){
  const {w,h,label,rect,border,theme}=g;const start=62;const step=(w-start-8)/8;const depth=(h-30)/4;
  const values=Array.from({length:4},()=>Array.from({length:8},()=>0));
  for(const row of rows){const [x,y]=row.signals.map(field=>field.position);values[Math.min(3,Math.max(0,Math.floor(y*4)))][Math.min(7,Math.max(0,Math.floor(x*8)))]+=1;}
  values.forEach((line,i)=>line.forEach((count,j)=>{
    const x=start+j*step,y=5+i*depth;rect(x+1,y+1,step-2,depth-2,count?theme.line:theme.paper);border(x,y,step,depth);
    if(count)label(String(count),x+step*.45,y+depth/2);
    if(j===0)label('安时 '+(i+1),4,y+depth/2);
    if(i===3)label('面积 '+(j+1),x+2,y+depth+9);
  }));
}
function funnel(g,rows){
  const {w,h,label,line,rect,theme}=g;
  const stages=[['待办',rows.length],['通过证据',rows.filter(row=>row.state!=='manual').length],
    ['符合阈值',rows.filter(row=>['scheduled','waiting'].includes(row.state)).length],['已排入',rows.filter(row=>row.state==='scheduled').length]];
  stages.forEach(([name,n],i)=>{
    const y=11+i*(h-13)/4;const width=Math.max(3,n/Math.max(1,rows.length)*(w-132));
    line(100,y+25,w-9,y+25);rect(101,y,width,24,i===3?theme.accent:theme.line);
    label(name,4,y+12);label(String(n),Math.min(w-20,109+width),y+12);
  });
}
function consolePlot(g,rows,areas){
  const {w,h,line,label,dot,theme,ctx}=g;const x=Math.max(70,w*.25);
  ctx.font='11px ui-monospace, monospace';label('处置清单',7,h/2);line(x-5,h/2,x,h/2,theme.accent,2);line(x,25,x,h-19,theme.accent,2);
  areas.forEach((area,i)=>{const y=29+i*(h-39)/3;line(x,y,x+16,y);label(area,x+19,y,theme.accent);
    rows.filter(item=>item.area===area).slice(0,10).forEach((row,j)=>dot(x+20+j*(w-x-38)/10,y+15,3.8,classColor(row)));});
}
function register(g,rows,areas){
  const {w,h,line,label,rect,theme}=g;
  areas.forEach((name,i)=>{
    const y=28+i*(h-21)/3;const group=rows.filter(item=>item.area===name);label(name,4,y-13);
    line(4,y+18,w-5,y+18,theme.line);let start=4;
    for (const state of categories){const count=group.filter(item=>item.state===state).length;const width=count/Math.max(group.length,1)*(w-74);
      rect(start,y-4,Math.max(0,width-1),16,colors[categories.indexOf(state)]);start+=width;}
    label(`${group.length} 单`,w-54,y+4);
  });
}
function receipt(g,rows,areas){
  const {w,h,label,border,rect,theme}=g;const space=(w-16)/areas.length;
  areas.forEach((name,i)=>{
    const x=5+i*space;const group=rows.filter(row=>row.area===name);const checked=group.filter(row=>row.state==='scheduled').length;
    border(x,19,Math.max(5,space-7),h-35);label(name,x+6,34);label(`返拣 ${checked} 笔`,x+6,54,theme.accent);
    for(let r=0;r<Math.min(24,group.length);r++)rect(x+7+(r%6)*Math.max(4,(space-20)/7),78+Math.floor(r/6)*18,5,11,classColor(group[r]));
    label(`全量 ${group.length}`,x+6,h-28);
  });
}
function tracks(g,rows,areas){
  const {w,h,label,line,rect,dot,theme}=g;const ceiling=maximum(rows,'deadline');
  for(let tick=0;tick<7;tick++){const x=88+(w-112)*tick/6;line(x,24,x,h-10);label(short(ceiling*tick/6)+' 分',x,14);}
  areas.forEach((name,i)=>{
    const y=49+i*(h-55)/3;label(name,5,y);line(88,y,w-18,y,theme.ink);
    rows.filter(row=>row.area===name).slice(0,9).forEach((row,j)=>{
      const right=90+(w-112)*row.deadline/ceiling;const left=Math.max(88,right-(w-112)*row.request/ceiling);
      rect(left,y+6+j*3,right-left,2,classColor(row));dot(right,y+6+j*3,2.3,theme.accent);
    });
  });
}
function heat(g,rows,areas){
  const {w,h,label,rect,border,theme}=g;const x0=74;const sw=(w-x0-7)/5;const sh=(h-37)/3;
  states.forEach((name,i)=>label(name,x0+sw*i+3,12));
  areas.forEach((area,i)=>{
    const y=31+i*sh;label(area,3,y+sh*.5);
    categories.forEach((state,j)=>{
      const x=x0+sw*j;const hits=rows.filter(item=>item.area===area&&item.state===state).length;
      border(x,y,sw-3,sh-4);rect(x+2,y+sh-7-Math.min(sh-10,hits*7),Math.max(1,sw-7),Math.min(sh-11,hits*7),colors[j]);
      label(hits,x+sw*.43,y+14,theme.ink);
    });
  });
}
function canvasPlot(g,rows,areas){
  const {w,h,label,line,dot,border,theme}=g;const left=56;
  areas.forEach((area,i)=>{
    const y=14+i*(h-23)/3;const height=(h-26)/3;
    border(left,y,w-left-9,height-5);label(area,3,y+17);
    const local=rows.filter(row=>row.area===area);const max=maximum(local,'request');
    local.slice(0,12).forEach((item,j)=>{
      const x=left+10+(w-left-30)*j/11;const beam=y+7+(height-28)*(1-item.request/max);
      line(x,y+4,x,beam,theme.line);dot(x,beam,4,classColor(item));line(x-4,beam+6,x+4,beam+6,theme.accent,2);
    });
  });
}
function risk(g,rows){
  const {w,h,label,line,dot,theme}=g;
  const values=[...rows].sort((a,b)=>a.prediction-b.prediction);const floor=h-21;
  for(let i=0;i<5;i++){const y=floor-i*(h-34)/4;line(33,y,w-9,y);label(i*25+'%',0,y);}
  let last=[34,floor];
  values.forEach((row,j)=>{
    const x=35+(w-48)*(j+.5)/Math.max(1,rows.length),y=floor-row.prediction*(h-34);
    line(last[0],last[1],x,last[1],theme.accent,1.7);line(x,last[1],x,y,theme.accent,1.7);dot(x,y,2.1,classColor(row));last=[x,y];
  });
}
function editorial(g,rows,areas){
  const {w,h,label,line,dot,theme}=g;const high=maximum(rows,'prediction');
  for(let i=1;i<=5;i++){const x=65+(w-89)*i/5;line(x,24,x,h-7);label(short(high*i/5),x-8,12);}
  areas.forEach((name,i)=>{
    const y=36+i*(h-29)/3;label(name,2,y+13);
    rows.filter(row=>row.area===name).slice(0,10).forEach((row,j)=>{
      const x=64+(w-89)*row.prediction/high;line(64,y+4*j,x,y+4*j,classColor(row),1.1);dot(x,y+4*j,2.7,theme.accent);
    });
  });
}
function dispatch(g,rows,areas){
  const {w,h,label,rect,border,theme}=g;const space=(w-12)/3;
  let max=1;const total=areas.map(area=>{const group=rows.filter(item=>item.area===area);const want=group.reduce((value,item)=>value+item.request,0);
    max=Math.max(max,want);return [group,want,group.reduce((value,item)=>value+item.units,0)];});
  total.forEach(([group,want,used],i)=>{
    const x=6+i*space;const top=45;const column=h-70;
    label(areas[i],x+6,16);label(`请求 ${want} L · 预留 ${used} L`,x+6,34);
    border(x+6,top,space-15,column);rect(x+7,top+column-(want/max)*column,space-17,want/max*column,theme.line);
    rect(x+7,top+column-(used/max)*column,space-17,used/max*column,theme.accent);
    label(`${group.length} 个车辆任务`,x+6,h-13);
  });
}
const renderers={control,versus,folio,quadrants,matrix,funnel,console:consolePlot,register,receipt,tracks,heat,canvas:canvasPlot,risk,editorial,dispatch};
export function draw(canvas,report,catalog){
  const plot=context(canvas);
  if(plot.w<10||plot.h<10)return;
  renderers[document.body.dataset.layout](plot,report.queue,catalog.areas);
}
