# AI Agents Day — A2A a escala empresarial en Azure

**Demo práctica para la charla De agentes aislados a ecosistemas inteligentes: comunicación A2A a escala empresarial en Azure**.

Repositorio reproducible con tres agentes especializados independientes (riesgos, cumplimiento y finanzas) que exponen **Agent Cards y endpoints JSON-RPC A2A 1.0**, consumen un **modelo real de Microsoft Foundry** y persisten resultados y auditoría en **Azure Cosmos DB for NoSQL**. La interfaz FastAPI permite ejecutar el flujo con botones.

> **Importante:** este ejemplo es educativo. Ejecutamos los servidores y la UI **localmente** para minimizar tiempo y coste; Foundry y Cosmos DB **sí son recursos reales de Azure**. **No** despliega Hosted Agents en Foundry ni los publica en Container Apps; las aplicaciones locales **no** son un servicio de producción. Las recomendaciones vienen de un modelo real, pero el escenario de conflicto se **inyecta de forma explícita** con fines docentes. El aislamiento demostrado es por clave de partición, **no una barrera completa de seguridad sin control de acceso**.

## Arquitectura

```mermaid
flowchart TD
  B[Browser / panel FastAPI :8000] --> O[Coordinador Python]
  O -->|HTTP GET Agent Cards| R[Registro dinámico: 3 URLs A2A]
  O -->|A2A 1.0 JSON-RPC| A[Agente de riesgos :8001]
  O -->|A2A 1.0 JSON-RPC| C[Agente cumplimiento :8002]
  O -->|A2A 1.0 JSON-RPC| F[Agente finanzas :8003]
  A -->|Responses API| M[Microsoft Foundry / deployment]
  C -->|Responses API| M
  F -->|Responses API| M
  O -->|Upsert y read por tenant_id| D[Azure Cosmos DB NoSQL]
```

### Recursos Azure

| Recurso | Cómo se crea | Para qué sirve |
|---|---|---|
| Microsoft Foundry / AIServices S0 | `infra/main.bicep` | Servicio de modelos |
| Foundry project | `infra/main.bicep` | Endpoint del proyecto |
| Modelo `gpt-4.1-mini` | `scripts/provision.sh` vía Azure CLI | Inferencia real del agente con Responses API |
| Azure Cosmos DB for NoSQL serverless | `infra/main.bicep` | Estado y auditoría |
| Base `a2a-demo`, contenedor `runs` | `infra/main.bicep` | Partición `/tenant_id` |

**Precios y cuota:** AIServices y Cosmos DB pueden generar cargos; las llamadas al modelo se facturan por tokens. Consulta disponibilidad de `gpt-4.1-mini`, su versión, **GlobalStandard**, cuotas y Cosmos serverless en tu región/subscripción antes de ejecutar. No se crea Redis porque para esta demo Cosmos DB basta para persistencia (Redis se puede añadir como caché en una extensión futura).

## Prerrequisitos

- Azure CLI reciente con extensión Bicep (`az bicep install`), sesión `az login` y permisos para crear recursos.
- Python **3.11 o 3.12**, `pip` y Bash (macOS, Linux o WSL).
- Suscripción con cuota para el modelo y permisos de **Foundry User** (o equivalente asignado) en el proyecto.
- Rol **Contributor** sobre RG para desplegar y permisos para registrar proveedores `Microsoft.CognitiveServices` y `Microsoft.DocumentDB` si hace falta.

## 1. Obtener y configurar el repo

```bash
az login
az account list -o table
az account set --subscription '<ID-de-tu-suscripcion>'
az account show -o table
az bicep install
az provider register --namespace Microsoft.CognitiveServices
az provider register --namespace Microsoft.DocumentDB
```

## 2. Aprovisionar infraestructura

Por defecto se usa `francecentral`; **no es garantía** de cuota/disponibilidad del modelo. Puedes cambiar la región. Los nombres incorporan un sufijo aleatorio; asegúrate de que son globalmente únicos.

```bash
export AZURE_LOCATION=francecentral
export AZURE_RESOURCE_GROUP=rg-a2a-enterprise-demo
export MODEL_NAME=gpt-4.1-mini
export MODEL_VERSION=2025-04-14  # ajustar si el catálogo indica otra versión
bash scripts/provision.sh
```

Este comando crea el RG, Foundry, proyecto y Cosmos DB con Bicep, despliega el modelo por CLI y genera `.env` con el endpoint de Foundry y el secreto local de Cosmos DB. **Nunca subas `.env` a Git**. Los servicios Azure pueden tardar en quedar disponibles aun después de que Azure Resource Manager confirme la creación.

### Ejecución CLI manual equivalente

