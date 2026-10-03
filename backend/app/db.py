import os

import psycopg
from psycopg.rows import dict_row


def url():
    return os.getenv(
        "DATABASE_URL", "postgresql://invoiceiq:local_demo@127.0.0.1:55439/invoiceiq"
    )


def connect():
    return psycopg.connect(url(), row_factory=dict_row)
