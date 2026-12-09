"""Helpers shared by page renderers."""
import streamlit as st
import streamlit.components.v1 as components

from ma.progress import empty_progress


def get_progress():
    if "progress" not in st.session_state:
        st.session_state["progress"] = empty_progress()
    return st.session_state["progress"]


def countdown(minutes, key):
    """A start/pause/reset countdown that runs in the browser (no app reruns)."""
    secs = int(minutes * 60)
    components.html(f"""
<div id="t-{key}" style="font-family:Inter,system-ui,sans-serif;display:flex;align-items:center;gap:12px;
  background:#FFFFFF;border:1px solid #E3E7ED;border-radius:12px;padding:12px 16px">
  <span id="v-{key}" style="font-size:28px;font-weight:600;color:#0F172A;font-variant-numeric:tabular-nums;min-width:96px">
    {secs // 60:02d}:{secs % 60:02d}</span>
  <button id="s-{key}" style="min-height:40px;padding:0 16px;border-radius:10px;border:0;background:#0F766E;color:#fff;
    font-weight:600;font-size:14px;cursor:pointer">Start</button>
  <button id="r-{key}" style="min-height:40px;padding:0 14px;border-radius:10px;border:1px solid #D5DCE3;background:#fff;
    color:#0F172A;font-weight:600;font-size:14px;cursor:pointer">Reset</button>
  <span id="m-{key}" style="font-size:13px;color:#5B6576"></span>
</div>
<script>
(function(){{
  var total={secs}, left=total, timer=null;
  var v=document.getElementById('v-{key}'), s=document.getElementById('s-{key}'),
      r=document.getElementById('r-{key}'), m=document.getElementById('m-{key}');
  function show(){{ var a=Math.max(left,0); v.textContent=String(Math.floor(a/60)).padStart(2,'0')+':'+String(a%60).padStart(2,'0');
    v.style.color = left<=60 ? '#991B1B' : '#0F172A'; }}
  function tick(){{ left-=1; show(); if(left<=0){{ clearInterval(timer); timer=null; s.textContent='Start'; m.textContent='Time is up: present now.'; }} }}
  s.onclick=function(){{ if(timer){{ clearInterval(timer); timer=null; s.textContent='Resume'; }}
    else {{ if(left<=0) left=total; m.textContent=''; timer=setInterval(tick,1000); s.textContent='Pause'; }} }};
  r.onclick=function(){{ clearInterval(timer); timer=null; left=total; s.textContent='Start'; m.textContent=''; show(); }};
}})();
</script>""", height=80)
