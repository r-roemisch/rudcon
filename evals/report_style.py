"""The report page's style sheet and its script, both written into the one file. The script
keeps the Author's picks in the blind choice, shows the Models' names once every pair is
picked, and switches between light and dark."""

from __future__ import annotations

CSS = """
:root{--page:#f9f9f7;--surface:#fcfcfb;--ink:#0b0b0b;--ink2:#52514e;--muted:#6f6d68;
--line:#e1e0d9;--base:#c3c2b7;--bar:#2a78d6;--good:#006300;--goodfill:#0ca30c;
--bad:#b42a2a;--badfill:#d03b3b;--tag:#efeee9;--ring:rgba(11,11,11,.10);--pick:#2a78d6}
@media (prefers-color-scheme: dark){:root:not([data-theme="light"]){--page:#0d0d0d;
--surface:#1a1a19;--ink:#f0efec;--ink2:#c3c2b7;--muted:#a3a19a;--line:#2c2c2a;--base:#383835;
--bar:#3987e5;--good:#0ca30c;--goodfill:#0ca30c;--bad:#e66767;--badfill:#d03b3b;--tag:#262624;
--ring:rgba(255,255,255,.10);--pick:#3987e5}}
:root[data-theme="dark"]{--page:#0d0d0d;--surface:#1a1a19;--ink:#f0efec;--ink2:#c3c2b7;
--muted:#a3a19a;--line:#2c2c2a;--base:#383835;--bar:#3987e5;--good:#0ca30c;--goodfill:#0ca30c;
--bad:#e66767;--badfill:#d03b3b;--tag:#262624;--ring:rgba(255,255,255,.10);--pick:#3987e5}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--page);color:var(--ink);font:16px/1.55 system-ui,-apple-system,
"Segoe UI",Roboto,sans-serif;overflow-x:hidden}
main{max-width:980px;margin:0 auto;padding:24px 16px 64px}
h1{font-size:1.9rem;line-height:1.2;margin:.2em 0 .3em}
h2{font-size:1.3rem;margin:2.2em 0 .5em;padding-top:.6em;border-top:1px solid var(--line)}
h3{font-size:1.05rem;margin:1.4em 0 .3em}
.card h3{margin-top:0}
p,li{overflow-wrap:anywhere}
.lead{color:var(--ink2);font-size:1.05rem;margin:0 0 1em}
.banner{border:2px solid var(--badfill);border-radius:10px;padding:12px 14px;margin:16px 0;
background:var(--surface)}
.card{background:var(--surface);border:1px solid var(--ring);border-radius:12px;padding:14px 16px;
margin:12px 0}
.what{color:var(--ink2);margin:.1em 0 .6em}
.meter{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:2px 12px;margin:10px 0}
.meter .label{font-size:.95rem}
.meter .num{font-variant-numeric:tabular-nums;font-weight:600;text-align:right}
.track{grid-column:1 / -1;position:relative;height:10px;background:var(--line);border-radius:5px}
.fill{position:absolute;left:0;top:0;bottom:0;background:var(--bar);border-radius:5px}
.tick{position:absolute;top:-4px;bottom:-4px;width:2px;background:var(--ink)}
.sub{grid-column:1 / -1;font-size:.85rem;color:var(--muted)}
.status{display:inline-flex;gap:.35em;align-items:center;font-weight:600;font-size:.9rem}
.status.met{color:var(--good)} .status.miss{color:var(--bad)} .status.info{color:var(--muted)}
.tag{display:inline-block;background:var(--tag);border-radius:6px;padding:0 .45em;font-size:.8rem;
color:var(--ink2);margin-left:.3em}
.scroll{overflow-x:auto;-webkit-overflow-scrolling:touch;margin:10px 0}
table{border-collapse:collapse;width:100%;font-size:.92rem;background:var(--surface)}
th,td{border-bottom:1px solid var(--line);padding:7px 9px;text-align:left;vertical-align:top}
th{font-weight:600;color:var(--ink2);white-space:nowrap}
td.n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
table.fit th{white-space:normal;text-align:right;vertical-align:bottom}
table.fit th:first-child{white-space:nowrap;text-align:left}
details{background:var(--surface);border:1px solid var(--ring);border-radius:10px;margin:8px 0;
padding:0 12px}
summary{cursor:pointer;padding:10px 0;list-style-position:outside;overflow-wrap:anywhere}
details[open] summary{border-bottom:1px solid var(--line);margin-bottom:8px}
.field{margin:8px 0 12px}
.field b{display:block;font-size:.8rem;text-transform:uppercase;letter-spacing:.04em;
color:var(--muted)}
.quote{white-space:pre-wrap;overflow-wrap:anywhere;background:var(--page);border-radius:8px;
padding:8px 10px;margin:4px 0;font-size:.92rem;max-height:340px;overflow-y:auto}
.pairs{display:grid;gap:18px}
.pair{background:var(--surface);border:1px solid var(--ring);border-radius:12px;padding:14px}
.choices{display:grid;grid-template-columns:1fr 1fr;gap:12px}
@media (max-width:640px){.choices{grid-template-columns:1fr}}
.choice{border:2px solid var(--line);border-radius:10px;padding:10px;display:flex;
flex-direction:column;gap:8px;min-width:0}
.choice.picked{border-color:var(--pick)}
.choice .quote{flex:1}
button{font:inherit;padding:8px 14px;border-radius:8px;border:1px solid var(--base);
background:var(--page);color:var(--ink);cursor:pointer;min-height:40px}
button:hover{border-color:var(--ink2)}
button.primary{background:var(--pick);border-color:var(--pick);color:#fff}
button[disabled]{opacity:.5;cursor:default}
.who{font-size:.85rem;color:var(--ink2);min-height:1.2em}
.toolbar{display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin:14px 0}
textarea{width:100%;min-height:120px;font:inherit;font-size:.9rem;background:var(--surface);
color:var(--ink);border:1px solid var(--base);border-radius:8px;padding:8px}
ul.plain{padding-left:1.2em}
.theme{position:absolute;top:12px;right:16px}
"""

