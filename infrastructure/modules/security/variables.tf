variable "network_id" {
  description = "ID of the VPC network"
  type        = string
}

variable "subnet_cidr" {
  description = "CIDR block of the Kubernetes subnet"
  type        = string
}

variable "security_group_name" {
  description = "Name of the Kubernetes nodes security group"
  type        = string
}