"""Local presenter dashboard; Azure resources are real, A2A transport is real."""
import uuid
from html import escape
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
from src.coordinator import discover, execute, inject_conflict
from src.state import load

app = FastAPI(title='AI Agents Day — A2A en Azure')

class RunInput(BaseModel):
    tenant_id: str = Field(pattern=r'^[a-zA-Z0-9_-]{2,40}$')
    request: str = Field(min_length=10, max_length=1500)

class RunKey(BaseModel):
    tenant_id: str = Field(pattern=r'^[a-zA-Z0-9_-]{2,40}$')
    run_id: str

@app.get('/', response_class=HTMLResponse)
def home():
    return HTML

@app.get('/api/discover')
async def api_discover():
    try:
        return await discover()
    except Exception as exc:
        raise HTTPException(503, str(exc)) from exc

@app.post('/api/run')
async def api_run(body: RunInput):
    try:
        return await execute(uuid.uuid4().hex, body.tenant_id, body.request)
    except Exception as exc:
        raise HTTPException(503, str(exc)) from exc

@app.post('/api/conflict')
def api_conflict(body: RunKey):
    try:
        return inject_conflict(body.tenant_id, body.run_id)
    except Exception as exc:
        raise HTTPException(400, str(exc)) from exc

@app.get('/api/runs/{tenant_id}/{run_id}')
def api_get(tenant_id: str, run_id: str):
    try:
        return load(tenant_id, run_id)
    except Exception:
        # Do not reveal whether the requested ID exists in another tenant.
        raise HTTPException(404, 'No existe la ejecución para este tenant')

HTML = r'''<!doctype html><html lang="es"><head><meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>AI Agents Day — A2A en Azure</title>
<style>
:root{color-scheme:dark;font-family:Inter,system-ui,Arial,sans-serif}body{background:#0b1220;color:#e5e7eb;max-width:1180px;margin:24px auto;padding:0 20px}
h1{font-size:30px;margin:10px 0}.subtitle{color:#93c5fd}.panel{background:#111c30;border:1px solid #293953;border-radius:14px;padding:20px;margin-top:18px}
button{border:0;border-radius:9px;padding:12px 17px;background:#2563eb;color:white;font-size:15px;font-weight:600;cursor:pointer;margin:4px 8px 4px 0}
button.secondary{background:#115e59}button.warning{background:#b45309}button:disabled{opacity:.5}
input,textarea{width:100%;padding:11px;background:#07101e;color:#f8fafc;border:1px solid #516179;border-radius:7px;box-sizing:border-box;font-size:15px}
textarea{min-height:84px}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:15px}.agent{border:1px solid #3b506b;border-radius:9px;padding:15px;background:#0a192b}
pre{white-space:pre-wrap;overflow-wrap:anywhere;line-height:1.55;background:#081324;border-radius:8px;padding:15px;max-height:450px;overflow:auto}
small,.muted{color:#9ca3af}.pill{display:inline-block;background:#19466a;padding:4px 10px;border-radius:999px;margin:3px}.steps{display:flex;gap:8px;flex-wrap:wrap}.step{background:#233450;padding:6px 12px;border-radius:8px}label{display:block;font-weight:600;margin:9px 0}
</style></head><body>
<div class="subtitle">Microsoft Foundry · Protocolo A2A 1.0 · Azure Cosmos DB</div>
<h1>De agentes aislados a ecosistemas inteligentes</h1>
<p class="muted">Tres servidores A2A reales · Modelo en Foundry · Estado en Cosmos DB · Interfaz para la demo</p>
<div class="steps"><span class="step">1 Descubrir</span><span class="step">2 Delegar</span><span class="step">3 Persistir</span><span class="step">4 Resolver conflicto</span><span class="step">5 Aislar tenant</span></div>
<section class="panel"><h2>1. Descubrimiento de agentes</h2><button onclick="discover()">Descubrir Agent Cards</button><div id="cards" class="grid"></div></section>
<section class="panel"><h2>2. Ejecución colaborativa A2A</h2>
<div class="grid"><div><label>Tenant</label><input id="tenant" value="empresa-a" /></div><div><label>Run ID (se rellena automáticamente)</label><input id="runId" placeholder="Se genera al ejecutar" /></div></div>
<label>Solicitud empresarial</label><textarea id="request">Nuestra empresa quiere desplegar un asistente de IA para atender solicitudes de clientes y consultar documentos internos. Evaluar riesgos, cumplimiento y costes antes de iniciar el piloto.</textarea>
<button onclick="run()">Ejecutar tres agentes por A2A</button><button class="secondary" onclick="reload()">Recuperar ejecución desde Cosmos DB</button>
<p id="status" class="muted">Listo.</p><div id="opinions" class="grid"></div></section>
<section class="panel"><h2>3. Conflictos, políticas y auditoría</h2>
<p class="muted">El conflicto se inyecta explícitamente con fines didácticos; las opiniones anteriores sí provienen de Foundry.</p>
<button class="warning" onclick="conflict()">Inyectar conflicto de ejemplo y aplicar política</button>
<pre id="resolution">Sin resolución.</pre></section>
<section class="panel"><h2>4. Aislamiento por tenant</h2><p class="muted">Cambia el tenant a <code>empresa-b</code>, conserva el Run ID y presiona Recuperar. La lectura particionada de Cosmos DB deberá fallar.</p></section>
<section class="panel"><h2>Traza y documento persistido</h2><pre id="raw">Aquí aparecerán eventos, recomendaciones y auditoría.</pre></section>
<script>
const el=id=>document.getElementById(id);
function safe(s){return String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));}
async function api(url, opts){const r=await fetch(url,opts);const body=await r.json();if(!r.ok)throw Error(body.detail||'Error HTTP '+r.status);return body;}
function show(run){el('runId').value=run.id;el('status').textContent='Estado: '+run.status+' | Tenant: '+run.tenant_id;
el('opinions').innerHTML=(run.events||[]).map(e=>'<div class="agent"><h3>'+safe(e.agent)+' · '+safe(e.status)+'</h3><div>'+safe(e.detail).replace(/\n/g,'<br>')+'</div></div>').join('');
el('resolution').textContent=run.resolution+(run.conflict?'\n\n'+JSON.stringify(run.conflict,null,2):'');el('raw').textContent=JSON.stringify(run,null,2);}
async function discover(){el('status').textContent='Consultando Agent Cards reales...';try{let d=await api('/api/discover');el('cards').innerHTML=Object.entries(d).map(([k,v])=>'<div class="agent"><h3>'+safe(v.name)+'</h3><p>'+safe(v.endpoint)+'</p><p>'+v.skills.map(x=>'<span class="pill">'+safe(x.id)+'</span>').join('')+'</p></div>').join('');el('status').textContent='Descubrimiento completo.';}catch(e){el('status').textContent='ERROR: '+e.message;}}
async function run(){el('status').textContent='Invocando agentes reales...';try{let d=await api('/api/run',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({tenant_id:el('tenant').value,request:el('request').value})});show(d);}catch(e){el('status').textContent='ERROR: '+e.message;}}
async function conflict(){try{let d=await api('/api/conflict',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({tenant_id:el('tenant').value,run_id:el('runId').value})});show(d);}catch(e){el('status').textContent='ERROR: '+e.message;}}
async function reload(){try{let d=await api('/api/runs/'+encodeURIComponent(el('tenant').value)+'/'+encodeURIComponent(el('runId').value));show(d);}catch(e){el('status').textContent='ERROR: '+e.message;}}
</script></body></html>'''
