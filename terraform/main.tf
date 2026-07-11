terraform {
  required_version = ">= 1.6.0"
  required_providers {
    kubernetes = {
      source  = "hashicorp/kubernetes"
      version = "~> 2.32"
    }
    helm = {
      source  = "hashicorp/helm"
      version = "~> 2.15"
    }
  }
}

variable "namespace" {
  type    = string
  default = "mlops"
}

variable "replica_count" {
  type    = number
  default = 2
}

resource "kubernetes_namespace" "mlops" {
  metadata {
    name = var.namespace
  }
}

resource "helm_release" "ml_service" {
  name       = "ml-inference-service"
  namespace  = kubernetes_namespace.mlops.metadata[0].name
  chart      = "${path.module}/../helm/ml-service"
  set {
    name  = "replicaCount"
    value = var.replica_count
  }
}

output "deployed_namespace" {
  value = kubernetes_namespace.mlops.metadata[0].name
}
