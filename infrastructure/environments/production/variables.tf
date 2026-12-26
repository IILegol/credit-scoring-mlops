variable "project_name" {
  description = "Name of the production MLOps project"
  type        = string
  default     = "credit-scoring-mlops-production"
}

variable "folder_id" {
  description = "Yandex Cloud folder ID"
  type        = string
}

variable "kubernetes_version" {
  description = "Kubernetes version"
  type        = string
}