"""Requires caller to hold SQLite BEGIN IMMEDIATE in same DB as confirmation."""
def reconcile(db,owner,key):
    row=db.execute("SELECT * FROM orders WHERE owner=? AND quote_id=?",(owner,key)).fetchone()
    if row is not None:
        return row
    # Serialize with pending confirm. If reconciliation wins, that quote can
    # no longer create an order, even if the earlier request arrives late.
    db.execute("DELETE FROM checkout_confirmations WHERE owner=? AND quote_id=?",(owner,key))
    db.execute("DELETE FROM checkout_quotes WHERE owner=? AND quote_id=?",(owner,key))
    return None
