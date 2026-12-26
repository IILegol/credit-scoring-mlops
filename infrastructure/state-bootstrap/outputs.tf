output "state_bucket_name" {
  description = "Name of the bucket for Terraform remote state"
  value       = yandex_storage_bucket.terraform_state.bucket
}