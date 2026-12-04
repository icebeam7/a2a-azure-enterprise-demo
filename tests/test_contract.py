import asyncio

from a2a.helpers import new_text_message
from a2a.types import SendMessageRequest, StreamResponse

from src import coordinator
from src.config import AGENTS

def test_specialists():
    assert set(AGENTS) == {'riesgos', 'cumplimiento', 'finanzas'}
    assert len({v['port'] for v in AGENTS.values()}) == 3

def test_skills():
    assert all(v['skill'] for v in AGENTS.values())

def test_call_agent_wraps_message_in_sdk_request(monkeypatch):
    class FakeClient:
        request = None
        context = None

        async def send_message(self, request, *, context=None):
            self.request = request
            self.context = context
            yield StreamResponse(message=new_text_message('respuesta'))

        async def close(self):
            pass

    client = FakeClient()

    async def fake_create_client(_url):
        return client

    monkeypatch.setattr(coordinator, 'create_client', fake_create_client)

    assert asyncio.run(coordinator.call_agent('riesgos', 'evaluar')) == 'respuesta'
    assert isinstance(client.request, SendMessageRequest)
    assert client.context.timeout == 75
