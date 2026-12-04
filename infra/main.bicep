@description('Globally unique Foundry resource name, lower-case letters, digits and hyphens.')
param foundryName string
@description('Foundry project name.')
param projectName string = 'a2a-enterprise'
@description('Cosmos DB account name (globally unique).')
param cosmosName string
@description('Azure region; verify Foundry model support and Cosmos DB serverless availability.')
param location string = resourceGroup().location

resource foundry 'Microsoft.CognitiveServices/accounts@2025-06-01' = {
  name: foundryName
  location: location
  kind: 'AIServices'
  sku: { name: 'S0' }
  identity: { type: 'SystemAssigned' }
  properties: {
    allowProjectManagement: true
    customSubDomainName: foundryName
    publicNetworkAccess: 'Enabled'
    disableLocalAuth: true
  }
}
resource project 'Microsoft.CognitiveServices/accounts/projects@2025-06-01' = {
  name: projectName
  parent: foundry
  location: location
  identity: { type: 'SystemAssigned' }
  properties: {
    displayName: 'A2A Enterprise Demo'
    description: 'Demo multiagente con A2A y Cosmos DB'
  }
}
resource cosmos 'Microsoft.DocumentDB/databaseAccounts@2024-05-15' = {
  name: cosmosName
  location: location
  kind: 'GlobalDocumentDB'
  properties: {
    databaseAccountOfferType: 'Standard'
    locations: [{ locationName: location, failoverPriority: 0 }]
    capabilities: [{ name: 'EnableServerless' }]
    publicNetworkAccess: 'Enabled'
    disableLocalAuth: false // Simplifies local demonstration; use Entra RBAC for production.
  }
}
resource database 'Microsoft.DocumentDB/databaseAccounts/sqlDatabases@2024-05-15' = {
  name: 'a2a-demo'
  parent: cosmos
  properties: { resource: { id: 'a2a-demo' } }
}
resource stateContainer 'Microsoft.DocumentDB/databaseAccounts/sqlDatabases/containers@2024-05-15' = {
  name: 'runs'
  parent: database
  properties: { resource: { id: 'runs', partitionKey: { paths: ['/tenant_id'], kind: 'Hash' } } }
}
output projectEndpoint string = 'https://${foundryName}.services.ai.azure.com/api/projects/${projectName}'
output cosmosEndpoint string = cosmos.properties.documentEndpoint
output foundryResourceName string = foundry.name
output cosmosAccountName string = cosmos.name
