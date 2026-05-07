import streamlit as st
import streamlit.components.v1 as components
import pandas as pd
import json
from grid import PowerGrid
from simulation import run_disaster, generate_risk_report

st.set_page_config(page_title="Washington Substation Simulator", page_icon="⚡", layout="wide")

# ─────────────────────────────────────────────────────────────
# SESSION STATE
# ─────────────────────────────────────────────────────────────
def init_state():
    defaults = {
        'logged_in':    False,
        'user_email':   '',
        'grid':         None,
        'tool':         'house',
        'sim_log':      [],
        'show_analysis':False,
        'canvas_key':   0,       # increment to force canvas refresh
        'house_watts':  500,
        'wire_length':  180,
        'last_value':   '',
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v
    if st.session_state.grid is None:
        st.session_state.grid = PowerGrid()

init_state()

# ─────────────────────────────────────────────────────────────
# GLOBAL CSS
# ─────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Rajdhani:wght@400;600;700&family=Share+Tech+Mono&family=Orbitron:wght@700;900&display=swap');
:root{--bg:#060c14;--panel:#0b1420;--border:#1a2e4a;--cyan:#00e5ff;--gold:#ffc107;
      --red:#ff3d3d;--orange:#ff6d00;--green:#00e676;--purple:#7c4dff;--text:#cdd9f0;--muted:#5a7a9a;}
html,body,[class*="css"]{font-family:'Rajdhani',sans-serif;background:var(--bg);color:var(--text);}
.main{background:var(--bg);}
/* LOGIN */
.login-wrap{max-width:420px;margin:80px auto;background:linear-gradient(135deg,#0b1420,#0d1e35);
  border:1px solid #1a2e4a;border-radius:16px;padding:40px;text-align:center;
  box-shadow:0 0 60px #00e5ff10;}
.login-title{font-family:'Orbitron',monospace;font-size:1.4rem;font-weight:900;
  background:linear-gradient(90deg,#00e5ff,#7c4dff);-webkit-background-clip:text;
  -webkit-text-fill-color:transparent;margin-bottom:6px;}
.login-sub{font-family:'Share Tech Mono',monospace;font-size:11px;color:#5a7a9a;margin-bottom:28px;}
/* HEADER */
.sim-header{background:linear-gradient(135deg,#060c14,#0a1628,#070e1c);
  border-bottom:1px solid var(--border);padding:14px 24px 10px;position:relative;overflow:hidden;}
.sim-header::before{content:'';position:absolute;inset:0;
  background:radial-gradient(ellipse at 15% 50%,#00e5ff0e,transparent 55%),
             radial-gradient(ellipse at 85% 50%,#7c4dff08,transparent 55%);pointer-events:none;}
.sim-title{font-family:'Orbitron',monospace;font-size:1.4rem;font-weight:900;
  background:linear-gradient(90deg,#00e5ff,#7c4dff,#ffc107);
  -webkit-background-clip:text;-webkit-text-fill-color:transparent;letter-spacing:2px;margin:0;}
.sim-subtitle{font-family:'Share Tech Mono',monospace;font-size:11px;color:var(--muted);margin-top:2px;}
/* SIDEBAR */
div[data-testid="stSidebar"]{background:linear-gradient(180deg,#060c14,#080f1c);border-right:1px solid var(--border);}
/* BUTTONS */
.stButton>button{background:linear-gradient(135deg,#0d1b2e,#112244);color:var(--cyan);
  border:1px solid #1a3a6a;border-radius:7px;font-family:'Rajdhani',sans-serif;
  font-weight:600;font-size:14px;padding:8px 14px;width:100%;transition:all 0.2s;}
.stButton>button:hover{background:linear-gradient(135deg,#0d2a4a,#0a3060);
  border-color:var(--cyan);box-shadow:0 0 14px #00e5ff22;transform:translateY(-1px);}
/* METRICS */
.metric-card{flex:1;background:linear-gradient(135deg,#0b1624,#0d1e35);
  border:1px solid var(--border);border-radius:10px;padding:12px 8px;text-align:center;position:relative;overflow:hidden;}
.metric-card::after{content:'';position:absolute;top:0;left:0;right:0;height:2px;
  background:linear-gradient(90deg,var(--cyan),var(--purple));}
.metric-val{font-family:'Orbitron',monospace;font-size:20px;font-weight:700;color:var(--cyan);}
.metric-lbl{font-size:10px;color:var(--muted);text-transform:uppercase;letter-spacing:1px;margin-top:2px;}
/* SCORE */
.score-bar-bg{background:#1a2e4a;border-radius:20px;height:8px;width:100%;margin:4px 0;}
.score-bar{height:8px;border-radius:20px;background:linear-gradient(90deg,var(--cyan),var(--purple));}
.score-num{font-family:'Orbitron',monospace;font-size:18px;font-weight:700;color:var(--cyan);}
/* ALERTS */
.a-danger{background:linear-gradient(135deg,#1a0808,#200d0d);border:1px solid var(--red);border-left:4px solid var(--red);border-radius:8px;padding:10px 14px;color:#ff8a80;font-size:13px;margin-bottom:8px;}
.a-warn{background:linear-gradient(135deg,#1a1008,#201608);border:1px solid var(--orange);border-left:4px solid var(--orange);border-radius:8px;padding:10px 14px;color:#ffcc80;font-size:13px;margin-bottom:8px;}
.a-info{background:linear-gradient(135deg,#081218,#081a24);border:1px solid #00e5ff44;border-left:4px solid var(--cyan);border-radius:8px;padding:10px 14px;color:#80d8ff;font-size:13px;margin-bottom:8px;}
.a-ok{background:linear-gradient(135deg,#081a10,#0a2014);border:1px solid #00e67644;border-left:4px solid var(--green);border-radius:8px;padding:10px 14px;color:#b9f6ca;font-size:13px;margin-bottom:8px;}
.log-box{background:#030810;border:1px solid var(--border);border-radius:8px;padding:12px;
  font-family:'Share Tech Mono',monospace;font-size:12px;color:#7aadcc;max-height:180px;overflow-y:auto;line-height:1.8;}
.sec{font-family:'Orbitron',monospace;font-size:11px;font-weight:700;color:var(--muted);
  text-transform:uppercase;letter-spacing:2px;border-bottom:1px solid var(--border);padding-bottom:6px;margin:14px 0 8px;}
.node-item{display:flex;align-items:center;gap:8px;padding:4px 8px;border-radius:6px;
  font-family:'Share Tech Mono',monospace;font-size:11px;margin-bottom:3px;background:#0b1420;border:1px solid var(--border);}
hr{border-color:var(--border);}
</style>
""", unsafe_allow_html=True)

# ─────────────────────────────────────────────────────────────
# LOGIN SCREEN
# ─────────────────────────────────────────────────────────────
if not st.session_state.logged_in:
    import base64 as _b64, os as _os
    _logo_path = _os.path.join(_os.path.dirname(__file__), "logo.png")
    try:
        with open(_logo_path, "rb") as _f:
            _logo_b64 = _b64.b64encode(_f.read()).decode()
    except FileNotFoundError:
        _logo_b64 = ""

    st.markdown(f"""
    <style>
    .voltara-card {{
        max-width:520px;
        margin:60px auto 0;
        background:linear-gradient(160deg,#0c1a2e,#080f1c);
        border:1px solid #1a2e4a;
        border-radius:24px;
        padding:52px 52px 20px;
        text-align:center;
        box-shadow:0 0 80px #00e5ff0e, 0 0 0 1px #ffffff06 inset;
        position:relative;overflow:hidden;
    }}
    .voltara-card::before {{
        content:'';position:absolute;inset:0;
        background:radial-gradient(ellipse at 50% 0%,#00e5ff0a,transparent 60%);
        pointer-events:none;
    }}
    .voltara-logo {{
        width:120px;height:120px;
        border-radius:50%;
        object-fit:cover;
        margin:0 auto 22px;
        display:block;
        filter:drop-shadow(0 0 28px #00e5ff55) brightness(1.08);
    }}
    .voltara-brand {{
        font-family:'Orbitron',monospace;
        font-size:2.8rem;font-weight:900;letter-spacing:10px;
        background:linear-gradient(90deg,#00e5ff,#7c4dff,#00e5ff);
        background-size:200%;
        -webkit-background-clip:text;-webkit-text-fill-color:transparent;
        margin-bottom:6px;
    }}
    .voltara-sub {{
        font-family:'Share Tech Mono',monospace;
        font-size:11px;color:#3a6a8a;letter-spacing:2px;
        text-transform:uppercase;margin-bottom:10px;line-height:1.9;
    }}
    </style>
    <div class="voltara-card">
      <img class="voltara-logo" src="data:image/png;base64,{_logo_b64}" alt="Voltara Logo"/>
      <div class="voltara-brand">VOLTARA</div>
      <div class="voltara-sub">
        Power Grid Reliability Simulator<br>
        Washington Substation · EMS Barrio · Legazpi City, Albay
      </div>
    </div>
    """, unsafe_allow_html=True)

    col = st.columns([1, 2, 1])[1]
    with col:
        st.markdown("<div style='height:20px'></div>", unsafe_allow_html=True)
        email    = st.text_input("Email Address", placeholder="you@example.com", key='email_input')
        password = st.text_input("Password", type="password", placeholder="Enter password", key='pw_input')
        st.caption("💡 Demo mode — any email and password will work.")
        if st.button("🔐 Sign In", key='login_btn'):
            if "@" in email and len(password) >= 1:
                st.session_state.logged_in  = True
                st.session_state.user_email = email
                st.rerun()
            else:
                st.error("Please enter a valid email address.")
        st.markdown('<p style="font-size:10px;color:#2a4a6a;text-align:center;font-family:Share Tech Mono,monospace;margin-top:12px;">School Project — Not for public deployment</p>', unsafe_allow_html=True)

    st.stop()

# ─────────────────────────────────────────────────────────────
# MAIN APP (only reached after login)
# ─────────────────────────────────────────────────────────────
grid = st.session_state.grid

# ── Header ────────────────────────────────────────────────────
st.markdown(f"""
<div class="sim-header">
  <div style="display:flex;justify-content:space-between;align-items:center;">
    <div>
      <p class="sim-title">⚡ WASHINGTON SUBSTATION SIMULATOR</p>
      <p class="sim-subtitle">EMS BARRIO · LEGAZPI CITY, ALBAY · 69kV → 13.8kV · 20 MVA</p>
    </div>
    <div style="font-family:'Share Tech Mono',monospace;font-size:11px;color:#5a7a9a;text-align:right;">
      👤 {st.session_state.user_email}
    </div>
  </div>
</div>
""", unsafe_allow_html=True)

left, right = st.columns([3, 1])

# ─────────────────────────────────────────────────────────────
# SIDEBAR
# ─────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown('<p class="sec">🔧 Build Tools</p>', unsafe_allow_html=True)
    tools = {'house':'🏠  Place House','pole':'🔌  Place Pole','wire':'〰️  Draw Wire',
             'remove':'🗑️  Remove Node','rmwire':'✂️  Remove Wire'}
    for key, label in tools.items():
        if st.button(label, key=f'tool_{key}'):
            st.session_state.tool = key
            st.rerun()
    st.markdown(f'<div class="a-info" style="margin-top:6px;">Active: <b>{tools[st.session_state.tool]}</b></div>', unsafe_allow_html=True)

    # ── Customization ──────────────────────────────────────────
    st.markdown('<p class="sec">🔧 Customization</p>', unsafe_allow_html=True)

    # House wattage
    new_watts = st.slider("🏠 House Watt Usage", 100, 3000, st.session_state.house_watts, 50,
                          help="Higher wattage = more load on substation. Affects overload threshold.")
    if new_watts != st.session_state.house_watts:
        st.session_state.house_watts = new_watts

    # Wire length limit
    new_wlen = st.slider("〰️ Max Wire Length (px)", 80, 300, st.session_state.wire_length, 10,
                         help="Longer limit = houses can connect farther without a pole. Shorter = poles become essential.")
    if new_wlen != st.session_state.wire_length:
        st.session_state.wire_length = new_wlen
        grid.set_max_wire_length(new_wlen)

    st.markdown(f"""
    <div class="a-info" style="font-size:11px;">
      🏠 <b>{new_watts}W</b> per house<br>
      〰️ Max wire: <b>{new_wlen}px</b><br>
      🔌 Poles cut wire resistance by <b>50%</b> — use them to extend range and reduce voltage drop
    </div>""", unsafe_allow_html=True)

    # Edit individual house watts
    houses = [n for n,t in grid.node_types.items() if t=='house']
    if houses:
        st.markdown('<p class="sec" style="margin-top:10px;">🏠 Edit House Watts</p>', unsafe_allow_html=True)
        sel_house = st.selectbox("Select house", houses, key='sel_house')
        cur_w = grid.node_watts.get(sel_house, 500)
        new_w = st.number_input(f"Watts for {sel_house}", 50, 5000, cur_w, 50, key='hw')
        if st.button("Apply Watts", key='apply_watts'):
            grid.set_house_watts(sel_house, new_w)
            st.toast(f"✅ {sel_house} set to {new_w}W")
            st.rerun()

    # ── Simulate ───────────────────────────────────────────────
    st.markdown('<p class="sec">⚡ Simulate</p>', unsafe_allow_html=True)
    dtype = st.selectbox("Disaster Type", ['standard','typhoon','earthquake'],
        format_func=lambda x:{'standard':'⚡ Equipment Failure','typhoon':'🌀 Typhoon','earthquake':'🌍 Earthquake'}[x])
    intensity = st.slider("Intensity", 0.1, 1.0, 0.3, 0.05)

    c1,c2 = st.columns(2)
    with c1:
        if st.button("💥 Disaster"):
            st.session_state.sim_log = run_disaster(grid, intensity, dtype)
            st.session_state.show_analysis = False
            st.session_state.canvas_key += 1
            st.rerun()
    with c2:
        if st.button("📊 Analysis"):
            st.session_state.show_analysis = True
            st.rerun()

    c3,c4 = st.columns(2)
    with c3:
        if st.button("↩️ Undo"):
            ok, msg = grid.undo()
            st.session_state.canvas_key += 1
            st.toast(msg)
            st.rerun()
    with c4:
        if st.button("🔁 Reset"):
            st.session_state.grid = PowerGrid()
            st.session_state.grid.set_max_wire_length(st.session_state.wire_length)
            st.session_state.sim_log = []
            st.session_state.show_analysis = False
            st.session_state.canvas_key += 1
            st.rerun()

    if st.button("🚪 Log Out"):
        for k in list(st.session_state.keys()):
            del st.session_state[k]
        st.rerun()

    # ── Node list ──────────────────────────────────────────────
    st.markdown('<p class="sec">📋 Nodes</p>', unsafe_allow_html=True)
    si = {'powered':'🟢','offline':'🔴','overloaded':'🟠'}
    ti = {'substation':'⭐','pole':'♦️','house':'🏠'}
    for nid, ntype in grid.node_types.items():
        w = grid.node_watts.get(nid, 0)
        w_str = f" {w}W" if ntype == 'house' else ""
        v = grid.get_voltage_at(nid)
        v_str = f" {v/1000:.1f}kV" if ntype != 'substation' and grid.node_status.get(nid)=='powered' else ""
        st.markdown(
            f'<div class="node-item">{si.get(grid.node_status.get(nid,"offline"),"⚪")} '
            f'{ti.get(ntype,"•")} {nid}{w_str}{v_str}</div>',
            unsafe_allow_html=True)

# ─────────────────────────────────────────────────────────────
# CANVAS
# ─────────────────────────────────────────────────────────────
with left:
    st.markdown('<p class="sec">🗺️ Grid Canvas — Hover for coords · Use Manual Controls to place nodes</p>', unsafe_allow_html=True)

    # Serialize current grid state for JS — this is the ONLY source of truth
    grid_json    = json.dumps(grid.to_dict())
    tool         = st.session_state.tool
    show_ap      = json.dumps(st.session_state.show_analysis)
    aps_json     = json.dumps(grid.get_articulation_points())
    bridges_json = json.dumps([list(b) for b in grid.get_bridges()])

    canvas_html = f"""<!DOCTYPE html><html><head><style>
*{{margin:0;padding:0;box-sizing:border-box;}}
body{{background:#060c14;overflow:hidden;}}
#wrap{{position:relative;width:760px;height:500px;border:1px solid #1a2e4a;
  border-radius:12px;overflow:hidden;box-shadow:0 0 40px #00e5ff0d;}}
canvas{{display:block;cursor:crosshair;}}
#hud{{position:absolute;top:8px;left:8px;right:8px;display:flex;
  justify-content:space-between;pointer-events:none;gap:6px;}}
.pill{{background:#060c14dd;border:1px solid #1a2e4a;border-radius:16px;
  padding:4px 12px;font-size:10px;color:#5a7a9a;font-family:'Share Tech Mono',monospace;flex-shrink:0;}}
.pill b{{color:#00e5ff;}}
#tip{{position:absolute;display:none;pointer-events:none;z-index:10;
  background:#0b1420f0;border:1px solid #00e5ff44;border-radius:8px;
  padding:6px 12px;font-size:11px;color:#cdd9f0;font-family:'Share Tech Mono',monospace;
  box-shadow:0 0 12px #00e5ff22;max-width:180px;}}
#toast{{position:absolute;bottom:12px;left:50%;transform:translateX(-50%);
  background:#0b1420f0;border:1px solid #00e5ff44;border-radius:16px;
  padding:5px 18px;font-size:11px;color:#00e5ff;font-family:'Share Tech Mono',monospace;
  opacity:0;transition:opacity 0.25s;white-space:nowrap;pointer-events:none;}}
#toast.show{{opacity:1;}}
#toast.err{{color:#ff3d3d;border-color:#ff3d3d44;}}
</style></head><body>
<div id="wrap">
  <canvas id="c" width="760" height="500"></canvas>
  <div id="hud">
    <div class="pill">Tool: <b id="tl">—</b></div>
    <div class="pill">Coords: <b id="co">—</b></div>
    <div class="pill">Nodes:<b id="nc"> 0</b> &nbsp;Wires:<b id="wc"> 0</b></div>
  </div>
  <div id="tip"></div>
  <div id="toast" id="toast"></div>
</div>
<script>
const CW=760,CH=500;

// ── GRID DATA — sole source of truth, never mutated locally ──
const GRID={grid_json};
const TOOL="{tool}";
const SHOW_AP={show_ap};
const APS={aps_json};
const BRIDGES={bridges_json};

const canvas=document.getElementById('c');
const ctx=canvas.getContext('2d');
const tip=document.getElementById('tip');
const toastEl=document.getElementById('toast');
const tlEl=document.getElementById('tl');
const coEl=document.getElementById('co');
const ncEl=document.getElementById('nc');
const wcEl=document.getElementById('wc');

tlEl.textContent={{house:'🏠 House',pole:'🔌 Pole',wire:'〰 Wire',remove:'🗑 Remove',rmwire:'✂ Rm Wire'}}[TOOL]||TOOL;

let wireFrom=null,mx=0,my=0,animF=0,pulse=0,toastT;

function showToast(msg,err=false){{
  toastEl.textContent=msg;
  toastEl.className=err?'show err':'show';
  clearTimeout(toastT);
  toastT=setTimeout(()=>toastEl.className='',2000);
}}

// ── Send action to Streamlit ──────────────────────────────────
function sendAction(obj){{
  window.parent.postMessage({{
    isStreamlitMessage:true,
    type:'streamlit:setComponentValue',
    value:JSON.stringify(obj)
  }},'*');
}}

// ── Hit test ──────────────────────────────────────────────────
function hitNode(x,y){{
  const R={{substation:26,house:19,pole:15}};
  for(const n of GRID.nodes){{
    const r=R[n.type]||18,dx=x-n.x,dy=y-n.y;
    if(dx*dx+dy*dy<r*r) return n;
  }}
  return null;
}}

// ── Background ────────────────────────────────────────────────
function drawBG(){{
  ctx.fillStyle='#060c14';
  ctx.fillRect(0,0,CW,CH);
  // dot grid
  ctx.fillStyle='#1a2e4a55';
  for(let x=40;x<CW;x+=40)
    for(let y=40;y<CH;y+=40){{ctx.beginPath();ctx.arc(x,y,1,0,Math.PI*2);ctx.fill();}}
  // axis numbers
  ctx.font='9px Share Tech Mono,monospace';
  ctx.fillStyle='#1e3a5f';
  ctx.textAlign='center';
  for(let x=80;x<CW;x+=80) ctx.fillText(x,x,11);
  ctx.textAlign='right';
  for(let y=80;y<CH;y+=80) ctx.fillText(y,26,y+4);
  // vignette
  const v=ctx.createRadialGradient(CW/2,CH/2,120,CW/2,CH/2,460);
  v.addColorStop(0,'transparent');v.addColorStop(1,'#060c14bb');
  ctx.fillStyle=v;ctx.fillRect(0,0,CW,CH);
}}

// ── Edges ─────────────────────────────────────────────────────
function drawEdges(){{
  const nm={{}};for(const n of GRID.nodes) nm[n.id]=n;
  for(const e of GRID.edges){{
    const a=nm[e.from],b=nm[e.to];if(!a||!b)continue;
    const offline=a.status==='offline'||b.status==='offline';
    const isBr=BRIDGES.some(br=>(br[0]===e.from&&br[1]===e.to)||(br[1]===e.from&&br[0]===e.to));
    let col,glow,w;
    if(offline)         {{col='#1e3a5f';glow='transparent';w=1.5;}}
    else if(e.status==='overloaded'){{col='#ff3d3d';glow='#ff3d3d';w=3;}}
    else if(isBr&&SHOW_AP){{col='#ffc107';glow='#ffc107';w=2.5;}}
    else                {{col='#00e5ff';glow='#00e5ff';w=2;}}
    ctx.save();
    ctx.shadowColor=glow;ctx.shadowBlur=8;
    ctx.strokeStyle=col;ctx.lineWidth=w;
    ctx.beginPath();ctx.moveTo(a.x,a.y);ctx.lineTo(b.x,b.y);ctx.stroke();
    if(!offline){{
      const pr=pulse%1,px2=a.x+(b.x-a.x)*pr,py2=a.y+(b.y-a.y)*pr;
      ctx.fillStyle='#fff';ctx.shadowColor=col;ctx.shadowBlur=10;
      ctx.beginPath();ctx.arc(px2,py2,2.5,0,Math.PI*2);ctx.fill();
    }}
    ctx.restore();
  }}
}}

// ── Wire preview ──────────────────────────────────────────────
function drawPreview(){{
  if(!wireFrom) return;
  const nm={{}};for(const n of GRID.nodes) nm[n.id]=n;
  const s=nm[wireFrom];if(!s)return;
  ctx.save();
  ctx.strokeStyle=TOOL==='rmwire'?'#ff3d3d88':'#00e5ff88';
  ctx.lineWidth=2;ctx.setLineDash([6,6]);ctx.lineDashOffset=-(pulse*24);
  ctx.beginPath();ctx.moveTo(s.x,s.y);ctx.lineTo(mx,my);ctx.stroke();
  ctx.restore();
}}

// ── Substation — triangle ─────────────────────────────────────
function drawSubstation(n,p){{
  const x=n.x,y=n.y,r=23;
  const on=n.status==='powered',ol=n.status==='overloaded';
  ctx.save();
  if(on){{
    const g=ctx.createRadialGradient(x,y,r,x,y,r+14+p*7);
    g.addColorStop(0,'#ffc10730');g.addColorStop(1,'transparent');
    ctx.fillStyle=g;ctx.beginPath();ctx.arc(x,y,r+14+p*7,0,Math.PI*2);ctx.fill();
  }}
  ctx.beginPath();ctx.moveTo(x,y-r);ctx.lineTo(x+r*0.87,y+r*0.55);ctx.lineTo(x-r*0.87,y+r*0.55);ctx.closePath();
  const gf=ctx.createLinearGradient(x,y-r,x,y+r);
  if(on){{gf.addColorStop(0,'#ffd740');gf.addColorStop(1,'#ff8f00');}}
  else if(ol){{gf.addColorStop(0,'#ff6d00');gf.addColorStop(1,'#bf360c');}}
  else{{gf.addColorStop(0,'#263238');gf.addColorStop(1,'#0d1b2e');}}
  ctx.fillStyle=gf;ctx.fill();
  ctx.strokeStyle=on?'#ffc107':ol?'#ff3d3d':'#37474f';
  ctx.lineWidth=2;ctx.shadowColor=on?'#ffc107':ol?'#ff3d3d':'transparent';ctx.shadowBlur=12+p*8;ctx.stroke();
  ctx.shadowBlur=0;
  ctx.font='11px sans-serif';ctx.textAlign='center';ctx.textBaseline='middle';ctx.fillText('⚡',x,y+2);
  ctx.font='bold 8px Share Tech Mono,monospace';ctx.fillStyle=on?'#ffc107':'#5a7a9a';
  ctx.textBaseline='top';ctx.fillText('WASHINGTON SUB',x,y+r+5);
  ctx.restore();
}}

// ── House — rounded square ────────────────────────────────────
function drawHouse(n,p){{
  const x=n.x,y=n.y,r=16;
  const on=n.status==='powered',ol=n.status==='overloaded';
  const isAP=SHOW_AP&&APS.includes(n.id);
  ctx.save();
  if(on){{
    const g=ctx.createRadialGradient(x,y,r,x,y,r+12+p*5);
    g.addColorStop(0,'#00e5ff1a');g.addColorStop(1,'transparent');
    ctx.fillStyle=g;ctx.fillRect(x-r-14,y-r-14,(r+14)*2,(r+14)*2);
  }}
  const rr=5;
  ctx.beginPath();
  ctx.moveTo(x-r+rr,y-r);ctx.lineTo(x+r-rr,y-r);ctx.quadraticCurveTo(x+r,y-r,x+r,y-r+rr);
  ctx.lineTo(x+r,y+r-rr);ctx.quadraticCurveTo(x+r,y+r,x+r-rr,y+r);
  ctx.lineTo(x-r+rr,y+r);ctx.quadraticCurveTo(x-r,y+r,x-r,y+r-rr);
  ctx.lineTo(x-r,y-r+rr);ctx.quadraticCurveTo(x-r,y-r,x-r+rr,y-r);
  ctx.closePath();
  const gf=ctx.createLinearGradient(x,y-r,x,y+r);
  if(on){{gf.addColorStop(0,'#00b8d4');gf.addColorStop(1,'#006064');}}
  else if(ol){{gf.addColorStop(0,'#ff6d00');gf.addColorStop(1,'#bf360c');}}
  else{{gf.addColorStop(0,'#1a2e4a');gf.addColorStop(1,'#0d1b2e');}}
  ctx.fillStyle=gf;ctx.fill();
  ctx.strokeStyle=isAP?'#ff3d3d':on?'#00e5ff':'#37474f';
  ctx.lineWidth=isAP?2.5:1.5;
  ctx.shadowColor=isAP?'#ff3d3d':on?'#00e5ff':'transparent';ctx.shadowBlur=isAP?14:8+p*5;ctx.stroke();
  ctx.shadowBlur=0;
  ctx.font='12px sans-serif';ctx.textAlign='center';ctx.textBaseline='middle';
  ctx.fillText(n.status==='offline'?'🏚️':'🏠',x,y);
  // watts label
  if(n.watts){{
    ctx.font='7px Share Tech Mono,monospace';ctx.fillStyle=on?'#00e5ffaa':'#37474f';
    ctx.textBaseline='bottom';ctx.fillText(n.watts+'W',x,y-r+1);
  }}
  ctx.font='7px Share Tech Mono,monospace';ctx.fillStyle=on?'#00e5ff77':'#2a3f55';
  ctx.textBaseline='top';ctx.fillText(n.id,x,y+r+3);
  ctx.restore();
}}

// ── Pole — diamond ────────────────────────────────────────────
function drawPole(n,p){{
  const x=n.x,y=n.y,r=13;
  const on=n.status==='powered',ol=n.status==='overloaded';
  const isAP=SHOW_AP&&APS.includes(n.id);
  ctx.save();
  if(on){{
    const g=ctx.createRadialGradient(x,y,r,x,y,r+10+p*4);
    g.addColorStop(0,'#7c4dff1a');g.addColorStop(1,'transparent');
    ctx.fillStyle=g;ctx.beginPath();ctx.arc(x,y,r+10+p*4,0,Math.PI*2);ctx.fill();
  }}
  ctx.beginPath();ctx.moveTo(x,y-r);ctx.lineTo(x+r,y);ctx.lineTo(x,y+r);ctx.lineTo(x-r,y);ctx.closePath();
  const gf=ctx.createRadialGradient(x-3,y-3,2,x,y,r);
  if(on){{gf.addColorStop(0,'#b388ff');gf.addColorStop(1,'#4527a0');}}
  else if(ol){{gf.addColorStop(0,'#ff6d00');gf.addColorStop(1,'#bf360c');}}
  else{{gf.addColorStop(0,'#263238');gf.addColorStop(1,'#0d1b2e');}}
  ctx.fillStyle=gf;ctx.fill();
  ctx.strokeStyle=isAP?'#ff3d3d':on?'#7c4dff':'#37474f';
  ctx.lineWidth=isAP?2.5:1.5;
  ctx.shadowColor=isAP?'#ff3d3d':on?'#7c4dff':'transparent';ctx.shadowBlur=8+p*5;ctx.stroke();
  ctx.shadowBlur=0;
  ctx.font='9px sans-serif';ctx.textAlign='center';ctx.textBaseline='middle';ctx.fillText('🔌',x,y);
  ctx.font='7px Share Tech Mono,monospace';ctx.fillStyle=on?'#7c4dff88':'#2a3f55';
  ctx.textBaseline='top';ctx.fillText(n.id,x,y+r+3);
  ctx.restore();
}}

// ── Selection ring ────────────────────────────────────────────
function drawSelRing(n){{
  const R={{substation:30,house:22,pole:19}};
  ctx.save();
  ctx.strokeStyle='#00e5ff';ctx.lineWidth=2;
  ctx.setLineDash([4,4]);ctx.lineDashOffset=-(animF*0.5);
  ctx.shadowColor='#00e5ff';ctx.shadowBlur=10;
  ctx.beginPath();ctx.arc(n.x,n.y,R[n.type]||22,0,Math.PI*2);ctx.stroke();
  ctx.restore();
}}

// ── Render ────────────────────────────────────────────────────
function render(){{
  ctx.clearRect(0,0,CW,CH);
  drawBG();drawEdges();drawPreview();
  const p=(Math.sin(animF*0.05)+1)/2;
  // sort: substation last (on top)
  const sorted=[...GRID.nodes].sort((a,b)=>a.type==='substation'?1:-1);
  for(const n of sorted){{
    if(n.type==='substation')     drawSubstation(n,p);
    else if(n.type==='house')     drawHouse(n,p);
    else if(n.type==='pole')      drawPole(n,p);
    if(wireFrom===n.id)           drawSelRing(n);
  }}
  animF++;pulse+=0.008;
  ncEl.textContent=' '+GRID.nodes.filter(n=>n.type!=='substation').length;
  wcEl.textContent=' '+GRID.edges.length;
  requestAnimationFrame(render);
}}

// ── Click ─────────────────────────────────────────────────────
canvas.addEventListener('click',e=>{{
  const rect=canvas.getBoundingClientRect();
  const x=(e.clientX-rect.left)*(CW/rect.width);
  const y=(e.clientY-rect.top)*(CH/rect.height);
  const hit=hitNode(x,y);

  if(TOOL==='house'||TOOL==='pole'){{
    showToast('⚠️ Use Manual Controls panel to place nodes',true);
    return;
  }}
  else if(TOOL==='wire'){{
    if(!hit){{showToast('⚠️ Click on a node',true);return;}}
    if(!wireFrom){{wireFrom=hit.id;showToast('From: '+hit.id+' — now click end node');}}
    else{{
      if(wireFrom===hit.id){{showToast('⚠️ Same node — pick another',true);return;}}
      sendAction({{type:'wire_connect',from:wireFrom,to:hit.id}});
      showToast('✅ Wire: '+wireFrom+' → '+hit.id);
      wireFrom=null;
    }}
  }}
  else if(TOOL==='remove'){{
    if(!hit){{showToast('⚠️ Click a node',true);return;}}
    if(hit.id==='substation'){{showToast('🛡️ Cannot remove substation',true);return;}}
    sendAction({{type:'remove_node',nodeId:hit.id}});
    showToast('🗑️ Removing '+hit.id);
  }}
  else if(TOOL==='rmwire'){{
    if(!hit){{showToast('⚠️ Click a node endpoint',true);return;}}
    if(!wireFrom){{wireFrom=hit.id;showToast('✂️ End 1: '+hit.id+' — click other end');}}
    else{{
      sendAction({{type:'remove_wire',from:wireFrom,to:hit.id}});
      showToast('✂️ Removing wire '+wireFrom+' ↔ '+hit.id);
      wireFrom=null;
    }}
  }}
}});

// ── Mousemove ─────────────────────────────────────────────────
canvas.addEventListener('mousemove',e=>{{
  const rect=canvas.getBoundingClientRect();
  mx=(e.clientX-rect.left)*(CW/rect.width);
  my=(e.clientY-rect.top)*(CH/rect.height);
  coEl.textContent='('+Math.round(mx)+','+Math.round(my)+')';
  const hit=hitNode(mx,my);
  if(hit){{
    canvas.style.cursor='pointer';
    tip.style.display='block';
    tip.style.left=(e.clientX-rect.left+14)+'px';
    tip.style.top=(e.clientY-rect.top-14)+'px';
    const apStr=APS.includes(hit.id)?'<br><span style="color:#ff3d3d;font-size:10px;">⚠️ Articulation Point</span>':'';
    const wStr=hit.watts?'<br>Load: '+hit.watts+'W':'';
    tip.innerHTML='<b>'+hit.id+'</b><br>'+hit.type+' · '+hit.status+wStr+apStr;
  }}else{{canvas.style.cursor='crosshair';tip.style.display='none';}}
}});
canvas.addEventListener('mouseleave',()=>tip.style.display='none');

render();
</script></body></html>"""

    # ── Render canvas and receive action ──────────────────────
    action_json = components.html(canvas_html, height=520, scrolling=False)

    # ── Process canvas action ──────────────────────────────────
    if action_json and isinstance(action_json, str) and action_json != st.session_state.last_value:
        st.session_state.last_value = action_json
        try:
            act = json.loads(action_json)
            t   = act.get('type')
            if t == 'place':
                nid, msg = grid.add_node(act['x'], act['y'], act['nodeType'],
                                         watts=st.session_state.house_watts if act['nodeType']=='house' else None)
                st.toast(f"{'✅ Placed '+nid if nid else '❌ '+msg}")
                st.session_state.canvas_key += 1
                st.rerun()
            elif t == 'wire_connect':
                ok, msg = grid.add_wire(act['from'], act['to'])
                st.toast(f"{'✅' if ok else '❌'} {msg}")
                st.session_state.canvas_key += 1
                st.rerun()
            elif t == 'remove_node':
                ok, msg = grid.remove_node(act['nodeId'])
                st.toast(f"{'✅' if ok else '❌'} {msg}")
                st.session_state.canvas_key += 1
                st.rerun()
            elif t == 'remove_wire':
                ok, msg = grid.remove_wire(act['from'], act['to'])
                st.toast(f"{'✅' if ok else '❌'} {msg}")
                st.session_state.canvas_key += 1
                st.rerun()
        except Exception:
            pass

    # Legend
    st.markdown("""
    <div style="display:flex;gap:16px;flex-wrap:wrap;font-size:11px;color:#5a7a9a;
                font-family:'Share Tech Mono',monospace;padding:4px 2px;margin-top:2px;">
      <span>🔺 Triangle = Substation</span>
      <span>🟦 Rounded Square = House</span>
      <span>♦️ Diamond = Pole</span>
      <span style="color:#00e5ff">── Powered</span>
      <span style="color:#ff3d3d">── Overloaded · Red ring = AP</span>
      <span style="color:#ffc107">── Bridge</span>
    </div>""", unsafe_allow_html=True)

    # Fallback controls (collapsed)
    with st.expander("⚙️ Manual Controls", expanded=True):
        tl2=st.session_state.tool; nl=list(grid.graph.nodes())
        if tl2 in ('house','pole'):
            c1,c2=st.columns(2)
            with c1: px=st.number_input("X",0,760,380,10,key='px')
            with c2: py=st.number_input("Y",0,500,250,10,key='py')
            if st.button(f"Place {tl2.capitalize()}",key='mp'):
                nid,msg=grid.add_node(px,py,tl2,watts=st.session_state.house_watts if tl2=='house' else None)
                st.toast(f"{'✅ Placed '+nid if nid else '❌ '+msg}")
                st.session_state.canvas_key+=1; st.rerun()
        elif tl2=='wire':
            c1,c2=st.columns(2)
            with c1: wa=st.selectbox("From",nl,key='wa')
            with c2: wb=st.selectbox("To",[n for n in nl if n!=wa],key='wb')
            if st.button("Connect",key='mw'):
                ok,msg=grid.add_wire(wa,wb)
                st.toast(f"{'✅' if ok else '❌'} {msg}")
                st.session_state.canvas_key+=1; st.rerun()
        elif tl2=='remove':
            rem=[n for n in nl if n!='substation']
            if rem:
                rn=st.selectbox("Node",rem,key='rn')
                if st.button("Remove",key='mr'):
                    ok,msg=grid.remove_node(rn)
                    st.toast(f"{'✅' if ok else '❌'} {msg}")
                    st.session_state.canvas_key+=1; st.rerun()
        elif tl2=='rmwire':
            eds=list(grid.graph.edges())
            if eds:
                lbs=[f"{a} ↔ {b}" for a,b in eds]
                sel=st.selectbox("Wire",lbs,key='rw')
                if st.button("Remove Wire",key='mrw'):
                    idx=lbs.index(sel); ok,msg=grid.remove_wire(*eds[idx])
                    st.toast(f"{'✅' if ok else '❌'} {msg}")
                    st.session_state.canvas_key+=1; st.rerun()

# ─────────────────────────────────────────────────────────────
# RIGHT PANEL
# ─────────────────────────────────────────────────────────────
with right:
    lp   = (grid.get_total_load()/grid.get_capacity())*100
    pwr  = grid.get_powered_houses()
    tot  = grid.get_total_houses()
    sc   = grid.get_reliability_score()
    orph = grid.get_orphan_nodes()

    st.markdown('<p class="sec">📡 Live Status</p>', unsafe_allow_html=True)
    st.markdown(f"""
    <div style="text-align:center;margin-bottom:10px;">
      <div style="font-size:10px;color:#5a7a9a;text-transform:uppercase;letter-spacing:1px;">Reliability</div>
      <div class="score-num">{sc}/100</div>
      <div class="score-bar-bg"><div class="score-bar" style="width:{sc}%"></div></div>
    </div>
    <div style="display:flex;gap:6px;margin-bottom:6px;">
      <div class="metric-card"><div class="metric-val">{lp:.0f}%</div><div class="metric-lbl">Load</div></div>
      <div class="metric-card"><div class="metric-val">{pwr}/{tot}</div><div class="metric-lbl">Houses</div></div>
    </div>
    <div style="display:flex;gap:6px;margin-bottom:8px;">
      <div class="metric-card"><div class="metric-val">{grid.get_total_load()*1000:.1f}</div><div class="metric-lbl">kW</div></div>
      <div class="metric-card"><div class="metric-val">{len(orph)}</div><div class="metric-lbl">Offline</div></div>
    </div>""", unsafe_allow_html=True)

    if lp>100: st.markdown('<div class="a-danger">🔴 OVERLOAD — Cascade risk!</div>', unsafe_allow_html=True)
    elif lp>80: st.markdown('<div class="a-warn">🟠 High load — near capacity.</div>', unsafe_allow_html=True)
    else: st.markdown('<div class="a-ok">🟢 Grid operating normally.</div>', unsafe_allow_html=True)

    if orph: st.markdown(f'<div class="a-warn">⚠️ {len(orph)} unpowered:<br>'+'<br>'.join(f'• {o}' for o in orph)+'</div>', unsafe_allow_html=True)

    # ── PEC Violations (always shown) ────────────────────────────
    pec_viols = grid.get_pec_violations()
    st.markdown('<p class="sec">📋 PEC Compliance</p>', unsafe_allow_html=True)
    if not pec_viols:
        st.markdown('<div class="a-ok">✅ No PEC violations detected.</div>', unsafe_allow_html=True)
    else:
        danger = [v for v in pec_viols if v.startswith('🔴')]
        warn   = [v for v in pec_viols if v.startswith('🟠')]
        minor  = [v for v in pec_viols if v.startswith(('🟡','⚫','⚡'))]
        if danger:
            st.markdown('<div class="a-danger">'+'<br>'.join(danger)+'</div>', unsafe_allow_html=True)
        if warn:
            st.markdown('<div class="a-warn">'+'<br>'.join(warn)+'</div>', unsafe_allow_html=True)
        if minor:
            st.markdown('<div class="a-info">'+'<br>'.join(minor)+'</div>', unsafe_allow_html=True)

    if st.session_state.show_analysis:
        st.markdown('<p class="sec">🔍 Analysis</p>', unsafe_allow_html=True)
        aps=grid.get_articulation_points(); brs=grid.get_bridges()
        if aps: st.markdown(f'<div class="a-danger"><b>⚠️ {len(aps)} Critical Node(s):</b><br>'+'<br>'.join(f'• {a}' for a in aps)+'<br><small>Removing disconnects grid.</small></div>', unsafe_allow_html=True)
        else: st.markdown('<div class="a-ok">✅ No single points of failure.</div>', unsafe_allow_html=True)
        if brs: st.markdown(f'<div class="a-warn"><b>🌉 {len(brs)} Bridge(s):</b><br>'+'<br>'.join(f'• {b[0]} ↔ {b[1]}' for b in brs)+'</div>', unsafe_allow_html=True)
        if grid.has_cycles(): st.markdown('<div class="a-ok">🔁 Redundant paths — resilient!</div>', unsafe_allow_html=True)

# ─────────────────────────────────────────────────────────────
# DISASTER LOG
# ─────────────────────────────────────────────────────────────
if st.session_state.sim_log:
    st.markdown('<p class="sec">📟 Event Log</p>', unsafe_allow_html=True)
    st.markdown(f'<div class="log-box">{"<br>".join(st.session_state.sim_log)}</div>', unsafe_allow_html=True)

# ─────────────────────────────────────────────────────────────
# RISK REPORT
# ─────────────────────────────────────────────────────────────
st.markdown('<p class="sec">📊 Risk Ranking Report</p>', unsafe_allow_html=True)
report = generate_risk_report(grid)
if report:
    st.dataframe(pd.DataFrame(report), use_container_width=True, hide_index=True,
                 column_config={"Risk Level":st.column_config.TextColumn("Risk Level"),
                                "Risk Score":st.column_config.NumberColumn("Risk Score",format="%.1f")})
else:
    st.markdown('<div class="a-info">Add nodes and wires to see risk report.</div>', unsafe_allow_html=True)