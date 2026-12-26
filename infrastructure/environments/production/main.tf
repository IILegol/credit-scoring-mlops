module "network" {
  source = "../../modules/network"

  network_name = "${var.project_name}-network"
  subnet_name  = "${var.project_name}-subnet"
  zone         = "ru-central1-a"
  cidr_block   = "10.20.0.0/24"
}

module "kubernetes" {
  node_security_group_ids  = [module.security.security_group_id]
  master_security_group_id = module.security.master_security_group_id
  source                   = "../../modules/kubernetes"

  cluster_name       = "${var.project_name}-cluster"
  network_id         = module.network.network_id
  subnet_id          = module.network.subnet_id
  zone               = "ru-central1-a"
  folder_id          = var.folder_id
  kubernetes_version = var.kubernetes_version
}

module "storage" {
  source = "../../modules/storage"

  bucket_name = "credit-scoring-mlops-production-storage"
}

module "monitoring" {
  source = "../../modules/monitoring"

  monitoring_namespace      = "monitoring"
  prometheus_retention_days = 30
  grafana_admin_user        = "admin"
}

module "security" {
  source = "../../modules/security"

  network_id          = module.network.network_id
  subnet_cidr         = "10.20.0.0/24"
  security_group_name = "${var.project_name}-kubernetes-sg"
}