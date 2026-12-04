"""Real Azure Cosmos DB persistence, partitioned by tenant_id."""
import os
from datetime import datetime, timezone
from functools import lru_cache
from azure.cosmos import CosmosClient

@lru_cache(maxsize=1)
def container():
    endpoint = os.getenv('COSMOS_ENDPOINT', '')
    key = os.getenv('COSMOS_KEY', '')
    if not endpoint or 'YOUR_COSMOS' in endpoint or not key or 'REPLACE_' in key:
        raise RuntimeError('Configura COSMOS_ENDPOINT y COSMOS_KEY en .env')
    client = CosmosClient(endpoint, credential=key)
    return client.get_database_client(os.getenv('COSMOS_DATABASE', 'a2a-demo')).get_container_client(os.getenv('COSMOS_CONTAINER', 'runs'))

def save(run: dict):
    run = {**run, 'updated_at': datetime.now(timezone.utc).isoformat()}
    container().upsert_item(run)
    return run

def load(tenant_id: str, run_id: str):
    # Scoped point read: Cosmos requires matching partition key.
    return container().read_item(item=run_id, partition_key=tenant_id)
