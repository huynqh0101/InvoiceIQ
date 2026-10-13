"""Separate authenticated invoice records from the original sandbox."""

from alembic import op

revision = "002"
down_revision = "001"


def upgrade():
    op.execute("""
    CREATE TABLE sessions (
        digest text PRIMARY KEY, actor text NOT NULL, expires_at timestamptz NOT NULL
    );
    CREATE TABLE cases (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(), created_at timestamptz NOT NULL DEFAULT now(),
        file_hash text NOT NULL UNIQUE, pdf bytea NOT NULL,
        fields jsonb NOT NULL, errors jsonb NOT NULL,
        state text NOT NULL CHECK(state IN ('new','manual','review','waiting','processing','submitted','returned','closed')),
        reason text NOT NULL DEFAULT '', duplicate_of uuid REFERENCES cases,
        version int NOT NULL DEFAULT 1, confirmed boolean NOT NULL DEFAULT false,
        current_run_id uuid, received_extra boolean NOT NULL DEFAULT false
    );
    CREATE TABLE invoice_keys (
        supplier text, series text, number text, owner_id uuid NOT NULL REFERENCES cases,
        PRIMARY KEY(supplier,series,number)
    );
    CREATE TABLE po_claims (
        supplier text, po text, owner_id uuid NOT NULL REFERENCES cases,
        PRIMARY KEY(supplier,po)
    );
    CREATE TABLE invoice_revisions (
        case_id uuid REFERENCES cases, version int, fields jsonb NOT NULL,
        actor text NOT NULL, reason text NOT NULL, PRIMARY KEY(case_id,version)
    );
    ALTER TABLE runs ALTER COLUMN case_id DROP NOT NULL,
        ADD COLUMN invoice_case_id uuid REFERENCES cases,
        ADD CONSTRAINT one_owner CHECK(num_nonnulls(case_id,invoice_case_id)=1),
        ADD UNIQUE(invoice_case_id,version), ADD UNIQUE(invoice_case_id,id);
    ALTER TABLE cases ADD FOREIGN KEY(id,current_run_id) REFERENCES runs(invoice_case_id,id);
    CREATE TABLE decisions (
        case_id uuid, submitted_version int, run_id uuid NOT NULL,
        actor text NOT NULL, action text NOT NULL CHECK(action IN ('return','close')),
        reason text NOT NULL, CHECK(action <> 'return' OR length(trim(reason))>0),
        PRIMARY KEY(case_id,submitted_version),
        FOREIGN KEY(case_id,run_id) REFERENCES runs(invoice_case_id,id)
    );
    CREATE TABLE audit_events (
        id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, case_id uuid NOT NULL REFERENCES cases,
        version int NOT NULL, actor text NOT NULL, action text NOT NULL, reason text NOT NULL,
        created_at timestamptz NOT NULL DEFAULT clock_timestamp()
    );
    CREATE INDEX audit_case ON audit_events(case_id,id);
    CREATE TABLE tool_calls (
        run_id uuid REFERENCES runs, slot int CHECK(slot BETWEEN 1 AND 6),
        tool text NOT NULL, created_at timestamptz DEFAULT clock_timestamp(),
        PRIMARY KEY(run_id,slot)
    );
    CREATE TABLE requests (
        actor text, key text, digest text NOT NULL, response jsonb NOT NULL,
        PRIMARY KEY(actor,key)
    );
    """)


def downgrade():
    op.execute("""
    DROP TABLE requests,tool_calls,audit_events,decisions,invoice_revisions,po_claims,invoice_keys;
    ALTER TABLE cases DROP CONSTRAINT cases_id_current_run_id_fkey;
    DELETE FROM jobs WHERE run_id IN (SELECT id FROM runs WHERE invoice_case_id IS NOT NULL);
    DELETE FROM runs WHERE invoice_case_id IS NOT NULL;
    ALTER TABLE runs DROP COLUMN invoice_case_id, ALTER COLUMN case_id SET NOT NULL;
    DROP TABLE cases,sessions;
    """)
