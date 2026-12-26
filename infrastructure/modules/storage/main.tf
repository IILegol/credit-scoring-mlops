resource "yandex_storage_bucket" "this" {
  bucket = var.bucket_name

  versioning {
    enabled = true
  }
}