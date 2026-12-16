"""Independent SQLite inventory target, restricted to local disposable databases."""
from __future__ import annotations
import sqlite3
from .models import InventoryContract, InventoryOperation, InventoryObservation, Reservation, Stock, Shipment

FAULTS={None,'OVER_RESERVE','RELEASE_ORIGINAL','DUPLICATE_RETRY','CROSS_PRODUCT_STOCK','SKIP_OWNER','CONFIRM_BYPASS'}

class InventoryTarget:
    def __init__(self, contract: InventoryContract, fault: str | None=None):
        if fault not in FAULTS:raise ValueError('unsupported synthetic fault')
        self.contract=contract;self.fault=fault
        self.db=sqlite3.connect(':memory:',timeout=1.0,isolation_level=None)
        self.db.execute('PRAGMA foreign_keys=ON')
        self.db.executescript('''
            CREATE TABLE stock(product TEXT PRIMARY KEY,on_hand INTEGER NOT NULL,available INTEGER NOT NULL,received INTEGER NOT NULL,shipped INTEGER NOT NULL);
            CREATE TABLE reservations(id TEXT PRIMARY KEY,owner TEXT NOT NULL,product TEXT NOT NULL,quantity INTEGER NOT NULL,fulfilled INTEGER NOT NULL,status TEXT NOT NULL);
            CREATE TABLE shipments(id TEXT PRIMARY KEY,reservation TEXT NOT NULL,quantity INTEGER NOT NULL);
        ''')
        self.db.executemany('INSERT INTO stock VALUES (?,0,0,0,0)',[(p,) for p in contract.products])

    def close(self):self.db.close()

    def execute(self,op: InventoryOperation) -> InventoryObservation:
        if op.product is not None and op.product not in self.contract.products:return self._obs(op,False,'UNKNOWN_PRODUCT')
        if op.owner is not None and op.owner not in self.contract.owners:return self._obs(op,False,'UNKNOWN_OWNER')
        if op.quantity is not None and op.quantity>self.contract.max_quantity:return self._obs(op,False,'QUANTITY_BOUND')
        self.db.execute('BEGIN IMMEDIATE')
        try:
            accepted,reason=self._perform(op)
            self.db.execute('COMMIT')
        except Exception:
            self.db.execute('ROLLBACK')
            raise
        return self._obs(op,accepted,reason)

    def _perform(self,op):
        d=self.db
        if op.kind=='RECEIVE':
            d.execute('UPDATE stock SET on_hand=on_hand+?,available=available+?,received=received+? WHERE product=?',
                      (op.quantity,op.quantity,op.quantity,op.product))
            return True,'RECEIVED'
        if op.kind=='RESERVE':
            if d.execute('SELECT 1 FROM reservations WHERE id=?',(op.reservation,)).fetchone():return False,'DUPLICATE_RESERVATION'
            available=d.execute('SELECT available FROM stock WHERE product=?',(op.product,)).fetchone()[0]
            if self.fault=='CROSS_PRODUCT_STOCK':
                available=d.execute('SELECT SUM(available) FROM stock').fetchone()[0]
            if available<op.quantity and self.fault!='OVER_RESERVE':return False,'INSUFFICIENT_AVAILABLE'
            d.execute('UPDATE stock SET available=available-? WHERE product=?',(op.quantity,op.product))
            d.execute('INSERT INTO reservations VALUES (?,?,?,?,0,?)',(op.reservation,op.owner,op.product,op.quantity,'PENDING'))
            return True,'RESERVED'
        if op.kind=='OBSERVE':return True,'OBSERVED'
        r=d.execute('SELECT owner,product,quantity,fulfilled,status FROM reservations WHERE id=?',(op.reservation,)).fetchone()
        if op.kind=='RETRY':
            sh=d.execute('SELECT reservation,quantity FROM shipments WHERE id=?',(op.shipment,)).fetchone()
            if not sh or sh[0]!=op.reservation:return False,'UNKNOWN_SHIPMENT'
            if not r or (op.owner!=r[0] and self.fault!='SKIP_OWNER'):return False,'NOT_OWNER'
            if self.fault=='DUPLICATE_RETRY':
                d.execute('UPDATE stock SET on_hand=on_hand-?,shipped=shipped+? WHERE product=?',(sh[1],sh[1],r[1]))
                return True,'SHIPPED_AGAIN'
            return True,'ALREADY_APPLIED'
        if not r:return False,'UNKNOWN_RESERVATION'
        owner,product,quantity,fulfilled,state=r
        if op.owner!=owner and self.fault!='SKIP_OWNER':return False,'NOT_OWNER'
        remaining=quantity-fulfilled
        if op.kind=='CONFIRM':
            if state!='PENDING':return False,'INVALID_STATE'
            d.execute("UPDATE reservations SET status='CONFIRMED' WHERE id=?",(op.reservation,))
            return True,'CONFIRMED'
        if op.kind=='FULFILL':
            if state not in (('PENDING','CONFIRMED','PARTIAL') if self.fault=='CONFIRM_BYPASS' else ('CONFIRMED','PARTIAL')):
                return False,'INVALID_STATE'
            if d.execute('SELECT 1 FROM shipments WHERE id=?',(op.shipment,)).fetchone():return False,'DUPLICATE_SHIPMENT'
            if op.quantity>remaining:return False,'EXCEEDS_RESERVATION'
            on_hand=d.execute('SELECT on_hand FROM stock WHERE product=?',(product,)).fetchone()[0]
            if op.quantity>on_hand:return False,'INSUFFICIENT_ON_HAND'
            d.execute('UPDATE stock SET on_hand=on_hand-?,shipped=shipped+? WHERE product=?',(op.quantity,op.quantity,product))
            d.execute("UPDATE reservations SET fulfilled=fulfilled+?,status='PARTIAL' WHERE id=?",(op.quantity,op.reservation))
            d.execute('INSERT INTO shipments VALUES (?,?,?)',(op.shipment,op.reservation,op.quantity))
            return True,'FULFILLED'
        if op.kind=='COMPLETE':
            if state!='PARTIAL' or remaining!=0:return False,'INVALID_STATE'
            d.execute("UPDATE reservations SET status='COMPLETED' WHERE id=?",(op.reservation,))
            return True,'COMPLETED'
        if op.kind in ('CANCEL','RELEASE'):
            allowed=('PARTIAL',) if op.kind=='RELEASE' else ('PENDING','CONFIRMED','PARTIAL')
            if state not in allowed or (op.kind=='RELEASE' and remaining==0):return False,'INVALID_STATE'
            release=quantity if self.fault=='RELEASE_ORIGINAL' else remaining
            d.execute('UPDATE stock SET available=available+? WHERE product=?',(release,product))
            d.execute("UPDATE reservations SET status='CANCELLED' WHERE id=?",(op.reservation,))
            return True,'RELEASED' if op.kind=='RELEASE' else 'CANCELLED'
        raise ValueError('unsupported operation')

    def _obs(self,op,accepted,reason):
        d=self.db
        reservations=tuple(Reservation(reservation=x[0],owner=x[1],product=x[2],quantity=x[3],fulfilled=x[4],status=x[5])
            for x in d.execute('SELECT id,owner,product,quantity,fulfilled,status FROM reservations ORDER BY id'))
        stock=tuple(Stock(product=x[0],on_hand=x[1],available=x[2],received=x[3],shipped=x[4])
            for x in d.execute('SELECT product,on_hand,available,received,shipped FROM stock ORDER BY product'))
        shipments=tuple(Shipment(shipment=x[0],reservation=x[1],quantity=x[2])
            for x in d.execute('SELECT id,reservation,quantity FROM shipments ORDER BY id'))
        return InventoryObservation(operation_id=op.operation_id,accepted=accepted,reason=reason,
                                    reservations=reservations,stock=stock,shipments=shipments)
