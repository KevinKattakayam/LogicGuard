"""Independent SQLite connection target for synthetic controlled histories."""
import sqlite3
from threading import RLock
from backend.app.demo.service import RefundService


class IndependentConnectionTarget:
    def __init__(self, contract, path, *, fault=None):
        if fault not in (None,'stale_pending'):
            raise ValueError('unsupported sequential target fault')
        self.contract=contract
        self.path=path
        self.fault=fault

    def execute(self, op):
        connection=sqlite3.connect(self.path,timeout=2,isolation_level=None)
        try:
            # Reuse the candidate's business implementation, not the reference oracle.
            # This shell has its own connection and lock; SQLite BEGIN IMMEDIATE
            # serializes conflicting write transactions across these shells.
            service=RefundService.__new__(RefundService)
            service.contract=self.contract
            service.fault=self.fault
            service.db=connection
            service.lock=RLock()
            return service.execute(op)
        finally:
            connection.close()
