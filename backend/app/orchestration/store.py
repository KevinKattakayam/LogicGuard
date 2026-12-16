"""SQLite orchestration history; revisions and completed runs are append-only."""
import json
import sqlite3
from hashlib import sha256
from datetime import datetime, timezone
from pathlib import Path
from threading import RLock
from uuid import uuid4

SCHEMA_VERSION=4

class Store:
    def __init__(self,path: str):
        self.path=path
        self.lock=RLock()
        self.db=sqlite3.connect(path,check_same_thread=False,isolation_level=None)
        self.db.row_factory=sqlite3.Row
        self.db.execute('PRAGMA journal_mode=WAL')
        self.db.executescript('''
        CREATE TABLE IF NOT EXISTS schema_meta(version INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS changes(id TEXT NOT NULL, revision INTEGER NOT NULL, title TEXT NOT NULL,
          request_json TEXT NOT NULL, analysis_json TEXT, experiments_json TEXT, selection_json TEXT,
          approval_json TEXT, contract_json TEXT, state TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
          PRIMARY KEY(id,revision));
        CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY, change_id TEXT NOT NULL, revision INTEGER NOT NULL,
          candidate TEXT NOT NULL, state TEXT NOT NULL, stage TEXT NOT NULL, decision TEXT,
          report_json TEXT, bundle_json TEXT, error_code TEXT, started_at TEXT DEFAULT CURRENT_TIMESTAMP,
          finished_at TEXT);
        CREATE INDEX IF NOT EXISTS runs_change ON runs(change_id,revision);
        CREATE TABLE IF NOT EXISTS imported_evidence(id TEXT PRIMARY KEY, content_hash TEXT NOT NULL,
          bundle_json TEXT NOT NULL, imported_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS audit_events(id TEXT PRIMARY KEY, at TEXT NOT NULL, principal TEXT NOT NULL,
          kind TEXT NOT NULL, object_id TEXT, detail_json TEXT NOT NULL, previous_hash TEXT, content_hash TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS semantic_reviews(id TEXT PRIMARY KEY, change_id TEXT NOT NULL,
          revision INTEGER NOT NULL, catalogue_hash TEXT NOT NULL, interpretation_id TEXT NOT NULL,
          question_id TEXT NOT NULL, answer TEXT NOT NULL, stance TEXT NOT NULL, rationale TEXT NOT NULL,
          requirement_source_id TEXT, principal TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
        CREATE INDEX IF NOT EXISTS semantic_reviews_change ON semantic_reviews(change_id,revision,created_at);
        CREATE TABLE IF NOT EXISTS intent_contract_links(id TEXT PRIMARY KEY, change_id TEXT NOT NULL,
          revision INTEGER NOT NULL, feedback_id TEXT NOT NULL, catalogue_hash TEXT NOT NULL,
          interpretation_id TEXT NOT NULL, question_id TEXT NOT NULL, answer TEXT NOT NULL,
          contract_hash TEXT NOT NULL, approval_event_id TEXT NOT NULL,
          relation TEXT NOT NULL, principal TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
          UNIQUE(feedback_id,contract_hash));
        CREATE INDEX IF NOT EXISTS intent_contract_links_change ON intent_contract_links(change_id,revision);
        ''')
        row=self.db.execute('SELECT version FROM schema_meta').fetchone()
        if row is None:self.db.execute('INSERT INTO schema_meta VALUES(?)',(SCHEMA_VERSION,))
        elif row['version'] not in (1,2,3,SCHEMA_VERSION):raise ValueError('unsupported orchestration database schema')
        columns={r['name'] for r in self.db.execute('PRAGMA table_info(runs)')}
        for name in ('manifest_json','attestation_json','execution_id','requested_by','cancelled_at','metrics_json','scope_id'):
            if name not in columns:self.db.execute(f'ALTER TABLE runs ADD COLUMN {name} TEXT')
        if row is not None and row['version']<SCHEMA_VERSION:self.db.execute('UPDATE schema_meta SET version=?',(SCHEMA_VERSION,))
        # An interrupted worker cannot be resumed safely; retain historical record.
        self.db.execute("UPDATE runs SET state='FAILED',stage='INTERRUPTED',error_code='SERVER_RESTART',finished_at=CURRENT_TIMESTAMP WHERE state IN ('QUEUED','RUNNING','CANCELLATION_REQUESTED')")

    def _write(self,sql,args):
        with self.lock:
            self.db.execute('BEGIN IMMEDIATE')
            try:
                cursor=self.db.execute(sql,args)
                self.db.execute('COMMIT')
                return cursor.rowcount
            except Exception:self.db.execute('ROLLBACK');raise

    def create_change(self,title,request_json,change_id=None,revision=1):
        ident=change_id or uuid4().hex
        try:
            self._write('INSERT INTO changes(id,revision,title,request_json,state) VALUES(?,?,?,?,?)',
                        (ident,revision,title,request_json,'DRAFT'))
        except sqlite3.IntegrityError as exc:
            raise ValueError('stale revision or duplicate change identity') from exc
        return ident

    def get_change(self,ident,revision=None):
        sql=('SELECT * FROM changes WHERE id=? AND revision=?' if revision is not None else
             'SELECT * FROM changes WHERE id=? ORDER BY revision DESC LIMIT 1')
        with self.lock:
            row=self.db.execute(sql,(ident,revision) if revision is not None else (ident,)).fetchone()
        return dict(row) if row else None

    def list_changes(self):
        with self.lock:
            return [dict(r) for r in self.db.execute('SELECT c.* FROM changes c JOIN (SELECT id,MAX(revision) r FROM changes GROUP BY id) x ON c.id=x.id AND c.revision=x.r ORDER BY c.created_at DESC,c.id')]

    def list_revisions(self,ident):
        with self.lock:
            return [dict(r) for r in self.db.execute(
                'SELECT * FROM changes WHERE id=? ORDER BY revision ASC',(ident,))]

    def add_semantic_review(self,change_id,revision,catalogue_hash,interpretation_id,
                            question_id,answer,stance,rationale,requirement_source_id,principal):
        ident=uuid4().hex
        with self.lock:
            self.db.execute('BEGIN IMMEDIATE')
            try:
                current=self.db.execute('SELECT MAX(revision) FROM changes WHERE id=?',(change_id,)).fetchone()[0]
                if current!=revision:raise ValueError('stale semantic review revision')
                self.db.execute('INSERT INTO semantic_reviews(id,change_id,revision,catalogue_hash,interpretation_id,question_id,answer,stance,rationale,requirement_source_id,principal) '
                                'VALUES(?,?,?,?,?,?,?,?,?,?,?)',
                                (ident,change_id,revision,catalogue_hash,interpretation_id,question_id,
                                 answer,stance,rationale,requirement_source_id,principal))
                self.db.execute('COMMIT')
            except Exception:
                self.db.execute('ROLLBACK')
                raise
        return ident

    def list_semantic_reviews(self,change_id,revision):
        with self.lock:
            return [dict(r) for r in self.db.execute(
                'SELECT * FROM semantic_reviews WHERE change_id=? AND revision=? ORDER BY created_at,id',
                (change_id,revision))]

    def add_intent_contract_link(self,change_id,revision,feedback_id,catalogue_hash,
                                 contract_hash,approval_event_id,relation,principal):
        ident=uuid4().hex
        with self.lock:
            self.db.execute('BEGIN IMMEDIATE')
            try:
                current=self.db.execute('SELECT * FROM changes WHERE id=? ORDER BY revision DESC LIMIT 1',(change_id,)).fetchone()
                if current is None or current['revision']!=revision or current['state']!='APPROVED':
                    raise ValueError('current approved revision required')
                approval=json.loads(current['approval_json'])
                if approval['contract_hash']!=contract_hash or approval['approval_event_id']!=approval_event_id:
                    raise ValueError('approval identity changed')
                feedback=self.db.execute('SELECT * FROM semantic_reviews WHERE id=? AND change_id=? AND revision=?',
                                         (feedback_id,change_id,revision)).fetchone()
                if feedback is None or feedback['catalogue_hash']!=catalogue_hash:
                    raise ValueError('feedback identity or catalogue mismatch')
                if self.db.execute('SELECT 1 FROM intent_contract_links WHERE feedback_id=? AND contract_hash=?',
                                   (feedback_id,contract_hash)).fetchone():
                    raise ValueError('feedback association already recorded')
                self.db.execute('INSERT INTO intent_contract_links(id,change_id,revision,feedback_id,catalogue_hash,interpretation_id,question_id,answer,contract_hash,approval_event_id,relation,principal) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',
                                (ident,change_id,revision,feedback_id,catalogue_hash,feedback['interpretation_id'],
                                 feedback['question_id'],feedback['answer'],contract_hash,approval_event_id,relation,principal))
                self.db.execute('COMMIT')
            except Exception:
                self.db.execute('ROLLBACK')
                raise
        return ident

    def list_intent_contract_links(self,change_id,revision):
        with self.lock:
            return [dict(r) for r in self.db.execute(
                'SELECT * FROM intent_contract_links WHERE change_id=? AND revision=? ORDER BY created_at,id',
                (change_id,revision))]

    def update_change(self,ident,revision,**fields):
        allowed={'analysis_json','experiments_json','selection_json','approval_json','contract_json','state'}
        if not fields or set(fields)-allowed:raise ValueError('unsupported change update')
        assignments=','.join(f'{k}=?' for k in fields)
        updated=self._write(f'UPDATE changes SET {assignments} WHERE id=? AND revision=? '
                            'AND revision=(SELECT MAX(revision) FROM changes WHERE id=?)',
                            tuple(fields.values())+(ident,revision,ident))
        if updated!=1:raise ValueError('stale revision')

    def create_run(self,change_id,revision,candidate,requested_by='local-operator',manifest_json=None,scope_id='BASE_TRANSITION_V1'):
        ident=uuid4().hex
        self._write('INSERT INTO runs(id,change_id,revision,candidate,state,stage,requested_by,manifest_json,execution_id,scope_id) VALUES(?,?,?,?,?,?,?,?,?,?)',
                    (ident,change_id,revision,candidate,'QUEUED','QUEUED',requested_by,manifest_json,uuid4().hex,scope_id))
        return ident

    def update_run(self,ident,**fields):
        allowed={'state','stage','decision','report_json','bundle_json','attestation_json','manifest_json','metrics_json','error_code','finished_at','cancelled_at'}
        if not fields or set(fields)-allowed:raise ValueError('unsupported run update')
        assignments=','.join(f'{k}=?' for k in fields)
        self._write(f'UPDATE runs SET {assignments} WHERE id=?',tuple(fields.values())+(ident,))

    def get_run(self,ident):
        with self.lock:row=self.db.execute('SELECT * FROM runs WHERE id=?',(ident,)).fetchone()
        return dict(row) if row else None

    def list_runs(self,change_id=None):
        sql='SELECT * FROM runs'
        args=()
        if change_id:sql+=' WHERE change_id=?';args=(change_id,)
        with self.lock:return [dict(r) for r in self.db.execute(sql+' ORDER BY started_at DESC,id DESC',args)]

    def import_evidence(self,content_hash,bundle_json):
        ident=uuid4().hex
        self._write('INSERT INTO imported_evidence(id,content_hash,bundle_json) VALUES(?,?,?)',
                    (ident,content_hash,bundle_json))
        return ident

    def get_imported(self,ident):
        with self.lock:row=self.db.execute('SELECT * FROM imported_evidence WHERE id=?',(ident,)).fetchone()
        return dict(row) if row else None

    def request_cancel(self,ident):
        with self.lock:
            self.db.execute('BEGIN IMMEDIATE')
            try:
                row=self.db.execute('SELECT state FROM runs WHERE id=?',(ident,)).fetchone()
                if row is None:raise KeyError('run not found')
                if row['state'] not in ('QUEUED','RUNNING'):raise ValueError('run is no longer cancellable')
                self.db.execute("UPDATE runs SET state='CANCELLATION_REQUESTED',stage='CANCELLATION_REQUESTED' WHERE id=?",(ident,))
                self.db.execute('COMMIT')
            except Exception:self.db.execute('ROLLBACK');raise

    def finish_if_active(self,ident,**fields):
        with self.lock:
            self.db.execute('BEGIN IMMEDIATE')
            try:
                row=self.db.execute('SELECT state FROM runs WHERE id=?',(ident,)).fetchone()
                if row['state']=='CANCELLATION_REQUESTED':
                    self.db.execute("UPDATE runs SET state='CANCELLED',stage='CANCELLED',cancelled_at=CURRENT_TIMESTAMP,finished_at=CURRENT_TIMESTAMP WHERE id=?",(ident,))
                    completed=False
                elif row['state']=='RUNNING':
                    assignments=','.join(f'{k}=?' for k in fields)
                    self.db.execute(f'UPDATE runs SET {assignments} WHERE id=?',tuple(fields.values())+(ident,))
                    completed=True
                else:completed=False
                self.db.execute('COMMIT')
                return completed
            except Exception:self.db.execute('ROLLBACK');raise

    def mark_running_if_queued(self,ident):
        with self.lock:
            self.db.execute('BEGIN IMMEDIATE')
            try:
                cursor=self.db.execute("UPDATE runs SET state='RUNNING',stage='EXECUTING_IN_WORKER' WHERE id=? AND state='QUEUED'",(ident,))
                self.db.execute('COMMIT')
                return cursor.rowcount==1
            except Exception:self.db.execute('ROLLBACK');raise

    def audit(self,principal,kind,object_id=None,detail=None):
        detail=detail or {}
        with self.lock:
            self.db.execute('BEGIN IMMEDIATE')
            try:
                previous=self.db.execute('SELECT content_hash FROM audit_events ORDER BY rowid DESC LIMIT 1').fetchone()
                prev=previous['content_hash'] if previous else None
                at=datetime.now(timezone.utc).isoformat()
                ident=uuid4().hex
                raw=json.dumps({'id':ident,'at':at,'principal':principal,'kind':kind,'object_id':object_id,
                                'detail':detail,'previous_hash':prev},sort_keys=True,separators=(',',':'))
                digest=sha256(raw.encode()).hexdigest()
                self.db.execute('INSERT INTO audit_events VALUES(?,?,?,?,?,?,?,?)',
                                (ident,at,principal,kind,object_id,json.dumps(detail,sort_keys=True),prev,digest))
                self.db.execute('COMMIT')
                return ident
            except Exception:self.db.execute('ROLLBACK');raise

    def list_audit(self,limit=100):
        with self.lock:
            return [dict(r) for r in self.db.execute('SELECT * FROM audit_events ORDER BY rowid DESC LIMIT ?', (min(limit,500),))]
