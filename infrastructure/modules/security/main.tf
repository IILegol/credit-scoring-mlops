resource "yandex_vpc_security_group" "kubernetes_nodes" {
  name        = var.security_group_name
  description = "Security group for Kubernetes nodes"
  network_id  = var.network_id

  # Allow internal communication inside the Kubernetes subnet
  ingress {
    protocol       = "ANY"
    description    = "Allow traffic from the Kubernetes subnet"
    v4_cidr_blocks = [var.subnet_cidr]
  }

  # Allow outbound traffic for Kubernetes workloads
  egress {
    protocol       = "ANY"
    description    = "Allow outbound traffic"
    v4_cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "yandex_vpc_security_group" "kubernetes_master" {
  name        = "${var.security_group_name}-master"
  description = "Security group for Kubernetes master"
  network_id  = var.network_id

  ingress {
    protocol       = "TCP"
    description    = "Kubernetes API HTTPS"
    port           = 443
    v4_cidr_blocks = [var.subnet_cidr]
  }

  ingress {
    protocol       = "TCP"
    description    = "Kubernetes API"
    port           = 6443
    v4_cidr_blocks = [var.subnet_cidr]
  }

  egress {
    protocol       = "ANY"
    description    = "Allow outbound traffic"
    v4_cidr_blocks = ["0.0.0.0/0"]
  }
}