"""Isolated demo fixtures and durable reconciliation queue."""

from alembic import op

revision = "001"
down_revision = None


def upgrade():
    op.execute("""
    CREATE TABLE demo_cases (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        quantity integer NOT NULL CHECK (quantity IN (950,1000)),
        email boolean NOT NULL,
        version integer NOT NULL DEFAULT 1
    );
    CREATE TABLE receipt_events (
        case_id uuid REFERENCES demo_cases(id),
        ref text,
        quantity integer NOT NULL CHECK (quantity > 0),
        PRIMARY KEY(case_id, ref)
    );
    CREATE TABLE runs (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        case_id uuid NOT NULL REFERENCES demo_cases(id),
        version integer NOT NULL,
        snapshot jsonb NOT NULL,
        result jsonb,
        created_at timestamptz NOT NULL DEFAULT now(),
        UNIQUE(case_id, version)
    );
    CREATE TABLE jobs (
        run_id uuid PRIMARY KEY REFERENCES runs(id),
        status text NOT NULL DEFAULT 'queued' CHECK(status IN ('queued','running','done','failed')),
        available_at timestamptz NOT NULL DEFAULT now(),
        attempts integer NOT NULL DEFAULT 0,
        lease_until timestamptz,
        lease_token uuid
    );
    CREATE INDEX jobs_ready ON jobs(available_at, run_id) WHERE status='queued';
    CREATE INDEX jobs_expired ON jobs(lease_until, run_id) WHERE status='running';
    """)


def downgrade():
    op.execute("DROP TABLE jobs, runs, receipt_events, demo_cases")