JS = """
(function(){
  var KEY='rudcon-evaluation-blind-choice:'+document.body.dataset.blindKey;
  function load(){try{return JSON.parse(localStorage.getItem(KEY)||'{}')}catch(e){return {}}}
  function save(v){try{localStorage.setItem(KEY,JSON.stringify(v))}catch(e){}}
  var picks=load(), pairs=document.querySelectorAll('.pair'), total=pairs.length;
  var secret=null;
  function names(){if(secret)return secret;try{var raw=JSON.parse(document.getElementById(
    'blind-secret').textContent);secret=JSON.parse(atob(raw))}catch(e){secret={}}return secret}
  function draw(){
    var n=0;
    document.querySelectorAll('.choice').forEach(function(c){
      var on=picks[c.dataset.pair]===c.dataset.side; c.classList.toggle('picked',on);
      c.querySelector('.pickbtn').textContent=on?'Your pick':'I would post this one';});
    for(var k in picks){n++}
    var done=total>0&&n>=total, p=document.getElementById('progress');
    if(p)p.textContent=n+' of '+total+' picked';
    var r=document.getElementById('reveal'); if(r)r.disabled=!done;
    var c=document.getElementById('copy'); if(c)c.disabled=!done;
  }
  function reveal(){var s=names();document.querySelectorAll('.choice').forEach(function(c){
    var m=(s[c.dataset.pair]||[])[c.dataset.side==='A'?0:1]||'';
    c.querySelector('[data-who]').textContent='Drafted by '+m;});}
  function text(){var s=names(), lines=['Blind choice (Rudcon Evaluation):'];
    pairs.forEach(function(p){var id=p.id.replace('pair-',''), side=picks[id];
      if(!side)return; var pair=s[id]||[], chosen=pair[side==='A'?0:1], other=pair[side==='A'?1:0];
      lines.push('Pair '+id+': picked '+chosen+' over '+other);});
    return lines.join('\\n');}
  document.querySelectorAll('.pickbtn').forEach(function(b){b.addEventListener('click',function(){
    var c=b.closest('.choice'); picks[c.dataset.pair]=c.dataset.side; save(picks); draw();});});
  var r=document.getElementById('reveal'); if(r)r.addEventListener('click',reveal);
  var c=document.getElementById('copy'); if(c)c.addEventListener('click',function(){
    reveal(); var t=text(), area=document.getElementById('choices-text');
    area.hidden=false; area.value=t; area.select();
    try{navigator.clipboard.writeText(t).then(function(){c.textContent='Copied';},
      function(){c.textContent='Select the text below and copy it';})}
    catch(e){c.textContent='Select the text below and copy it';}});
  var x=document.getElementById('reset'); if(x)x.addEventListener('click',function(){
    picks={}; save(picks); document.querySelectorAll('[data-who]').forEach(function(w){
    w.textContent=''}); var a=document.getElementById('choices-text'); a.hidden=true; draw();});
  var t=document.getElementById('theme'); if(t)t.addEventListener('click',function(){
    var root=document.documentElement, dark=root.dataset.theme?root.dataset.theme==='dark':
    matchMedia('(prefers-color-scheme: dark)').matches; root.dataset.theme=dark?'light':'dark';});
  draw();
})();
"""
