#!/usr/bin/env bash
set -euo pipefail
: "${AZURE_RESOURCE_GROUP:=rg-a2a-enterprise-demo}"
echo "Will permanently delete ALL resources in resource group: $AZURE_RESOURCE_GROUP"
read -r -p 'Type DELETE to continue: ' confirm
[[ "$confirm" == 'DELETE' ]] || exit 1
az group delete -g "$AZURE_RESOURCE_GROUP" --yes --no-wait
