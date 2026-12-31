terraform {
  required_version = ">= 1.9, < 2.0"
  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 4.30.0"
    }
  }
}
provider "azurerm" {
  features {}
  subscription_id                 = var.dev_subscription_id
  resource_provider_registrations = "none"
}
variable "dev_subscription_id" { type = string }
variable "location" {
  type    = string
  default = "eastus2"
}
variable "suffix" {
  type = string
  validation {
    condition     = can(regex("^[a-z0-9]{6,10}$", var.suffix))
    error_message = "Use 6 to 10 lowercase alphanumeric characters."
  }
}
locals {
  name = "aniintra-dev-${var.suffix}"
  tags = { environment = "dev", owner = "data", purpose = "synthetic" }
}
resource "azurerm_resource_group" "dev" {
  name     = local.name
  location = var.location
  tags     = local.tags
}
resource "azurerm_storage_account" "lake" {
  name                            = "anidev${var.suffix}"
  resource_group_name             = azurerm_resource_group.dev.name
  location                        = azurerm_resource_group.dev.location
  account_tier                    = "Standard"
  account_replication_type        = "LRS"
  account_kind                    = "StorageV2"
  is_hns_enabled                  = true
  min_tls_version                 = "TLS1_2"
  shared_access_key_enabled       = false
  allow_nested_items_to_be_public = false
  network_rules {
    default_action = "Deny"
    bypass         = ["AzureServices"]
  }
  tags = local.tags
}
resource "azurerm_storage_container" "landing" {
  name                  = "landing"
  storage_account_id    = azurerm_storage_account.lake.id
  container_access_type = "private"
}
resource "azurerm_databricks_access_connector" "dev" {
  name                = local.name
  resource_group_name = azurerm_resource_group.dev.name
  location            = azurerm_resource_group.dev.location
  identity { type = "SystemAssigned" }
  tags = local.tags
}
resource "azurerm_role_assignment" "landing" {
  scope                = azurerm_storage_container.landing.resource_manager_id
  role_definition_name = "Storage Blob Data Contributor"
  principal_id         = azurerm_databricks_access_connector.dev.identity[0].principal_id
}
resource "azurerm_databricks_workspace" "dev" {
  name                = local.name
  resource_group_name = azurerm_resource_group.dev.name
  location            = azurerm_resource_group.dev.location
  sku                 = "premium"
  custom_parameters { no_public_ip = true }
  tags = local.tags
}
output "workspace" { value = azurerm_databricks_workspace.dev.workspace_url }
output "connector_id" { value = azurerm_databricks_access_connector.dev.id }
output "landing_uri" { value = "abfss://landing@${azurerm_storage_account.lake.name}.dfs.core.windows.net/dev/" }
