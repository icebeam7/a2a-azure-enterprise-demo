#!/usr/bin/env bash
set -euo pipefail
: "${AZURE_LOCATION:=eastus2}"
: "${AZURE_RESOURCE_GROUP:=rg-a2a-enterprise-demo}"
SUFFIX="${SUFFIX:-$(openssl rand -hex 3)}"
: "${FOUNDRY_NAME:=a2a-foundry-${SUFFIX}}"
: "${COSMOS_NAME:=a2a-cosmos-${SUFFIX}}"
: "${PROJECT_NAME:=a2a-enterprise}"
echo "[1/5] Login and subscription: choose your desired subscription beforehand with az account set"
az account show --query '{name:name,id:id}' -o table
az group create -g "$AZURE_RESOURCE_GROUP" -l "$AZURE_LOCATION" -o none
echo '[2/5] Foundry, Foundry project and serverless Cosmos DB'
az deployment group create -g "$AZURE_RESOURCE_GROUP" -f infra/main.bicep \
  -p foundryName="$FOUNDRY_NAME" projectName="$PROJECT_NAME" cosmosName="$COSMOS_NAME" location="$AZURE_LOCATION" -o none
printf '[3/5] Deploy model (availability/quota must be checked for region)\n'
: "${MODEL_NAME:=gpt-4.1-mini}"
: "${MODEL_VERSION:=2025-04-14}"
az cognitiveservices account deployment create \
  -g "$AZURE_RESOURCE_GROUP" -n "$FOUNDRY_NAME" \
  --deployment-name "$MODEL_NAME" --model-name "$MODEL_NAME" \
  --model-version "$MODEL_VERSION" --model-format OpenAI \
  --sku-name GlobalStandard --sku-capacity 10
printf '[4/5] Generate local environment file (contains a COSMOS KEY; never commit)\n'
COSMOS_KEY=$(az cosmosdb keys list -g "$AZURE_RESOURCE_GROUP" -n "$COSMOS_NAME" --type keys --query primaryMasterKey -o tsv)
cat > .env <<EOT
FOUNDRY_PROJECT_ENDPOINT=https://${FOUNDRY_NAME}.services.ai.azure.com/api/projects/${PROJECT_NAME}
AZURE_AI_MODEL_DEPLOYMENT_NAME=${MODEL_NAME}
COSMOS_ENDPOINT=https://${COSMOS_NAME}.documents.azure.com:443/
COSMOS_KEY=${COSMOS_KEY}
COSMOS_DATABASE=a2a-demo
COSMOS_CONTAINER=runs
A2A_RISK_URL=http://127.0.0.1:8001
A2A_COMPLIANCE_URL=http://127.0.0.1:8002
A2A_FINANCE_URL=http://127.0.0.1:8003
A2A_UI_PORT=8000
EOT
chmod 600 .env
printf '[5/5] Give your signed-in principal access to Foundry (existing permissions may already suffice)\n'
echo "If you get HTTP 403, follow the role assignment steps in README.md."
echo "PROJECT ENDPOINT: https://${FOUNDRY_NAME}.services.ai.azure.com/api/projects/${PROJECT_NAME}"
echo 'READY: create venv and run scripts/run_local.sh.'