```bash
export AZURE_RESOURCE_GROUP=rg-a2a-enterprise-demo
export AZURE_LOCATION=francecentral
export FOUNDRY_NAME=a2a-foundry-UNIQUE123
export COSMOS_NAME=a2a-cosmos-UNIQUE123
export PROJECT_NAME=a2a-enterprise

az group create -g "$AZURE_RESOURCE_GROUP" -l "$AZURE_LOCATION"
az deployment group create -g "$AZURE_RESOURCE_GROUP" \
  -f infra/main.bicep \
  -p foundryName="$FOUNDRY_NAME" cosmosName="$COSMOS_NAME" \
     projectName="$PROJECT_NAME" location="$AZURE_LOCATION"
az cognitiveservices account deployment create \
  -g "$AZURE_RESOURCE_GROUP" -n "$FOUNDRY_NAME" \
  --deployment-name gpt-4.1-mini \
  --model-name gpt-4.1-mini --model-version 2025-04-14 \
  --model-format OpenAI --sku-name GlobalStandard --sku-capacity 10
```

**Si falla el deployment del modelo:** primero verifica región, modelo, versión, SKU y cuota:

```bash
az cognitiveservices account list -g "$AZURE_RESOURCE_GROUP" -o table
az cognitiveservices account list-models -g "$AZURE_RESOURCE_GROUP" -n "$FOUNDRY_NAME" -o table
az cognitiveservices account deployment list -g "$AZURE_RESOURCE_GROUP" -n "$FOUNDRY_NAME" -o table
```

El comando de modelos puede variar según la versión de Azure CLI. Alternativamente verifica en Foundry Portal > Models y despliega un modelo compatible con Responses API; entonces actualiza `AZURE_AI_MODEL_DEPLOYMENT_NAME`.

### Permisos y autenticación

La implementación usa `DefaultAzureCredential` y `AIProjectClient.get_openai_client()` para Foundry (autenticación Entra, sin API key del modelo); `az login` permite trabajar localmente. **Foundry exige RBAC**, no basta con ser Contributor del RG para todas las operaciones del proyecto.

Si recibes 403, asigna **Foundry User** al usuario o identidad en el **proyecto** (desde Access control/IAM en Azure Portal). Para comprobar el ID y asignar por CLI, si tienes permiso de `Microsoft.Authorization/roleAssignments/write`:

```bash
PROJECT_NAME=a2a-enterprise

FOUNDRY_NAME=a2a-foundry-xxxxx # cambiar

PROJECT_ID=$(az cognitiveservices account project show \
  -g "$AZURE_RESOURCE_GROUP" \
  -n "$FOUNDRY_NAME" \
  --project-name "$PROJECT_NAME" \
  --query id -o tsv)

PRINCIPAL_ID=$(az ad signed-in-user show --query id -o tsv)

az role assignment create --assignee-object-id "$PRINCIPAL_ID" \
  --assignee-principal-type User --role 'Foundry User' --scope "$PROJECT_ID"
```

En algunos tenants el rol conserva temporalmente su nombre anterior, `Azure AI User`. Revisa el nombre disponible con `az role definition list --query "[?contains(roleName, 'Foundry') || contains(roleName, 'Azure AI')] .roleName" -o table`. Espera la propagación de RBAC antes de repetir la llamada.

Cosmos DB utiliza una **clave de cuenta solo para la demo local** (el script la escribe en `.env`). Para un entorno empresarial reemplázala por **Managed Identity + Cosmos DB data-plane RBAC**, Key Vault y endpoints privados, así como autenticación/autorización para cada endpoint A2A.

