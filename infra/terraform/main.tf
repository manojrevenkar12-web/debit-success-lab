# Payment-intelligence stack on Google Cloud: BigQuery for features and decisions, Vertex AI endpoints for the
# three models, Pub/Sub for failed-collection events, and the decision API on Cloud Run.

resource "google_service_account" "api" {
  account_id   = "debit-success-api"
  display_name = "Retry and mandate decision API"
}

resource "google_service_account" "pipelines" {
  account_id   = "debit-success-pipelines"
  display_name = "Vertex AI training pipelines"
}

resource "google_bigquery_dataset" "payment_intelligence" {
  dataset_id    = "payment_intelligence"
  location      = "EU"
  description   = "Features, model decisions and outcomes for retries, failure prediction and payer fraud"
  friendly_name = "Payment intelligence"
}

resource "google_bigquery_table" "decisions" {
  dataset_id          = google_bigquery_dataset.payment_intelligence.dataset_id
  table_id            = "decisions"
  deletion_protection = true
  time_partitioning {
    type  = "DAY"
    field = "decided_at"
  }
  clustering = ["model", "decision"]
  schema = jsonencode([
    { name = "decided_at", type = "TIMESTAMP", mode = "REQUIRED" },
    { name = "model", type = "STRING", mode = "REQUIRED" },
    { name = "model_version", type = "STRING", mode = "REQUIRED" },
    { name = "subject_id", type = "STRING", mode = "REQUIRED" },
    { name = "decision", type = "STRING", mode = "REQUIRED" },
    { name = "score", type = "FLOAT64", mode = "NULLABLE" },
    { name = "outcome", type = "STRING", mode = "NULLABLE", description = "Filled when the result is known: paid, failed, claim" },
  ])
}

resource "google_bigquery_dataset_iam_member" "pipelines_editor" {
  dataset_id = google_bigquery_dataset.payment_intelligence.dataset_id
  role       = "roles/bigquery.dataEditor"
  member     = "serviceAccount:${google_service_account.pipelines.email}"
}

resource "google_bigquery_dataset_iam_member" "api_writer" {
  dataset_id = google_bigquery_dataset.payment_intelligence.dataset_id
  role       = "roles/bigquery.dataEditor"
  member     = "serviceAccount:${google_service_account.api.email}"
}

resource "google_project_iam_member" "api_jobs" {
  project = var.project
  role    = "roles/bigquery.jobUser"
  member  = "serviceAccount:${google_service_account.api.email}"
}

resource "google_project_iam_member" "api_predict" {
  project = var.project
  role    = "roles/aiplatform.user"
  member  = "serviceAccount:${google_service_account.api.email}"
}

resource "google_project_iam_member" "pipelines_vertex" {
  project = var.project
  role    = "roles/aiplatform.user"
  member  = "serviceAccount:${google_service_account.pipelines.email}"
}

resource "google_vertex_ai_endpoint" "models" {
  for_each     = toset(["failure-predictor", "retry-timing", "payer-fraud"])
  name         = each.key
  display_name = each.key
  location     = var.region
  region       = var.region
  description  = "Online endpoint for ${each.key}"
}

resource "google_pubsub_topic" "failed_collections" {
  name                       = "failed-collections"
  message_retention_duration = "604800s"
}

resource "google_pubsub_topic" "failed_collections_dlq" {
  name = "failed-collections-dlq"
}

resource "google_pubsub_subscription" "retry_planner" {
  name                 = "retry-planner"
  topic                = google_pubsub_topic.failed_collections.id
  ack_deadline_seconds = 60
  push_config {
    push_endpoint = "${google_cloud_run_v2_service.api.uri}/v1/events/failed-collection"
    oidc_token {
      service_account_email = google_service_account.api.email
    }
  }
  dead_letter_policy {
    dead_letter_topic     = google_pubsub_topic.failed_collections_dlq.id
    max_delivery_attempts = 5
  }
}

resource "google_cloud_run_v2_service" "api" {
  name     = "debit-success-api"
  location = var.region
  ingress  = "INGRESS_TRAFFIC_INTERNAL_ONLY"
  template {
    service_account = google_service_account.api.email
    scaling {
      min_instance_count = 2
      max_instance_count = 40
    }
    containers {
      image = var.image
      ports {
        container_port = 8080
      }
      resources {
        limits = { cpu = "2", memory = "2Gi" }
      }
      startup_probe {
        http_get {
          path = "/healthz"
        }
      }
    }
  }
}
