output "monitoring_namespace" {
  description = "Kubernetes namespace for monitoring"
  value       = var.monitoring_namespace
}

output "prometheus_retention_days" {
  description = "Prometheus metrics retention period"
  value       = var.prometheus_retention_days
}

output "grafana_admin_user" {
  description = "Grafana administrator username"
  value       = var.grafana_admin_user
}