## 3. Entorno de Python

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
./.venv/bin/python -m pytest -q
```

No se han fijado versiones exactas en un lockfile; se limitan versiones mayores, porque los SDK evolucionan. En particular el repositorio está escrito para el **SDK oficial A2A 1.x**, que introdujo cambios incompatibles con 0.3. Si una nueva versión menor cambia APIs, instala la versión 1.x que se adapte al código o actualiza el repositorio. Antes de tu ponencia, valida el flujo completo en la versión y suscripción finales.

## 4. Ejecutar los 4 servicios

```bash
bash scripts/run_local.sh
```

Abre **http://127.0.0.1:8000**. Este script abre los tres servidores A2A (puertos 8001–8003) y el panel web (8000); Ctrl+C los detiene.

### Validaciones

En otro terminal:

```bash
curl http://127.0.0.1:8001/health
curl http://127.0.0.1:8002/health
curl http://127.0.0.1:8003/health
curl http://127.0.0.1:8001/.well-known/agent-card.json
curl http://127.0.0.1:8000/api/discover
```

Se muestra el **Agent Card real** publicado por el SDK (debe incluir el skill de evaluación de riesgos). El coordinador descubre los 3 servidores y utiliza `a2a.client.create_client()` para invocar A2A JSON-RPC; **no** hace llamadas Python directas a los agentes.

## 5. Recorrido de la demo (15 minutos)

1. **Agent Cards:** clic en «Descubrir Agent Cards». Muestra capacidades y endpoints reales.
2. **Llamadas A2A:** clic en «Ejecutar tres agentes por A2A». Verás tres respuestas generadas por el modelo de Foundry; la petición puede tardar según cuota.
3. **Persistencia:** clic en «Recuperar ejecución desde Cosmos DB». El documento se recupera mediante su ID y partition key.
4. **Conflicto:** clic en «Inyectar conflicto». Se agrega un conflicto **etiquetado como instrucción didáctica**; la política `compliance_veto` bloquea aprobación y exige revisión humana.
5. **Aislamiento:** cambia el tenant `empresa-a` por `empresa-b`, deja el mismo Run ID y presiona «Recuperar». El read point de Cosmos DB falla con 404. Esto **demuestra particionamiento**, pero un atacante con la clave maestra aún podría leer datos de otros tenants: agrega RBAC por tenant en producción.

Guion narrado en [`docs/DEMO_SCRIPT.md`](docs/DEMO_SCRIPT.md).

## 6. Estructura

```text
.
├── infra/main.bicep             # Foundry + proyecto + Cosmos NoSQL serverless
├── scripts/provision.sh         # Despliegue RG/Bicep/modelo y .env
├── scripts/run_local.sh         # Levanta 3 servidores A2A y UI
├── scripts/cleanup.sh           # Borra el RG con confirmación
├── src/config.py                # Skills/URLs del registro
├── src/llm.py                   # Llamadas reales Foundry Responses API
├── src/agent_server.py          # Agent Card y JSON-RPC A2A 1.0 por agente
├── src/coordinator.py           # Discovery + A2A + resolución
├── src/state.py                 # Persistencia real Cosmos DB
├── src/web.py                   # Dashboard con botones + API
├── tests/test_contract.py       # Validaciones locales básicas
├── docs/DEMO_SCRIPT.md          # Guion 15 min
├── .env.example
└── requirements.txt
```

## 7. Seguridad: qué cubre y qué NO cubre

- **Sí:** A2A real entre procesos independientes; Agent Cards; 3 inferencias reales; estado persistente; separación lógica por tenant; política de bloqueo al detectar el conflicto didáctico; trazas de aplicación.
- **No:** identidad/autenticación A2A, separación criptográfica entre tenants, validación de autorización por principal, Azure Monitor/Application Insights, Redis, cierre de red, despliegue managed hosting, tolerancia a fallos, sincronización multiwriter, transacciones distribuidas o pruebas de carga. **No presentes estos puntos como implementados.**
- En producción: habilitar autenticación entre agentes (OAuth/Entra), identidad gestionada, verificación de JWT y tenant, TLS, observabilidad, gestión de secretos, rate limiting, idempotencia, controles de concurrencia (ETags) y seguimiento de tareas duraderas.

## 8. Troubleshooting

| Problema | Acciones |
|---|---|
| `403 Forbidden` Foundry | Rol Foundry User/propagación, suscripción, identidad, recurso correcto |
| `DeploymentNotFound` | Model deployment name distinto de nombre del modelo, verificar en portal |
| `QuotaExceeded` | Revisar TPM/sku, reducir capacidad o cambiar región |
| Error SDK A2A | Confirmar `a2a-sdk` 1.x, rutas `/.well-known/agent-card.json`, ejecutar `pytest` |
| `404` al recuperar otro tenant | Esperado: lectura con partition key diferente |
| Cosmos 401 | Revalidar `COSMOS_KEY`, endpoint y `.env` |
| Cosmos `Conflict` | Revisa que la partición sea `/tenant_id` y el documento tenga `tenant_id` |
| `Connection refused` | Arrancar todos los servidores con `run_local.sh` y evitar puertos ocupados |

## 9. Eliminar costes

```bash
export AZURE_RESOURCE_GROUP=rg-a2a-enterprise-demo
bash scripts/cleanup.sh
```

El script requiere escribir `DELETE`. También elimina el historial/auditoría persistidos. El archivo `.env` debe eliminarse manualmente si ya no lo necesitas.

## Fuentes

- [Microsoft Learn: Design enterprise-scale agent communication with A2A](https://learn.microsoft.com/en-us/training/modules/aaai-design-enterprise-agent-communication-a2a/)
- [Microsoft Learn: Deploy Foundry resource with Bicep](https://learn.microsoft.com/en-us/azure/foundry/how-to/create-resource-template)
- [Microsoft Learn: Connect to an A2A agent endpoint](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/tools/agent-to-agent)
- [A2A Python 1.0 migration guide](https://github.com/a2aproject/a2a-python/blob/main/docs/migrations/v1_0/README.md)
- [Official A2A samples](https://github.com/a2aproject/a2a-samples/tree/main/samples/python/agents/helloworld)
- [Foundry SDK — AIProjectClient](https://learn.microsoft.com/en-us/python/api/azure-ai-projects/azure.ai.projects.aiprojectclient)
