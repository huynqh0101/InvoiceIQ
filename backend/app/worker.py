import logging
import time

from psycopg.types.json import Jsonb

from app.cases import audit
from app.db import connect
from app.investigation import investigate
from app.matching import add_explanation, reconcile
from app.sources import match_all


def claim():
    with connect() as db:
        return db.execute("""
        WITH candidate AS (
            SELECT run_id FROM jobs
            WHERE (status='queued' AND available_at <= now())
               OR (status='running' AND lease_until <= now())
            ORDER BY available_at,run_id LIMIT 1 FOR UPDATE SKIP LOCKED
        )
        UPDATE jobs j SET status='running', attempts=attempts+1,
            lease_token=gen_random_uuid(),lease_until=now()+interval '30 seconds'
        FROM candidate c JOIN runs r ON r.id=c.run_id
        WHERE j.run_id=c.run_id
        RETURNING j.run_id,j.lease_token,j.attempts,r.snapshot,r.result,r.invoice_case_id
        """).fetchone()


def reserve(job, tool):
    with connect() as db:
        if not db.execute(
            """SELECT 1 FROM jobs WHERE run_id=%s AND lease_token=%s
            AND lease_until>clock_timestamp() FOR UPDATE""",
            (job["run_id"], job["lease_token"]),
        ).fetchone():
            return False
        return bool(
            db.execute(
                """INSERT INTO tool_calls(run_id,tool,slot)
            SELECT %s,%s,count(*)+1 FROM tool_calls WHERE run_id=%s HAVING count(*)<6""",
                (job["run_id"], tool, job["run_id"]),
            ).rowcount
        )


def store(job, result, status):
    with connect() as db:
        case = None
        if job.get("invoice_case_id") and status in ("done", "failed"):
            case = db.execute(
                "SELECT id,version,current_run_id FROM cases WHERE id=%s FOR UPDATE",
                (job["invoice_case_id"],),
            ).fetchone()
        valid = db.execute(
            """SELECT 1 FROM jobs WHERE run_id=%s AND status='running'
            AND lease_token=%s AND lease_until>clock_timestamp() FOR UPDATE""",
            (job["run_id"], job["lease_token"]),
        ).fetchone()
        if not valid:
            return False
        if result is not None:
            db.execute(
                "UPDATE runs SET result=%s WHERE id=%s", (Jsonb(result), job["run_id"])
            )
        if case and case["current_run_id"] == job["run_id"]:
            if status == "failed" or result.get("investigation", {}).get("manual"):
                state = "manual"
            elif result["status"] == "matched":
                state = "review"
            else:
                state = "waiting"
            case["version"] += 1
            db.execute(
                "UPDATE cases SET state=%s,version=%s WHERE id=%s",
                (state, case["version"], case["id"]),
            )
            audit(db, case, "worker", status, state)
        if status != "running":
            db.execute(
                """UPDATE jobs SET status=%s,lease_until=NULL,lease_token=NULL,
                available_at=now()+interval '1 second' WHERE run_id=%s""",
                (status, job["run_id"]),
            )
        return True


def run_once():
    job = claim()
    if job is None:
        return False
    try:
        data = job["snapshot"]
        result = job["result"] or (
            match_all(data) if job["invoice_case_id"] else reconcile(data)
        )
        if not store(job, result, "running"):
            return True
        if job["invoice_case_id"]:
            if result["status"] == "review":
                result = {
                    **result,
                    "agent_used": True,
                    "investigation": investigate(
                        data, result, lambda tool: reserve(job, tool)
                    ),
                }
        else:
            result = add_explanation(data, result)
        store(job, result, "done")
    except Exception:
        logging.getLogger(__name__).exception("Failed run %s", job["run_id"])
        store(job, None, "failed" if job["attempts"] >= 3 else "queued")
    return True


if __name__ == "__main__":
    while True:
        if not run_once():
            time.sleep(1)
