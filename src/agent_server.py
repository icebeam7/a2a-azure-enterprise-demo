"""Three independent HTTP servers, each exposing real A2A v1 JSON-RPC + Agent Card."""
import argparse
import asyncio
from a2a.helpers import get_message_text, new_text_message
from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.events import EventQueue
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.routes import create_agent_card_routes, create_jsonrpc_routes
from a2a.server.tasks import InMemoryTaskStore
from a2a.types import AgentCapabilities, AgentCard, AgentInterface, AgentSkill
from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route
import uvicorn
from src.config import AGENTS
from src.llm import answer

PROMPTS = {
  'riesgos': 'Eres analista empresarial de riesgos. Analiza con criterio, detecta riesgos concretos, severidad y mitigaciones. No tomes decisiones vinculantes. Responde en español en 120 palabras máximo.',
  'cumplimiento': 'Eres analista de cumplimiento y privacidad. Señala preguntas de regulación, privacidad y controles a comprobar, sin inventar normativa aplicable ni presentar tu respuesta como asesoría jurídica. Responde en español en 120 palabras máximo.',
  'finanzas': 'Eres analista financiero. Evalúa costes, supuestos, ROI y riesgos económicos. No inventes cifras. Responde en español en 120 palabras máximo.'
}

class Specialist(AgentExecutor):
    def __init__(self, kind: str):
        self.kind = kind

    async def execute(self, context: RequestContext, event_queue: EventQueue):
        question = get_message_text(context.message)
        try:
            response = await asyncio.to_thread(answer, PROMPTS[self.kind], question)
        except Exception as exc:
            # Surface the failure explicitly; never fabricate a specialist opinion.
            response = f'ERROR_REAL_DE_FOUNDRY: {type(exc).__name__}: {exc}'
        await event_queue.enqueue_event(new_text_message(response))

    async def cancel(self, context: RequestContext, event_queue: EventQueue):
        raise NotImplementedError('La demo usa intercambios sincrónicos de mensaje único.')

def build_app(kind: str):
    spec = AGENTS[kind]
    card = AgentCard(
        name=f'Agente de {kind}', description=spec['description'], version='1.0.0',
        default_input_modes=['text/plain'], default_output_modes=['text/plain'],
        supported_interfaces=[AgentInterface(protocol_binding='JSONRPC', protocol_version='1.0', url=spec['url'] + '/')],
        capabilities=AgentCapabilities(streaming=False),
        skills=[AgentSkill(id=spec['skill'], name=spec['skill'], description=spec['description'],
                           tags=[kind, 'empresa', 'azure'], input_modes=['text/plain'], output_modes=['text/plain'])]
    )
    handler = DefaultRequestHandler(agent_executor=Specialist(kind), task_store=InMemoryTaskStore(), agent_card=card)
    routes = create_agent_card_routes(card) + create_jsonrpc_routes(handler, rpc_url='/')
    routes.append(Route('/health', lambda request: JSONResponse({'ok': True, 'agent': kind})))
    return Starlette(routes=routes)

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--agent', choices=AGENTS.keys(), required=True)
    args = parser.parse_args()
    uvicorn.run(build_app(args.agent), host='127.0.0.1', port=AGENTS[args.agent]['port'])
