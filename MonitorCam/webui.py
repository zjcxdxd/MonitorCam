"""局域网后台 WebUI：单个自包含 HTML 页面（无外部依赖）。"""

PAGE = """<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>MonitorCam 远程后台</title>
<style>
:root{
  --bg:#0e1320; --card:#171e2e; --card2:#1b2436; --border:#26334a;
  --text:#e7ecf6; --muted:#8a94a6; --accent:#3d7bfd; --green:#22c55e;
  --red:#ff3b30; --blue:#2f80ed; --radius:14px;
}
*{box-sizing:border-box; -webkit-tap-highlight-color:transparent;}
html,body{margin:0; padding:0;}
body{
  background:var(--bg); color:var(--text);
  font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;
  min-height:100vh;
}
header{
  display:flex; align-items:center; justify-content:space-between;
  padding:14px 18px; background:linear-gradient(180deg,#151d2e,#12182a);
  border-bottom:1px solid var(--border); position:sticky; top:0; z-index:10;
}
.brand{display:flex; align-items:center; gap:10px; font-weight:700; font-size:17px;}
.dot{width:11px; height:11px; border-radius:50%; background:var(--accent); box-shadow:0 0 10px var(--accent);}
.pill{
  padding:5px 12px; border-radius:999px; font-size:13px; font-weight:600;
}
.pill.on{background:rgba(34,197,94,.15); color:var(--green); border:1px solid rgba(34,197,94,.4);}
.pill.prev{background:rgba(47,128,237,.15); color:var(--blue); border:1px solid rgba(47,128,237,.4);}
.pill.off{background:rgba(138,148,166,.12); color:var(--muted); border:1px solid var(--border);}
.clock{color:var(--muted); font-size:13px; font-variant-numeric:tabular-nums;}
.tabs{display:flex; gap:8px; padding:12px 18px 0;}
.tab{
  appearance:none; border:1px solid var(--border); background:var(--card);
  color:var(--muted); padding:9px 18px; border-radius:10px 10px 0 0;
  font-size:14px; cursor:pointer; border-bottom:none;
}
.tab.active{background:var(--card2); color:var(--text); font-weight:600; border-color:var(--border);}
main{padding:16px 18px 30px;}
.tab-panel{display:none;}
.tab-panel.active{display:block; animation:fade .18s ease;}
@keyframes fade{from{opacity:0; transform:translateY(4px);} to{opacity:1; transform:none;}}
.card{
  background:var(--card); border:1px solid var(--border); border-radius:var(--radius);
  padding:16px; margin-bottom:16px;
}
.card h2{margin:0 0 12px; font-size:15px; font-weight:600; color:var(--text);}
.grid{display:grid; grid-template-columns:repeat(auto-fill,minmax(300px,1fr)); gap:14px;}
.cam-card{
  background:var(--card2); border:1px solid var(--border); border-radius:var(--radius);
  overflow:hidden; animation:fade .2s ease;
}
.cam-head{display:flex; align-items:center; gap:10px; padding:9px 12px; font-size:14px;}
.rec{color:var(--red); font-size:12px; font-weight:700; letter-spacing:.5px;}
.prev{color:var(--blue); font-size:12px; font-weight:700; letter-spacing:.5px;}
.cam-name{font-weight:600;}
.cam-card img{width:100%; aspect-ratio:16/9; object-fit:cover; background:#000; display:block;}
.empty{
  padding:48px 16px; text-align:center; color:var(--muted);
  background:var(--card); border:1px dashed var(--border); border-radius:var(--radius);
}
.cam-item{
  display:flex; align-items:center; gap:10px; padding:11px 10px;
  border:1px solid var(--border); border-radius:10px; margin-bottom:8px;
  cursor:pointer; background:var(--card2); font-size:14px;
}
.cam-item:hover{border-color:var(--accent);}
.cam-item .muted{margin-left:auto; font-size:12px;}
.btn-row{display:flex; gap:10px; flex-wrap:wrap;}
.btn{
  appearance:none; border:1px solid var(--border); background:var(--card2);
  color:var(--text); padding:11px 18px; border-radius:10px; font-size:14px;
  cursor:pointer; font-weight:600; transition:.15s;
}
.btn:active{transform:scale(.98);}
.btn.primary{background:var(--accent); border-color:var(--accent); color:#fff;}
.btn.primary:disabled{opacity:.5; cursor:not-allowed;}
.btn.danger{background:transparent; border-color:rgba(255,59,48,.5); color:var(--red);}
.btn.ghost{background:transparent;}
.muted{color:var(--muted);}
.bar{height:8px; border-radius:99px; background:var(--border); overflow:hidden; margin:10px 0 4px;}
.bar-fill{height:100%; background:var(--accent); transition:width .3s;}
.storage-line{font-size:13px; color:var(--muted); margin-top:6px;}
pre{
  white-space:pre-wrap; word-break:break-word; font-family:inherit; font-size:13px;
  background:var(--card2); border:1px solid var(--border); border-radius:10px;
  padding:12px; margin:12px 0 0; line-height:1.6;
}
.playback-layout{display:grid; grid-template-columns:320px 1fr; gap:14px; align-items:start;}
@media(max-width:860px){ .playback-layout{grid-template-columns:1fr;} }
.seg-list{max-height:70vh; overflow:auto;}
.seg-toolbar{display:flex; gap:8px; margin-bottom:10px; flex-wrap:wrap;}
.btn.sm{padding:7px 12px; font-size:13px;}
.seg-cb{width:16px; height:16px; flex-shrink:0; accent-color:var(--accent); cursor:pointer;}
.seg-item{
  padding:10px 12px; border:1px solid var(--border); border-radius:10px;
  margin-bottom:8px; cursor:pointer; background:var(--card2); position:relative;
  display:flex; align-items:center; gap:8px;
}
.seg-item:hover{border-color:var(--accent);}
.seg-item.active{border-color:var(--accent); background:rgba(61,123,253,.12);}
.seg-main{flex:1; min-width:0;}
.seg-title{font-size:14px; font-weight:600;}
.risk-badge{color:#ff9500; font-weight:700;}
.seg-sub{font-size:12px; color:var(--muted); margin-top:2px;}
.seg-del{
  border:none; background:transparent; color:var(--muted); cursor:pointer;
  font-size:16px; padding:4px 8px; border-radius:8px;
}
.seg-del:hover{color:var(--red); background:rgba(255,59,48,.12);}
video{width:100%; aspect-ratio:16/9; background:#000; border-radius:10px; display:block; margin-bottom:10px;}
.markerbar{
  position:relative; height:26px; background:var(--card2); border:1px solid var(--border);
  border-radius:8px; margin-bottom:10px; overflow:hidden;
}
.markerbar::before{
  content:""; position:absolute; left:0; right:0; top:50%; height:2px;
  background:var(--border); transform:translateY(-50%);
}
.marker{position:absolute; top:4px; bottom:4px; width:3px; border-radius:2px; cursor:pointer; z-index:2;}
.marker.red{background:var(--red); box-shadow:0 0 6px rgba(255,59,48,.8);}
.marker.blue{background:var(--blue); box-shadow:0 0 6px rgba(47,128,237,.8);}
.marker.orange{background:#ff9500; box-shadow:0 0 6px rgba(255,149,0,.8);}
.marker:hover{width:5px; top:2px; bottom:2px;}
.filters{background:var(--card2); border:1px solid var(--border); border-radius:10px; padding:10px 12px; margin-bottom:10px;}
.filter-row{display:flex; align-items:center; flex-wrap:wrap; gap:10px; font-size:13px; padding:3px 0;}
.flabel{color:var(--muted); flex-shrink:0;}
.filter-row label{display:inline-flex; align-items:center; gap:5px; cursor:pointer;}
.filter-row input{accent-color:var(--accent);}
#labelFilters{display:flex; flex-wrap:wrap; gap:4px 12px;}
.event-table{width:100%; border-collapse:collapse; font-size:13px; max-height:220px; display:block; overflow:auto;}
.event-table thead{position:sticky; top:0;}
.event-table th,.event-table td{padding:8px 10px; text-align:left; border-bottom:1px solid var(--border); white-space:nowrap;}
.event-table th{background:var(--card2); color:var(--muted); font-weight:600;}
.event-table tbody tr{cursor:pointer;}
.event-table tbody tr:hover{background:rgba(61,123,253,.08);}
footer{
  padding:16px 18px; color:var(--muted); font-size:12px; text-align:center;
  border-top:1px solid var(--border);
}
@media(max-width:560px){
  header{padding:12px 14px;}
  .clock{display:none;}
  main{padding:12px 14px 24px;}
  .grid{grid-template-columns:1fr;}
  .btn{padding:12px 14px; flex:1 1 auto; text-align:center;}
}
</style>
</head>
<body>
<header>
  <div class="brand" data-i18n="brand"><span class="dot"></span> MonitorCam 远程后台</div>
  <div style="display:flex;align-items:center;gap:10px;">
    <button id="langBtn" class="btn ghost sm">EN</button>
    <span id="statusPill" class="pill off">已停止</span>
    <span id="clock" class="clock"></span>
  </div>
</header>

<nav class="tabs">
  <button class="tab active" data-tab="live" data-i18n="tab_live">实时画面</button>
  <button class="tab" data-tab="control" data-i18n="tab_control">控制</button>
  <button class="tab" data-tab="playback" data-i18n="tab_playback">回放</button>
</nav>

<main>
  <section id="tab-live" class="tab-panel active">
    <div id="liveGrid" class="grid"></div>
    <div id="liveEmpty" class="empty" data-i18n="live_empty">未在录制。请到「控制」页选择摄像头并开始录制。</div>
  </section>

  <section id="tab-control" class="tab-panel">
    <div class="card">
      <h2 data-i18n="cams_title">摄像头</h2>
      <div id="camList"></div>
      <div class="btn-row" style="margin-top:6px;">
        <button id="refreshCamBtn" class="btn ghost" data-i18n="refresh_cams">刷新摄像头</button>
      </div>
    </div>
    <div class="card">
      <h2 data-i18n="rec_control">录制控制</h2>
      <div class="btn-row">
        <button id="startBtn" class="btn primary" data-i18n="start">开始录制</button>
        <button id="stopBtn" class="btn danger" data-i18n="stop">停止录制</button>
        <button id="previewBtn" class="btn ghost" data-i18n="preview">预览</button>
        <button id="previewStopBtn" class="btn danger" data-i18n="stop_preview">停止预览</button>
      </div>
      <div class="bar"><div id="storageFill" class="bar-fill" style="width:0"></div></div>
      <div id="storageText" class="storage-line">存储：-</div>
    </div>
    <div class="card">
      <h2 data-i18n="summary">内容总结</h2>
      <div class="btn-row">
        <button id="summaryHour" class="btn ghost" data-i18n="summary_24h">最近 24 小时</button>
        <button id="summaryDay" class="btn ghost" data-i18n="summary_7d">最近 7 天</button>
      </div>
      <pre id="summaryText" data-i18n="summary_hint">点击上方按钮生成内容总结。</pre>
    </div>
  </section>

  <section id="tab-playback" class="tab-panel">
    <div class="playback-layout">
      <div class="card">
        <h2 data-i18n="segments">录像分段</h2>
        <div class="seg-toolbar">
          <button id="segSelectAll" class="btn ghost sm" data-i18n="select_all">全选</button>
          <button id="segSelectNone" class="btn ghost sm" data-i18n="select_none">全不选</button>
          <button id="segDeleteSel" class="btn danger sm" data-i18n="delete_selected">删除选中</button>
        </div>
        <div id="segList" class="seg-list"></div>
      </div>
      <div class="card">
        <h2 id="segTitle" data-i18n="select_segment">请选择左侧分段</h2>
        <video id="player" controls playsinline></video>
        <div id="markerBar" class="markerbar"></div>
        <div class="filters">
            <div class="filter-row">
            <span class="flabel" data-i18n="filter_type">类型：</span>
            <label><input type="checkbox" id="typeMotion" checked> <span data-i18n="kind_motion">异动</span></label>
            <label><input type="checkbox" id="typeDetect" checked> <span data-i18n="kind_detection">检测</span></label>
            <label><input type="checkbox" id="typeRisk" checked> <span data-i18n="kind_risk">风险</span></label>
          </div>
          <div class="filter-row">
            <span class="flabel" data-i18n="filter_label">标签：</span>
            <div id="labelFilters"></div>
          </div>
        </div>
        <table class="event-table">
          <thead><tr><th data-i18n="col_time">时间</th><th data-i18n="col_type">类型</th><th data-i18n="col_label">标签</th><th data-i18n="col_conf">置信度</th></tr></thead>
          <tbody id="eventBody"></tbody>
        </table>
      </div>
    </div>
  </section>
</main>

<footer id="foot">MonitorCam 局域网后台</footer>

<script>
"use strict";
let state = { cameras:[], recording:false, recording_cameras:[], previewing:false, previewing_cameras:[], storage:{}, web:{} };
let liveCards = new Map();
let cur = null;
let lastCamKey = null;

const I18N = {
  title:{zh:"MonitorCam 远程后台",en:"MonitorCam Remote Console"},
  brand:{zh:"MonitorCam 远程后台",en:"MonitorCam Remote Console"},
  tab_live:{zh:"实时画面",en:"Live"},
  tab_control:{zh:"控制",en:"Control"},
  tab_playback:{zh:"回放",en:"Playback"},
  live_empty:{zh:"未在录制。请到「控制」页选择摄像头并开始录制。",en:"Not recording. Go to Control, select cameras and start recording."},
  live_empty2:{zh:"未在录制或预览。请到「控制」页选择摄像头并开始。",en:"Not recording or previewing. Select cameras in Control to start."},
  live_starting_cam:{zh:"正在启动摄像头，请稍候…",en:"Starting cameras, please wait…"},
  live_starting_preview:{zh:"正在启动预览，请稍候…",en:"Starting preview, please wait…"},
  cams_title:{zh:"摄像头",en:"Cameras"},
  refresh_cams:{zh:"刷新摄像头",en:"Refresh Cameras"},
  rec_control:{zh:"录制控制",en:"Recording Control"},
  start:{zh:"开始录制",en:"Start Recording"},
  stop:{zh:"停止录制",en:"Stop Recording"},
  preview:{zh:"预览",en:"Preview"},
  stop_preview:{zh:"停止预览",en:"Stop Preview"},
  summary:{zh:"内容总结",en:"Summary"},
  summary_24h:{zh:"最近 24 小时",en:"Last 24 Hours"},
  summary_7d:{zh:"最近 7 天",en:"Last 7 Days"},
  summary_hint:{zh:"点击上方按钮生成内容总结。",en:"Click a button above to generate a summary."},
  segments:{zh:"录像分段",en:"Recordings"},
  select_all:{zh:"全选",en:"Select All"},
  select_none:{zh:"全不选",en:"Select None"},
  delete_selected:{zh:"删除选中",en:"Delete Selected"},
  select_segment:{zh:"请选择左侧分段",en:"Select a recording on the left"},
  filter_type:{zh:"类型：",en:"Type:"},
  filter_label:{zh:"标签：",en:"Labels:"},
  kind_motion:{zh:"异动",en:"Motion"},
  kind_detection:{zh:"检测",en:"Detection"},
  kind_risk:{zh:"风险",en:"Risk"},
  col_time:{zh:"时间",en:"Time"},
  col_type:{zh:"类型",en:"Type"},
  col_label:{zh:"标签",en:"Label"},
  col_conf:{zh:"置信度",en:"Confidence"},
  status_stopped:{zh:"已停止",en:"Stopped"},
  status_recording:{zh:"录制中",en:"Recording"},
  status_previewing:{zh:"预览中",en:"Previewing"},
  storage_line:{zh:"存储：已用 {used} MB / 上限 {limit} MB",en:"Storage: {used} MB used / {limit} MB limit"},
  preview_badge:{zh:"● 预览",en:"● Preview"},
  waiting:{zh:"等待画面…",en:"Waiting for frame…"},
  no_cameras:{zh:"未检测到摄像头",en:"No camera detected"},
  no_segments:{zh:"暂无录像分段",en:"No recordings yet"},
  risk_title:{zh:"含可疑行为",en:"Contains suspicious activity"},
  delete:{zh:"删除",en:"Delete"},
  confirm_delete_one:{zh:"确定删除该录像分段？",en:"Delete this recording?"},
  select_delete_hint:{zh:"请先勾选要删除的分段",en:"Check the segments to delete first"},
  confirm_delete_many:{zh:"确定删除选中的 {n} 个分段？",en:"Delete {n} selected segments?"},
  generating:{zh:"正在生成…",en:"Generating…"},
  no_content:{zh:"暂无内容",en:"No content"},
  gen_failed:{zh:"生成失败",en:"Failed to generate"},
  foot:{zh:"MonitorCam 局域网后台",en:"MonitorCam Web Console"}
};

let lang = 'zh';
let savedLang = null;
try{ savedLang = localStorage.getItem('mc_lang'); if(savedLang === 'zh' || savedLang === 'en'){ lang = savedLang; } }
catch(e){}
if(!savedLang && !(navigator.language||'').toLowerCase().startsWith('zh')){
  lang = 'en';
}
function t(key, params){
  const entry = I18N[key] || {zh:key, en:key};
  let s = entry[lang] || entry.zh || key;
  if(params){ for(const k in params){ s = s.split('{'+k+'}').join(params[k]); } }
  return s;
}
function applyLang(){
  document.querySelectorAll('[data-i18n]').forEach(el => { el.textContent = t(el.getAttribute('data-i18n')); });
  document.title = t('title');
  const lb = $('langBtn'); if(lb) lb.textContent = lang === 'zh' ? 'EN' : '中文';
  renderHeader(); renderStorage(); renderLive(); renderControl();
  if(cur){ $('segTitle').textContent = cur.title || t('select_segment'); buildLabelFilters(); applyFilter(); }
  if($('tab-playback').classList.contains('active')){ loadSegments(); }
}

const $ = id => document.getElementById(id);

function escapeHtml(s){
  return String(s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
}
async function post(url, body){
  try{
    await fetch(url, {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body)});
  }catch(e){}
}
async function refreshStatus(){
  try{
    const r = await fetch('/api/status', {cache:'no-store'});
    if(r.status === 401){ location.reload(); return; }
    if(!r.ok) return;
    state = await r.json();
    renderHeader();
    renderLive();
    renderControlIfChanged();
    renderStorage();
  }catch(e){}
}
function renderHeader(){
  const pill = $('statusPill');
  if(state.recording){ pill.className='pill on'; pill.textContent=t('status_recording'); }
  else if(state.previewing){ pill.className='pill prev'; pill.textContent=t('status_previewing'); }
  else{ pill.className='pill off'; pill.textContent=t('status_stopped'); }
  if(state.web && state.web.ip){
    $('foot').textContent = t('foot') + ' · ' + state.web.ip + ':' + state.web.port;
  }else{
    $('foot').textContent = t('foot');
  }
}
function renderStorage(){
  const s = state.storage || {};
  const limit = s.limit_mb || 0;
  const used = s.used_mb || 0;
  const pct = limit>0 ? Math.min(100, used/limit*100) : 0;
  $('storageFill').style.width = pct.toFixed(1)+'%';
  $('storageText').textContent = t('storage_line', {used: used.toFixed(1), limit: limit});
}
function renderLive(){
  const liveCams = state.cameras.filter(c => c.recording || c.previewing);
  const empty = $('liveEmpty');
  if(liveCams.length === 0){
    empty.style.display = 'block';
    empty.textContent = state.recording ? t('live_starting_cam')
      : (state.previewing ? t('live_starting_preview') : t('live_empty2'));
  }else{
    empty.style.display = 'none';
  }
  const liveIds = new Set(liveCams.map(c => c.index));
  for(const [id, card] of Array.from(liveCards)){
    if(!liveIds.has(id)){ card.stop(); if(card.el.parentNode) card.el.parentNode.removeChild(card.el); liveCards.delete(id); }
  }
  for(const c of liveCams){
    if(!liveCards.has(c.index)) createLiveCard(c);
  }
}
function createLiveCard(c){
  const grid = $('liveGrid');
  const el = document.createElement('div');
  el.className = 'cam-card';
  const badge = c.recording ? '<span class="rec">● REC</span>' : '<span class="prev">'+t('preview_badge')+'</span>';
  el.innerHTML = '<div class="cam-head">'+badge+'<span class="cam-name">'+escapeHtml(c.name)+'</span></div><img alt="'+t('waiting')+'">';
  const img = el.querySelector('img');
  grid.appendChild(el);
  let stopped = false;
  const card = {
    el, img,
    stop(){ stopped = true; if(img.dataset.url){ try{URL.revokeObjectURL(img.dataset.url);}catch(e){} } }
  };
  liveCards.set(c.index, card);
  pollFrame(c.index, img, () => stopped);
}
async function pollFrame(id, img, isStopped){
  if(isStopped()) return;
  try{
    const r = await fetch('/api/frame/'+id+'?t='+Date.now(), {cache:'no-store'});
    if(r.ok){
      const b = await r.blob();
      const url = URL.createObjectURL(b);
      if(img.dataset.url){ try{URL.revokeObjectURL(img.dataset.url);}catch(e){} }
      img.src = url; img.dataset.url = url;
    }
  }catch(e){}
  setTimeout(() => pollFrame(id, img, isStopped), 300);
}
function renderControlIfChanged(){
  const key = state.cameras.map(c => c.index+':'+c.recording+':'+c.selected).join('|');
  if(key === lastCamKey) return;
  lastCamKey = key;
  renderControl();
}
function renderControl(){
  const box = $('camList');
  if(!state.cameras.length){
    box.innerHTML = '<div class="muted">'+t('no_cameras')+'</div>';
    return;
  }
  box.innerHTML = '';
  for(const c of state.cameras){
    const label = document.createElement('label');
    label.className = 'cam-item';
    label.innerHTML = '<input type="checkbox" data-id="'+c.index+'" '+(c.selected?'checked':'')+'><span>'+escapeHtml(c.name)+'</span><span class="muted">'+c.width+'×'+c.height+'</span>';
    label.querySelector('input').addEventListener('change', async () => {
      await post('/api/select', {cameras: selectedIds()});
    });
    box.appendChild(label);
  }
}
function selectedIds(){
  return Array.from(document.querySelectorAll('#camList input[type=checkbox]:checked')).map(i => parseInt(i.dataset.id, 10));
}

async function loadSegments(){
  try{
    const r = await fetch('/api/segments', {cache:'no-store'});
    if(r.status === 401){ location.reload(); return; }
    const data = await r.json();
    const list = $('segList');
    list.innerHTML = '';
    if(!data.length){ list.innerHTML = '<div class="muted">'+t('no_segments')+'</div>'; return; }
    for(const s of data){
      const div = document.createElement('div');
      div.className = 'seg-item';
      const riskBadge = s.has_risk ? ' <span class="risk-badge" title="'+t('risk_title')+'">⚠</span>' : '';
      div.innerHTML = '<input type="checkbox" class="seg-cb" data-id="'+s.id+'"><div class="seg-main"><div class="seg-title">'+escapeHtml(s.camera_name)+riskBadge+'</div><div class="seg-sub">'+escapeHtml(s.start)+' · '+s.size_text+' · '+s.duration+'s</div></div><button class="seg-del" data-id="'+s.id+'" title="'+t('delete')+'">✕</button>';
      div.addEventListener('click', e => {
        if(e.target.classList.contains('seg-del') || e.target.classList.contains('seg-cb')) return;
        document.querySelectorAll('.seg-item').forEach(x => x.classList.remove('active'));
        div.classList.add('active');
        loadSegment(s);
      });
      div.querySelector('.seg-del').addEventListener('click', async e => {
        e.stopPropagation();
        if(!confirm(t('confirm_delete_one'))) return;
        await post('/api/delete', {id: s.id});
        resetPlayer();
        loadSegments();
      });
      list.appendChild(div);
    }
  }catch(e){}
}
function checkedSegIds(){
  return Array.from(document.querySelectorAll('#segList .seg-cb:checked')).map(cb => parseInt(cb.dataset.id, 10));
}
function resetPlayer(){
  cur = null;
  $('segTitle').textContent = t('select_segment');
  const p = $('player');
  p.removeAttribute('src');
  p.load();
  $('markerBar').innerHTML = '';
  $('labelFilters').innerHTML = '';
  $('eventBody').innerHTML = '';
}
$('segSelectAll').addEventListener('click', () => {
  document.querySelectorAll('#segList .seg-cb').forEach(cb => { cb.checked = true; });
});
$('segSelectNone').addEventListener('click', () => {
  document.querySelectorAll('#segList .seg-cb').forEach(cb => { cb.checked = false; });
});
$('segDeleteSel').addEventListener('click', async () => {
  const ids = checkedSegIds();
  if(!ids.length){ alert(t('select_delete_hint')); return; }
  if(!confirm(t('confirm_delete_many', {n: ids.length}))) return;
  for(const id of ids){
    await post('/api/delete', {id: id});
  }
  resetPlayer();
  loadSegments();
});
function loadSegment(s){
  cur = { id:s.id, fps:(s.fps && s.fps>0)?s.fps:20, frames:s.frames||0,
          events:[], checkedTypes:{motion:true,detection:true,risk:true}, checkedLabels:{} };
  $('typeMotion').checked = true;
  $('typeDetect').checked = true;
  $('typeRisk').checked = true;
  cur.title = s.camera_name + ' · ' + s.start;
  $('segTitle').textContent = cur.title;
  const player = $('player');
  player.src = '/video/' + s.id;
  player.load();
  fetch('/api/events?segment='+s.id, {cache:'no-store'}).then(r => r.json()).then(d => {
    cur.events = d.events || [];
    if(d.fps) cur.fps = d.fps;
    if(d.frames) cur.frames = d.frames;
    cur.checkedLabels = {};
    for(const e of cur.events) cur.checkedLabels[e.label] = true;
    buildLabelFilters();
    applyFilter();
  }).catch(()=>{});
}
function buildLabelFilters(){
  const box = $('labelFilters');
  box.innerHTML = '';
  const seen = [];
  for(const e of cur.events){
    if(!cur.checkedTypes[e.type]) continue;
    if(seen.includes(e.label)) continue;
    seen.push(e.label);
    const lab = document.createElement('label');
    lab.innerHTML = '<input type="checkbox" checked><span>'+escapeHtml(e.label)+'</span>';
    const inp = lab.querySelector('input');
    inp.addEventListener('change', () => { cur.checkedLabels[e.label] = inp.checked; applyFilter(); });
    box.appendChild(lab);
  }
}
function applyFilter(){
  if(!cur) return;
  const vis = cur.events.filter(e => cur.checkedTypes[e.type] && cur.checkedLabels[e.label]);
  const bar = $('markerBar');
  bar.innerHTML = '';
  for(const e of vis){
    const m = document.createElement('div');
    m.className = 'marker ' + (e.type==='motion' ? 'red' : (e.type==='risk' ? 'orange' : 'blue'));
    const frac = cur.frames>0 ? Math.min(1, e.frame_index/cur.frames) : 0;
    m.style.left = (frac*100).toFixed(2)+'%';
    m.title = e.time + ' ' + e.label;
    m.addEventListener('click', () => seek(e.seconds));
    bar.appendChild(m);
  }
  const body = $('eventBody');
  body.innerHTML = '';
  for(const e of vis){
    const tr = document.createElement('tr');
    tr.innerHTML = '<td>'+e.time+'</td><td>'+escapeHtml(t('kind_'+e.type))+'</td><td>'+escapeHtml(e.label)+'</td><td>'+(e.confidence ? e.confidence.toFixed(2) : '-')+'</td>';
    tr.addEventListener('click', () => seek(e.seconds));
    body.appendChild(tr);
  }
}
function seek(sec){
  const p = $('player');
  try{ p.currentTime = sec; p.play().catch(()=>{}); }catch(e){}
}

$('startBtn').addEventListener('click', async () => {
  await post('/api/start', {cameras: selectedIds()});
  setTimeout(refreshStatus, 400);
});
$('stopBtn').addEventListener('click', async () => {
  await post('/api/stop', {});
  setTimeout(refreshStatus, 400);
});
$('previewBtn').addEventListener('click', async () => {
  await post('/api/preview', {cameras: selectedIds()});
  setTimeout(refreshStatus, 400);
});
$('previewStopBtn').addEventListener('click', async () => {
  await post('/api/preview_stop', {});
  setTimeout(refreshStatus, 400);
});
$('refreshCamBtn').addEventListener('click', async () => {
  await post('/api/refresh', {});
  lastCamKey = null;
  setTimeout(refreshStatus, 800);
});
$('typeMotion').addEventListener('change', e => {
  if(!cur) return; cur.checkedTypes.motion = e.target.checked; buildLabelFilters(); applyFilter();
});
$('typeDetect').addEventListener('change', e => {
  if(!cur) return; cur.checkedTypes.detection = e.target.checked; buildLabelFilters(); applyFilter();
});
$('typeRisk').addEventListener('change', e => {
  if(!cur) return; cur.checkedTypes.risk = e.target.checked; buildLabelFilters(); applyFilter();
});
$('summaryHour').addEventListener('click', () => loadSummary('hour'));
$('summaryDay').addEventListener('click', () => loadSummary('day'));
async function loadSummary(span){
  $('summaryText').textContent = t('generating');
  try{
    const r = await fetch('/api/summary?span='+span, {cache:'no-store'});
    const d = await r.json();
    $('summaryText').textContent = d.text || t('no_content');
  }catch(e){ $('summaryText').textContent = t('gen_failed'); }
}

document.querySelectorAll('.tab').forEach(btn => {
  btn.addEventListener('click', () => {
    document.querySelectorAll('.tab').forEach(b => b.classList.remove('active'));
    document.querySelectorAll('.tab-panel').forEach(p => p.classList.remove('active'));
    btn.classList.add('active');
    $('tab-'+btn.dataset.tab).classList.add('active');
    if(btn.dataset.tab === 'playback') loadSegments();
  });
});

function tickClock(){
  const d = new Date();
  const p = n => String(n).padStart(2,'0');
  $('clock').textContent = d.getFullYear()+'-'+p(d.getMonth()+1)+'-'+p(d.getDate())+' '+p(d.getHours())+':'+p(d.getMinutes())+':'+p(d.getSeconds());
}
tickClock();
setInterval(tickClock, 1000);

$('langBtn').addEventListener('click', () => {
  lang = lang === 'zh' ? 'en' : 'zh';
  try{ localStorage.setItem('mc_lang', lang); }catch(e){}
  applyLang();
});
applyLang();
refreshStatus();
setInterval(refreshStatus, 1000);
</script>
</body>
</html>
"""


