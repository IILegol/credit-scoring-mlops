output "bucket_name" {
  description = "Object Storage bucket name"
  value       = yandex_storage_bucket.this.bucket
}

output "bucket_domain" {
  description = "Object Storage bucket domain"
  value       = yandex_storage_bucket.this.bucket_domain_name
}