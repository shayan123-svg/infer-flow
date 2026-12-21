-- InferFlow local PostgreSQL bootstrap.
-- Runs once, only when the postgres_data volume is empty.
-- pgvector powers Phase 9 semantic-cache embeddings; exact cache uses Redis.
CREATE EXTENSION IF NOT EXISTS vector;
