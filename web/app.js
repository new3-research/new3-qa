const $ = selector => document.querySelector(selector);
const input = $('#query'), results = $('#results');
const modes = ['全部','理论','人物','梗','折棒','原片'];
let current = '全部', serial = 0;
const prompts = [
  '文关羽和武关羽分别是谁？','唐小虎什么时候转正的？',
  '曹操的十六字兵法是什么？','哪些人物具有窃听能力？',
  '哪些场景出现过日行五百里的行军记录？','折棒什么时候第一次提出传送门理论？',
  '小沛为什么环徐州运动？','是啊，吃什么？'
];
function node(parent, tag, text='', cls='') {
  const el = document.createElement(tag);
  el.className = cls;
  el.textContent = text;
  parent.append(el);
  return el;
}
function link(parent, text, url) {
  const a = node(parent,'a',text);
  if (url.startsWith('https://')) {
    a.href = url;
    a.target = '_blank';
    a.rel = 'noopener noreferrer';
  }
}
function section(parent,title,open=false) {
  const d = node(parent,'details');
  d.open = open;
  node(d,'summary',title);
  return d;
}
function cue(parent,[ep,time,text,url,track='折棒']) {
  const row = node(parent,'div','','row');
  link(row,ep+' · '+time.split(' / ')[0].slice(0,8)+' ↗',url);
  node(row,'span',text,track==='折棒'?'blue':'white');
}
function card(item,first) {
  const a = node(results,'article');
  node(a,'div',item.kind,'tag');
  node(a,'h2',item.title);
  if (item.answer) node(a,'p',item.answer);
  if (item.original) cue(a,[...item.original,'原片']);
  if (item.example) {
    const r = node(a,'div','','row');
    link(r,item.example[0]+' ↗',item.example[2]);
    node(r,'span',item.example[1]);
  }
  if (item.quotes) {
    const d = section(a,'折棒原话 · '+item.quotes.length,first);
    item.quotes.forEach(q=>cue(d,q));
  }
  if (item.reuses?.length) {
    const d = section(a,'跨期复用线索（按字幕匹配） · '+item.reuses.length,false);
    item.reuses.forEach(q=>cue(d,q));
  }
  if (item.scenes) {
    const d = section(a,'剧情观测与原片白字 · '+item.scenes.length,first);
    for (const s of item.scenes) {
      const block = node(d,'div','','scene');
      link(block,s.ep+' · '+s.stamp.slice(0,8)+' ↗',s.video);
      link(block,s.basis+'依据 ↗',s.source);
      node(block,'p',s.note);
      if (s.white.length) {
        const white = section(block,'原片字幕 · 选段上下文');
        for (const [line,url] of s.white) link(white,line+' ↗',url);
      } else node(block,'small','本段仅有解说字幕');
    }
    const model = section(a,'Lean 模型与适用范围');
    node(model,'p',item.scope);
    link(model,item.model+' ↗',item.lean);
    node(model,'p','代表定理 '+item.proof);
    link(model,'观测登记表 ↗',item.registry);
  } else if (item.lean) link(a,'人物档案源码 ↗',item.lean);
}
function select(mode) {
  current = mode;
  for (const b of $('#tabs').children) b.setAttribute('aria-pressed',b.dataset.mode===mode);
  input.placeholder = ['折棒','原片'].includes(mode)?'输入连续字幕原文，按字面查找':prompts[0];
}
const ai = $('#ai'), clear = $('#clear');
let turns = [];
function resetContext() {
  turns = [];
  clear.hidden = true;
}
clear.onclick = resetContext;
ai.onchange = () => {
  resetContext();
  if (ai.checked) select('全部');
  $('#ai-note').textContent = ai.checked ? '提交时发送问题、最近三次提问和检索片段给配置的模型。' : '默认本地检索';
};
function aiCard(data) {
  if (data.notice) node(results,'p',data.notice);
  if (!data.claims) return;
  const a = node(results,'article');
  node(a,'div','AI 回答 · 点击引用核对原文','tag');
  for (const claim of data.claims) {
    node(a,'p',claim.text);
    for (const ref of claim.citations) {
      const d = section(a,ref.id+' · '+ref.label);
      node(d,'p',ref.text);
      link(d,'查看来源 ↗',ref.url);
    }
  }
  node(results,'h2','检索材料');
}
function go(q,mode,useAI=false) {
  if(useAI) {
    show(q);
    return;
  }
  resetContext();
  history.pushState(null,'',q?'/?'+new URLSearchParams({q,mode}):'/');
  show();
}
async function show(aiQuestion=null) {
  const id = ++serial, params = new URLSearchParams(location.search);
  input.value = aiQuestion||params.get('q')||'';
  select(modes.includes(params.get('mode'))?params.get('mode'):'全部');
  if(aiQuestion) select('全部');
  const q = input.value.trim();
  document.body.classList.toggle('compact',Boolean(q));
  $('#home').hidden = Boolean(q);
  results.replaceChildren();
  if (!q) return;
  results.textContent = aiQuestion ? '正在检索并核对引用…' : '正在检索…';
  try {
    const res = aiQuestion ? await fetch('/api/ask',{
      method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({question:q,history:turns})
    }) : await fetch('/api/search?'+new URLSearchParams({q, mode:current}));
    if (!res.ok) throw Error();
    const data = await res.json();
    if(id!==serial) return;
    results.replaceChildren();
    node(results,'button','← 返回常问').onclick=()=>go('','全部');
    if (aiQuestion) {
      aiCard(data);
      if (data.engine==='ai' && ai.checked) {
        turns = turns.concat(q).slice(-3);
        clear.hidden = false;
      }
    }
    if (!data.hits.length && !data.results.length) {
      node(results,'p','当前范围未找到匹配证据。可缩短关键词，或切换到蓝字、白字检索原文。');
    }
    if (data.results.length) card(data.results[0],true);
    if (data.hits.length) {
      const a=node(results,'article');
      node(a,'h2',data.count===undefined?'相关字幕':'命中 '+data.count+' 行 · 展示前 '+data.hits.length+' 行');
      data.hits.forEach(h=>cue(a,h));
    }
    if(data.results.length>1) node(results,'h2','其他相关条目');
    data.results.slice(1).forEach(item=>card(item,false));
  } catch {
    if(id===serial) results.textContent='检索失败，请检查本地服务或缩短问题。';
  }
}
for (const mode of modes) {
  const b=node($('#tabs'),'button',({折棒:'蓝字',原片:'白字'})[mode]||mode);
  b.type='button';
  b.dataset.mode=mode;
  b.onclick=()=>{if(ai.checked) ai.click();select(mode); if(input.value.trim()) go(input.value.trim(),mode); else input.focus()};
}
prompts.forEach((q,i)=>{
  const b=node($('#examples'),'button');
  node(b,'span','0'+(i+1));
  b.append(q);
  b.onclick=()=>go(q,'全部',ai.checked);
});
$('form').onsubmit=e=>{e.preventDefault();if(input.value.trim())go(input.value.trim(),current,ai.checked)};
window.onpopstate=()=>{resetContext();show()};
show();
fetch('/api/stats').then(r=>r.json()).then(s=>{
  ai.disabled=!s.ai;
  if (!s.ai) $('#ai-note').textContent='当前为本地检索，配置 .env 后可开启 AI。';
  for(const t of [s.episodes+' 期',s.cues.toLocaleString()+' 行字幕',s.理论+' 条理论',s.scenes+' 场观测',s.人物+' 个人物',s.梗+' 条梗']) node($('#stats'),'span',t);
});
