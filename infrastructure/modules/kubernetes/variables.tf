variable "cluster_name" {
  description = "Name of the Kubernetes cluster"
  type        = string
}

variable "network_id" {
  description = "ID of the VPC network"
  type        = string
}

variable "subnet_id" {
  description = "ID of the subnet"
  type        = string
}

variable "zone" {
  description = "Availability zone"
  type        = string
}

variable "folder_id" {
  description = "Yandex Cloud folder ID"
  type        = string
}

variable "kubernetes_version" {
  description = "Kubernetes version"
  type        = string
}

variable "node_security_group_ids" {
  description = "Security group IDs assigned to Kubernetes nodes"
  type        = list(string)
}

variable "master_security_group_id" {
  description = "Security group ID assigned to Kubernetes master"
  type        = string
}