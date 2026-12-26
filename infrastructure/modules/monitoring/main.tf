locals {
  monitoring_config = {
    prometheus = {
      enabled        = true
      retention_days = var.prometheus_retention_days
    }

    grafana = {
      enabled    = true
      admin_user = var.grafana_admin_user
    }

    loki = {
      enabled = true
    }
  }
}