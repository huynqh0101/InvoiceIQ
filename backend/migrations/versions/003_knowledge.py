"""Add policy_documents table with GIN full-text search and optional pgvector."""

from alembic import op

revision = "003"
down_revision = "002"


def upgrade():
    op.execute("""
    CREATE TABLE policy_documents (
        id text PRIMARY KEY,
        title text NOT NULL,
        content text NOT NULL,
        embedding double precision[] NOT NULL,
        search_tsv tsvector GENERATED ALWAYS AS (
            to_tsvector('simple', coalesce(title, '') || ' ' || coalesce(content, ''))
        ) STORED,
        updated_at timestamptz NOT NULL DEFAULT now()
    );
    CREATE INDEX idx_policy_documents_tsv ON policy_documents USING GIN (search_tsv);
    """)
    op.execute("""
    DO $$
    BEGIN
        IF EXISTS (SELECT 1 FROM pg_available_extensions WHERE name = 'vector') THEN
            CREATE EXTENSION IF NOT EXISTS vector;
            ALTER TABLE policy_documents ADD COLUMN embedding_vec vector(64);
        END IF;
    END $$;
    """)


def downgrade():
    op.execute("DROP TABLE IF EXISTS policy_documents;")