LOGIN_PAGE = """<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>MonitorCam 登录</title>
<style>
*{box-sizing:border-box;}
body{
  margin:0; min-height:100vh; display:flex; align-items:center; justify-content:center;
  background:#0e1320; color:#e7ecf6; padding:24px;
  font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;
}
.card{
  width:100%; max-width:340px; background:#171e2e; border:1px solid #26334a;
  border-radius:16px; padding:28px 24px; box-shadow:0 20px 60px rgba(0,0,0,.4);
}
.badge{width:42px; height:42px; border-radius:12px; background:#3d7bfd;
  box-shadow:0 0 16px #3d7bfd; margin-bottom:14px;}
.title{font-size:20px; font-weight:700;}
.sub{color:#8a94a6; font-size:13px; margin:6px 0 18px;}
input{
  width:100%; padding:12px 14px; border-radius:10px; border:1px solid #26334a;
  background:#1b2436; color:#e7ecf6; font-size:15px; outline:none;
}
input:focus{border-color:#3d7bfd;}
button{
  width:100%; margin-top:14px; padding:12px; border:none; border-radius:10px;
  background:#3d7bfd; color:#fff; font-size:15px; font-weight:600; cursor:pointer;
}
button:active{transform:scale(.98);}
.err{color:#ff3b30; font-size:13px; margin-top:12px; min-height:18px; text-align:center;}
</style>
</head>
<body>
<div class="card">
  <div class="badge"></div>
  <div class="title" data-i18n="login_brand">MonitorCam 远程后台</div>
  <div class="sub" data-i18n="enter_password">请输入访问密码</div>
  <input type="password" id="pw" placeholder="访问密码" data-i18n-placeholder="password" autocomplete="current-password">
  <button id="go" data-i18n="enter">进入</button>
  <div id="err" class="err"></div>
</div>
<script>
"use strict";
const L = {
  login_title:{zh:"MonitorCam 登录",en:"MonitorCam Login"},
  login_brand:{zh:"MonitorCam 远程后台",en:"MonitorCam Remote Console"},
  enter_password:{zh:"请输入访问密码",en:"Enter access password"},
  password:{zh:"访问密码",en:"Password"},
  enter:{zh:"进入",en:"Enter"},
  wrong_password:{zh:"密码错误",en:"Wrong password"},
  network_error:{zh:"网络错误",en:"Network error"}
};
let lang = 'zh';
try{ const s = localStorage.getItem('mc_lang'); if(s === 'zh' || s === 'en') lang = s; }catch(e){}
if(lang === 'zh' && !(navigator.language||'').toLowerCase().startsWith('zh')){ lang = 'en'; }
function t(k){ const e = L[k] || {zh:k,en:k}; return e[lang] || e.zh || k; }
function applyLang(){
  document.querySelectorAll('[data-i18n]').forEach(el => { el.textContent = t(el.getAttribute('data-i18n')); });
  document.querySelectorAll('[data-i18n-placeholder]').forEach(el => { el.placeholder = t(el.getAttribute('data-i18n-placeholder')); });
  document.title = t('login_title');
}
async function login(){
  const pw = document.getElementById('pw').value;
  const err = document.getElementById('err');
  err.textContent = '';
  try{
    const r = await fetch('/api/login', {
      method:'POST',
      headers:{'Content-Type':'application/json'},
      body: JSON.stringify({password: pw})
    });
    if(r.ok){ location.href = '/'; }
    else{ err.textContent = t('wrong_password'); }
  }catch(e){ err.textContent = t('network_error'); }
}
document.getElementById('go').addEventListener('click', login);
document.getElementById('pw').addEventListener('keydown', e => { if(e.key==='Enter') login(); });
applyLang();
</script>
</body>
</html>
"""

