"""Real Microsoft Foundry Responses API. No fake responses or model fallbacks."""
import os
from functools import lru_cache
from azure.ai.projects import AIProjectClient
from azure.identity import DefaultAzureCredential

@lru_cache(maxsize=1)
def project_client():
    endpoint = os.getenv('FOUNDRY_PROJECT_ENDPOINT')
    if not endpoint or 'YOUR_FOUNDRY' in endpoint:
        raise RuntimeError('Configure FOUNDRY_PROJECT_ENDPOINT in .env')
    return AIProjectClient(endpoint=endpoint, credential=DefaultAzureCredential())

def answer(system: str, user: str) -> str:
    model = os.getenv('AZURE_AI_MODEL_DEPLOYMENT_NAME')
    if not model:
        raise RuntimeError('Configure AZURE_AI_MODEL_DEPLOYMENT_NAME in .env')
    with project_client().get_openai_client() as client:
        result = client.responses.create(
            model=model,
            instructions=system,
            input=user,
            timeout=60.0,
        )
        if not result.output_text:
            raise RuntimeError('Foundry devolvió una respuesta sin texto')
        return result.output_text.strip()
