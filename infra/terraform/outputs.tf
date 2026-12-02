output "api_uri" {
  value = google_cloud_run_v2_service.api.uri
}

output "endpoints" {
  value = { for k, v in google_vertex_ai_endpoint.models : k => v.id }
}

output "dataset" {
  value = google_bigquery_dataset.payment_intelligence.dataset_id
}
