output "security_group_id" {
  description = "ID of the Kubernetes nodes security group"
  value       = yandex_vpc_security_group.kubernetes_nodes.id
}

output "master_security_group_id" {
  description = "ID of the Kubernetes master security group"
  value       = yandex_vpc_security_group.kubernetes_master.id
}