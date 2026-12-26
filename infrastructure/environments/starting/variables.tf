variable "project_name" {
  description = "Name of the MLOps project"
  type        = string
  default     = "credit-scoring-mlops"
}

variable "folder_id" {
  description = "Yandex Cloud folder ID"
  type        = string
}

variable "kubernetes_version" {
  description = "Kubernetes version"
  type        = string
}