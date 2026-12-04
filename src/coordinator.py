"""A2A discovery, calls, state and deterministic resolution (no hidden mock LLM)."""
import asyncio
import uuid
import httpx
from a2a.client import ClientCallContext, create_client
from a2a.helpers import new_text_message, get_stream_response_text
from a2a.types import Role, SendMessageRequest
from src.config import AGENTS
from src.state import save, load

async def discover():
    cards = {}
    async with httpx.AsyncClient(timeout=12) as http:
        for name, info in AGENTS.items():
            url = info['url'].rstrip('/') + '/.well-known/agent-card.json'
            response = await http.get(url)
            response.raise_for_status()
            card = response.json()
            cards[name] = {'name': card.get('name'), 'skills': card.get('skills', []), 'endpoint': info['url'], 'card': card}
    return cards

async def call_agent(name: str, question: str):
    """Use official A2A SDK client to exchange a real remote message."""
    client = await create_client(AGENTS[name]['url'])
    pieces = []
    try:
        request = SendMessageRequest(
            message=new_text_message(question, role=Role.ROLE_USER)
        )
        async for chunk in client.send_message(
            request, context=ClientCallContext(timeout=75)
        ):
            if chunk.HasField('message'):
                pieces.append(get_stream_response_text(chunk))
            elif chunk.HasField('artifact_update'):
                pieces.append(get_stream_response_text(chunk))
            elif chunk.HasField('task'):
                pieces.append(get_stream_response_text(chunk))
        output = '\n'.join(x for x in pieces if x).strip()
        if not output:
            raise RuntimeError(f'{name} no devolvió texto A2A')
        if output.startswith('ERROR_REAL_DE_FOUNDRY:'):
            raise RuntimeError(output)
        return output
    finally:
        if hasattr(client, 'close'):
            await client.close()

async def execute(run_id: str, tenant: str, request: str):
    cards = await discover()  # dynamic capability discovery
    specialists = ['riesgos', 'cumplimiento', 'finanzas']
    results = await asyncio.gather(*(call_agent(name, f'Contexto del tenant: {tenant}. Solicitud: {request}. No uses información de otros tenants.') for name in specialists), return_exceptions=True)
    events = []
    opinions = {}
    for name, result in zip(specialists, results):
        if isinstance(result, BaseException):
            events.append({'agent': name, 'status': 'error', 'detail': str(result)})
        else:
            opinions[name] = result
            events.append({'agent': name, 'status': 'completed', 'detail': result})
    if len(opinions) != len(specialists):
        status = 'incomplete'
        resolution = 'Un agente no respondió: no se aprobó ninguna decisión.'
    else:
        status = 'review_pending'
        resolution = 'Resultados recibidos. Revisión humana requerida para aprobar.'
    run = {'id': run_id, 'tenant_id': tenant, 'request': request, 'status': status,
           'discoveries': {k: {'name': v['name'], 'skills': [x.get('id') for x in v['skills']]} for k,v in cards.items()},
           'opinions': opinions, 'events': events, 'resolution': resolution, 'conflict': None,
           'audit': [{'type': 'agent_results', 'status': status}]}
    return save(run)

def inject_conflict(tenant: str, run_id: str):
    """Explicit instructional scenario; never passed off as actual LLM output."""
    run = load(tenant, run_id)
    if run['status'] == 'incomplete':
        raise ValueError('No puedes demostrar el conflicto si falló un agente real')
    run['conflict'] = {
       'type': 'injected_training_scenario', 'source': 'SIMULACIÓN EXPLÍCITA DE CONFLICTO, NO OPINIÓN DEL MODELO',
       'recommendation_finance': 'Aprobar de inmediato',
       'recommendation_compliance': 'Detener hasta completar evaluación de privacidad'
    }
    run['resolution'] = 'Política: bloquear aprobación automática cuando cumplimiento exige revisión. Escalar a una persona responsable.'
    run['status'] = 'blocked_for_human_review'
    run['audit'].append({'type': 'conflict_detected', 'policy': 'compliance_veto', 'decision': 'escalate'})
    return save(run)
