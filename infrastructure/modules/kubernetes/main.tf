resource "yandex_iam_service_account" "cluster" {
  name        = "${var.cluster_name}-cluster-sa"
  description = "Service account for Kubernetes cluster"
  folder_id   = var.folder_id
}

resource "yandex_iam_service_account" "nodes" {
  name        = "${var.cluster_name}-node-sa"
  description = "Service account for Kubernetes nodes"
  folder_id   = var.folder_id
}

# Permissions for Kubernetes cluster service account
resource "yandex_resourcemanager_folder_iam_member" "cluster_agent" {
  folder_id = var.folder_id
  role      = "k8s.clusters.agent"
  member    = "serviceAccount:${yandex_iam_service_account.cluster.id}"
}

# Permissions for Kubernetes node service account
resource "yandex_resourcemanager_folder_iam_member" "node_puller" {
  folder_id = var.folder_id
  role      = "container-registry.images.puller"
  member    = "serviceAccount:${yandex_iam_service_account.nodes.id}"
}

resource "yandex_kubernetes_cluster" "this" {
  name        = var.cluster_name
  description = "Kubernetes cluster for credit scoring MLOps"
  network_id  = var.network_id

  master {
    version            = var.kubernetes_version
    public_ip          = true
    security_group_ids = [var.master_security_group_id]

    zonal {
      zone      = var.zone
      subnet_id = var.subnet_id
    }

    maintenance_policy {
      auto_upgrade = true

      maintenance_window {
        start_time = "03:00"
        duration   = "3h"
      }
    }
  }

  service_account_id      = yandex_iam_service_account.cluster.id
  node_service_account_id = yandex_iam_service_account.nodes.id

  depends_on = [
    yandex_resourcemanager_folder_iam_member.cluster_agent,
    yandex_resourcemanager_folder_iam_member.vpc_public_admin,
    yandex_resourcemanager_folder_iam_member.node_puller
  ]
}

# Permissions for public Kubernetes API
resource "yandex_resourcemanager_folder_iam_member" "vpc_public_admin" {
  folder_id = var.folder_id
  role      = "vpc.publicAdmin"
  member    = "serviceAccount:${yandex_iam_service_account.cluster.id}"
}

# CPU node group
resource "yandex_kubernetes_node_group" "cpu" {
  cluster_id  = yandex_kubernetes_cluster.this.id
  name        = "${var.cluster_name}-cpu"
  description = "CPU node group for credit scoring MLOps"

  version = var.kubernetes_version

  instance_template {
    platform_id = "standard-v3"

    resources {
      cores  = 2
      memory = 4
    }

    boot_disk {
      type = "network-ssd"
      size = 64
    }

    network_interface {
      subnet_ids         = [var.subnet_id]
      nat                = true
      security_group_ids = var.node_security_group_ids
    }
  }

  scale_policy {
    fixed_scale {
      size = 1
    }
  }

  allocation_policy {
    location {
      zone = var.zone
    }
  }

  deploy_policy {
    max_expansion   = 1
    max_unavailable = 1
  }

  maintenance_policy {
    auto_upgrade = true
    auto_repair  = true
  }
}

# GPU node group
resource "yandex_kubernetes_node_group" "gpu" {
  cluster_id  = yandex_kubernetes_cluster.this.id
  name        = "${var.cluster_name}-gpu"
  description = "GPU node group for machine learning workloads"

  version = var.kubernetes_version

  node_labels = {
    "node-type" = "gpu"
  }

  node_taints = [
    "nvidia.com/gpu=true:NoSchedule"
  ]

  instance_template {
    platform_id = "gpu-standard-v3"

    resources {
      cores  = 28
      memory = 119
      gpus   = 1
    }

    boot_disk {
      type = "network-ssd"
      size = 64
    }

    network_interface {
      subnet_ids         = [var.subnet_id]
      nat                = true
      security_group_ids = var.node_security_group_ids
    }

    gpu_settings {
      gpu_environment = "runc_drivers_cuda"
    }

    scheduling_policy {
      preemptible = true
    }
  }

  scale_policy {
    fixed_scale {
      size = 0
    }
  }

  allocation_policy {
    location {
      zone = var.zone
    }
  }

  deploy_policy {
    max_expansion   = 1
    max_unavailable = 1
  }

  maintenance_policy {
    auto_upgrade = true
    auto_repair  = true
  }
}
