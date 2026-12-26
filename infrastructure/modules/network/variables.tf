variable "network_name" {
  description = "Name of the VPC network"
  type        = string
}

variable "subnet_name" {
  description = "Name of the subnet"
  type        = string
}

variable "zone" {
  description = "Availability zone"
  type        = string
}

variable "cidr_block" {
  description = "IPv4 CIDR block for the subnet"
  type        = string
}