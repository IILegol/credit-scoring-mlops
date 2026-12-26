resource "yandex_storage_bucket" "terraform_state" {
  bucket = var.bucket_name

  versioning {
    enabled = true
  }
}