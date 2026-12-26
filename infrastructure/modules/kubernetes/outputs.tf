output "cluster_id" {
  description = "Kubernetes cluster ID"
  value       = yandex_kubernetes_cluster.this.id
}

output "cluster_endpoint" {
  description = "Kubernetes cluster endpoint"
  value       = yandex_kubernetes_cluster.this.master[0].external_v4_endpoint
}

output "cpu_node_group_id" {
  description = "CPU node group ID"
  value       = yandex_kubernetes_node_group.cpu.id
}

output "gpu_node_group_id" {
  description = "GPU node group ID"
  value       = yandex_kubernetes_node_group.gpu.id
}