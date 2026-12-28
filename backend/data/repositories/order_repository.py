"""Commerce order + customer repository (the money path's system of record).

Stores customers (with shipping address — needed to forward orders to
dropship suppliers), commerce orders with their fulfillment lifecycle, and
a webhook-event dedupe ledger so Stripe/Shopify retries are idempotent.

Mirrors roas_repository.py's sqlite3-at-data/marketos.db idiom.

Fulfillment lifecycle:
    RECEIVED -> PLACED -> SHIPPED -> DELIVERED
                    \\-> FAILED        (supplier rejection / error)
    RECEIVED/PLACED/SHIPPED/DELIVERED -> REFUNDED   (cancellation, or a
                                          post-fulfillment refund/chargeback
                                          arriving after the order shipped)
"""
from __future__ import annotations

import json
import logging
import sqlite3
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path

_log = logging.getLogger(__name__)

HELD_ATTEMPTS = 1_000_000  # fulfillment_attempts of an order held for a person
FULFILLMENT_STATES = ["RECEIVED", "PLACED", "SHIPPED", "DELIVERED", "FAILED", "REFUNDED"]

_VALID_TRANSITIONS = {
    "RECEIVED": {"PLACED", "FAILED", "REFUNDED"},
    "PLACED": {"SHIPPED", "DELIVERED", "FAILED", "REFUNDED"},
    "SHIPPED": {"DELIVERED", "FAILED", "REFUNDED"},
    "DELIVERED": {"REFUNDED"},
    "FAILED": {"PLACED", "REFUNDED"},  # retried until placed; a refund must stop the retries
    "REFUNDED": set(),
}


def can_transition(current: str, target: str) -> bool:
    return target in _VALID_TRANSITIONS.get(current, set())


@dataclass
class CustomerRecord:
    customer_id: str               # stable id (email hash or platform id)
    email: str
    name: str = ""
    shipping: dict = field(default_factory=dict)  # {line1, line2, city, state, postal_code, country}
    first_seen: str = ""

    def __post_init__(self):
        if not self.first_seen:
            self.first_seen = datetime.now(timezone.utc).isoformat()


@dataclass
class CommerceOrder:
    order_id: str
    source: str                    # "stripe" | "shopify" | "manual"
    brand_id: str
    product_id: str
    qty: int
    amount: float                  # gross amount collected, in currency units
    currency: str
    customer_id: str
    utm: dict = field(default_factory=dict)
    fulfillment_status: str = "RECEIVED"
    supplier_name: str = ""
    supplier_order_id: str = ""
    # Stripe PaymentIntent id (present once a Checkout Session's payment
    # completes) — the only reliable key to map a later charge.refunded /
    # payment_intent.payment_failed / charge.dispute.created event back to
    # this order, since those events reference the charge/PI, not the
    # Checkout Session id we use as order_id.
    payment_intent_id: str = ""
    # side_effects_done: whether the ROAS mirror / LTV feed / order_received
    # journal (backend.commerce.orders.ingest_order) have all completed at
    # least once. Tracked separately from fulfillment_status/record_order's
    # own dedupe so a crash between the INSERT and those three side effects
    # can be detected and self-healed by _run_order_reconciliation instead
    # of silently skipping them forever (a webhook retry finds the order
    # already recorded and, without this flag, would never re-attempt them).
    side_effects_done: bool = False
    fulfillment_attempts: int = 0   # PLACED attempts consumed (caps FAILED->PLACED retries)
    poll_failures: int = 0          # consecutive poll_placed_orders() errors for this order
    created_at: str = ""
    updated_at: str = ""
    # Where this order ships. None on rows written before it was kept per order.
    shipping: dict | None = None
    create_sent: bool = False       # a create request may have reached the supplier
    tax: float = 0.0                # collected for the state, so part of amount but not revenue

    def __post_init__(self):
        now = datetime.now(timezone.utc).isoformat()
        if not self.created_at:
            self.created_at = now
        if not self.updated_at:
            self.updated_at = now


# How long a create request is treated as possibly still on its way.
CREATE_CLAIM_S = 600


class OrderRepository:
    """Customers + commerce orders + webhook dedupe, in data/marketos.db."""

    def __init__(self, db_path: str = "data/marketos.db"):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.db_path)

    def _init_schema(self) -> None:
        conn = self._connect()
        try:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS customers (
                    customer_id TEXT PRIMARY KEY,
                    email TEXT,
                    name TEXT,
                    shipping_json TEXT,
                    first_seen TEXT
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS commerce_orders (
                    order_id TEXT PRIMARY KEY,
                    source TEXT,
                    brand_id TEXT,
                    product_id TEXT,
                    qty INTEGER,
                    amount REAL,
                    currency TEXT,
                    customer_id TEXT,
                    utm_json TEXT,
                    fulfillment_status TEXT,
                    supplier_name TEXT,
                    supplier_order_id TEXT,
                    payment_intent_id TEXT,
                    side_effects_done INTEGER DEFAULT 0,
                    fulfillment_attempts INTEGER DEFAULT 0,
                    poll_failures INTEGER DEFAULT 0,
                    created_at TEXT,
                    updated_at TEXT,
                    shipping_json TEXT,
                    create_sent INTEGER DEFAULT 0,
                    create_sent_at TEXT
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS webhook_events (
                    event_id TEXT PRIMARY KEY,
                    source TEXT,
                    ts TEXT
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS shopify_refunds (
                    refund_id TEXT PRIMARY KEY,
                    shopify_order_id TEXT,
                    amount REAL,
                    currency TEXT
                )
            """)
            self._migrate_commerce_orders_columns(conn)
            conn.commit()
        finally:
            conn.close()

    @staticmethod
    def _migrate_commerce_orders_columns(conn: sqlite3.Connection) -> None:
        """Add columns introduced after the table's original CREATE TABLE to
        any pre-existing on-disk db (sqlite has no ADD COLUMN IF NOT EXISTS
        prior to 3.35, so check PRAGMA table_info explicitly)."""
        # One transaction: a column added without its backfill would never be filled in.
        conn.commit()
        conn.execute("BEGIN IMMEDIATE")
        existing = {row[1] for row in conn.execute("PRAGMA table_info(commerce_orders)")}
        for column, ddl in (
            ("payment_intent_id", "TEXT"),
            ("side_effects_done", "INTEGER DEFAULT 0"),
            ("fulfillment_attempts", "INTEGER DEFAULT 0"),
            ("poll_failures", "INTEGER DEFAULT 0"),
            ("shipping_json", "TEXT"),
            ("create_sent", "INTEGER DEFAULT 0"),
            ("create_sent_at", "TEXT"),
            ("tax", "REAL DEFAULT 0"),
        ):
            if column not in existing:
                conn.execute(f"ALTER TABLE commerce_orders ADD COLUMN {column} {ddl}")
                if column == "create_sent":
                    # An order already attempted may be at the supplier. So may one still open:
                    # the old version counted the attempt only after sending.
                    conn.execute("UPDATE commerce_orders SET create_sent = 1 "
                                 "WHERE fulfillment_attempts > 0 OR fulfillment_status = 'RECEIVED'")

    # ── webhook dedupe ───────────────────────────────────────────────────

    def event_already_seen(self, event_id: str) -> bool:
        """Read-only check — does NOT mark the event seen. Used to fast-path
        a genuine webhook retry before processing, while the actual
        mark-seen commit happens only after processing succeeds (see
        api/routes/webhooks.py) so a transient processing failure doesn't
        permanently blackhole the event."""
        if not event_id:
            return False
        conn = self._connect()
        try:
            row = conn.execute(
                "SELECT 1 FROM webhook_events WHERE event_id = ?", (event_id,)
            ).fetchone()
        finally:
            conn.close()
        return row is not None

    def mark_event_seen(self, event_id: str, source: str = "") -> bool:
        """Record a webhook event id. Returns False if already seen (duplicate)."""
        if not event_id:
            return True
        conn = self._connect()
        try:
            conn.execute(
                "INSERT INTO webhook_events (event_id, source, ts) VALUES (?, ?, ?)",
                (event_id, source, datetime.now(timezone.utc).isoformat()),
            )
            conn.commit()
            return True
        except sqlite3.IntegrityError:
            return False
        finally:
            conn.close()

    def record_shopify_refund(self, refund_id: str, shopify_order_id: str, amount: float,
                              currency: str = "") -> None:
        """Remember one refund, whether or not its order is known yet. A repeat changes nothing.
        An empty *currency* means the shop's own."""
        conn = self._connect()
        try:
            conn.execute("INSERT OR IGNORE INTO shopify_refunds VALUES (?, ?, ?, ?)",
                         (refund_id, shopify_order_id, amount, currency))
            conn.commit()
        finally:
            conn.close()

    def shopify_refunds(self, shopify_order_id: str, order_currency: str) -> tuple[float, bool]:
        """(refunded so far in the order's currency, whether any refund is in another one)."""
        conn = self._connect()
        try:
            rows = conn.execute("SELECT amount, currency FROM shopify_refunds WHERE shopify_order_id = ?",
                                (shopify_order_id,)).fetchall()
        finally:
            conn.close()
        known = ("", str(order_currency or "").upper())
        total = sum(float(row[0]) for row in rows if row[1] in known)
        return total, any(row[1] not in known for row in rows)

    def early_stripe_partial_refund(self, payment_intent_id: str) -> float:
        """The most refunded so far on a PaymentIntent whose order had not arrived yet."""
        prefix = f"stripe_partial_{payment_intent_id}_"
        conn = self._connect()
        try:
            rows = conn.execute("SELECT substr(event_id, ?) FROM webhook_events WHERE substr(event_id, 1, ?) = ?",
                                (len(prefix) + 1, len(prefix), prefix)).fetchall()
        finally:
            conn.close()
        return max((int(row[0]) for row in rows if row[0].isdigit()), default=0) / 100.0

    # ── customers ────────────────────────────────────────────────────────

    def upsert_customer(self, customer: CustomerRecord) -> None:
        conn = self._connect()
        try:
            conn.execute(
                """INSERT INTO customers (customer_id, email, name, shipping_json, first_seen)
                   VALUES (?, ?, ?, ?, ?)
                   ON CONFLICT(customer_id) DO UPDATE SET
                     email=excluded.email,
                     name=CASE WHEN excluded.name != '' THEN excluded.name ELSE customers.name END,
                     shipping_json=CASE WHEN excluded.shipping_json != '{}'
                                        THEN excluded.shipping_json
                                        ELSE customers.shipping_json END""",
                (customer.customer_id, customer.email, customer.name,
                 json.dumps(customer.shipping), customer.first_seen),
            )
            conn.commit()
        finally:
            conn.close()

    def get_customer(self, customer_id: str) -> CustomerRecord | None:
        conn = self._connect()
        try:
            row = conn.execute(
                "SELECT customer_id, email, name, shipping_json, first_seen "
                "FROM customers WHERE customer_id = ?", (customer_id,)
            ).fetchone()
        finally:
            conn.close()
        if row is None:
            return None
        return CustomerRecord(
            customer_id=row[0], email=row[1] or "", name=row[2] or "",
            shipping=json.loads(row[3] or "{}"), first_seen=row[4] or "",
        )

    # ── orders ───────────────────────────────────────────────────────────

    def record_order(self, order: CommerceOrder) -> bool:
        """Insert an order. Returns False if the order_id already exists."""
        conn = self._connect()
        try:
            conn.execute(
                """INSERT INTO commerce_orders
                   (order_id, source, brand_id, product_id, qty, amount, currency,
                    customer_id, utm_json, fulfillment_status, supplier_name,
                    supplier_order_id, payment_intent_id, side_effects_done,
                    fulfillment_attempts, poll_failures, created_at, updated_at,
                    shipping_json, create_sent, tax)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (order.order_id, order.source, order.brand_id, order.product_id,
                 order.qty, order.amount, order.currency, order.customer_id,
                 json.dumps(order.utm), order.fulfillment_status,
                 order.supplier_name, order.supplier_order_id, order.payment_intent_id,
                 int(order.side_effects_done), order.fulfillment_attempts,
                 order.poll_failures, order.created_at, order.updated_at,
                 None if order.shipping is None else json.dumps(order.shipping), int(order.create_sent),
                 order.tax),
            )
            conn.commit()
            return True
        except sqlite3.IntegrityError:
            return False
        finally:
            conn.close()

    _SELECT_COLUMNS = (
        "order_id, source, brand_id, product_id, qty, amount, currency, "
        "customer_id, utm_json, fulfillment_status, supplier_name, "
        "supplier_order_id, payment_intent_id, side_effects_done, "
        "fulfillment_attempts, poll_failures, created_at, updated_at, shipping_json, create_sent, "
        "tax"
    )

    def get_order(self, order_id: str) -> CommerceOrder | None:
        conn = self._connect()
        try:
            row = conn.execute(
                f"SELECT {self._SELECT_COLUMNS} "
                "FROM commerce_orders WHERE order_id = ?", (order_id,)
            ).fetchone()
        finally:
            conn.close()
        return self._row_to_order(row) if row else None

    def orders_by_status(self, status: str, limit: int = 100) -> list[CommerceOrder]:
        conn = self._connect()
        try:
            rows = conn.execute(
                f"SELECT {self._SELECT_COLUMNS} "
                "FROM commerce_orders WHERE fulfillment_status = ? "
                "ORDER BY created_at LIMIT ?", (status, limit)
            ).fetchall()
        finally:
            conn.close()
        return [self._row_to_order(r) for r in rows]

    def get_order_by_payment_intent(self, payment_intent_id: str) -> CommerceOrder | None:
        """Look up an order by its Stripe PaymentIntent id — the only key a
        charge.refunded / payment_intent.payment_failed / charge.dispute.created
        event carries back to us (those reference the charge/PI, not our
        Checkout-Session-derived order_id)."""
        if not payment_intent_id:
            return None
        conn = self._connect()
        try:
            row = conn.execute(
                f"SELECT {self._SELECT_COLUMNS} "
                "FROM commerce_orders WHERE payment_intent_id = ?", (payment_intent_id,)
            ).fetchone()
        finally:
            conn.close()
        return self._row_to_order(row) if row else None

    def orders_missing_side_effects(self, limit: int = 100) -> list[CommerceOrder]:
        """Orders recorded but whose ROAS/LTV/journal side effects never
        completed (e.g. a crash between record_order() succeeding and those
        three feeds finishing) — consumed by the order-reconciliation worker."""
        conn = self._connect()
        try:
            rows = conn.execute(
                f"SELECT {self._SELECT_COLUMNS} "
                "FROM commerce_orders WHERE side_effects_done = 0 "
                "ORDER BY created_at LIMIT ?", (limit,)
            ).fetchall()
        finally:
            conn.close()
        return [self._row_to_order(r) for r in rows]

    def update_fulfillment(self, order_id: str, status: str,
                           supplier_name: str | None = None,
                           supplier_order_id: str | None = None) -> bool:
        """Advance an order's fulfillment state (validated against the
        transition table). Returns False on unknown order or illegal move."""
        if status not in FULFILLMENT_STATES:
            return False
        order = self.get_order(order_id)
        if order is None:
            return False
        if not can_transition(order.fulfillment_status, status):
            _log.warning("illegal_fulfillment_transition order=%s %s->%s",
                         order_id, order.fulfillment_status, status)
            return False

        conn = self._connect()
        try:
            # Only from the state checked above: another process may have moved the order since.
            moved = conn.execute(
                """UPDATE commerce_orders SET
                     fulfillment_status = ?,
                     supplier_name = COALESCE(?, supplier_name),
                     supplier_order_id = COALESCE(?, supplier_order_id),
                     updated_at = ?
                   WHERE order_id = ? AND fulfillment_status = ?""",
                (status, supplier_name, supplier_order_id,
                 datetime.now(timezone.utc).isoformat(), order_id, order.fulfillment_status),
            ).rowcount
            conn.commit()
            return moved == 1
        finally:
            conn.close()

    def mark_create_sent(self, order_id: str) -> bool:
        """Claim the right to send a create request to the supplier, and record
        that one may have gone out. False while another claim is recent: that
        request may still be on its way, so the supplier's list can't be trusted yet."""
        now = datetime.now(timezone.utc)
        cutoff = (now - timedelta(seconds=CREATE_CLAIM_S)).isoformat()
        conn = self._connect()
        try:
            cursor = conn.execute(
                "UPDATE commerce_orders SET create_sent = 1, create_sent_at = ? WHERE order_id = ? "
                "AND fulfillment_status IN ('RECEIVED', 'FAILED') "  # not one refunded a moment ago
                "AND (create_sent = 0 OR create_sent_at IS NULL OR create_sent_at < ?)",
                (now.isoformat(), order_id, cutoff),
            )
            conn.commit()
            return cursor.rowcount == 1
        finally:
            conn.close()

    def release_create_claim(self, order_id: str) -> None:
        """The supplier turned the request away, so nothing was sent."""
        conn = self._connect()
        try:
            conn.execute(
                "UPDATE commerce_orders SET create_sent = 0, create_sent_at = NULL WHERE order_id = ?",
                (order_id,),
            )
            conn.commit()
        finally:
            conn.close()

    def mark_side_effects_done(self, order_id: str) -> None:
        conn = self._connect()
        try:
            conn.execute(
                "UPDATE commerce_orders SET side_effects_done = 1 WHERE order_id = ?",
                (order_id,),
            )
            conn.commit()
        finally:
            conn.close()

    def hold(self, order_id: str) -> None:
        """Keep a FAILED order for a person: no retry, however high its limit, sends it."""
        conn = self._connect()
        try:
            conn.execute("UPDATE commerce_orders SET fulfillment_attempts = ? "
                         "WHERE order_id = ? AND fulfillment_status = 'FAILED'", (HELD_ATTEMPTS, order_id))
            conn.commit()
        finally:
            conn.close()

    def increment_fulfillment_attempts(self, order_id: str) -> int:
        """Bump and return the new fulfillment_attempts count (caps FAILED->PLACED retries)."""
        conn = self._connect()
        try:
            conn.execute(
                "UPDATE commerce_orders SET fulfillment_attempts = fulfillment_attempts + 1 "
                "WHERE order_id = ?", (order_id,),
            )
            conn.commit()
            row = conn.execute(
                "SELECT fulfillment_attempts FROM commerce_orders WHERE order_id = ?",
                (order_id,),
            ).fetchone()
        finally:
            conn.close()
        return int(row[0]) if row else 0

    def increment_poll_failures(self, order_id: str) -> int:
        """Bump and return the new poll_failures count for a supplier-status
        poll error, so repeated failures can escalate to FAILED instead of
        stalling in PLACED forever."""
        conn = self._connect()
        try:
            conn.execute(
                "UPDATE commerce_orders SET poll_failures = poll_failures + 1 "
                "WHERE order_id = ?", (order_id,),
            )
            conn.commit()
            row = conn.execute(
                "SELECT poll_failures FROM commerce_orders WHERE order_id = ?",
                (order_id,),
            ).fetchone()
        finally:
            conn.close()
        return int(row[0]) if row else 0

    def reset_poll_failures(self, order_id: str) -> None:
        conn = self._connect()
        try:
            conn.execute(
                "UPDATE commerce_orders SET poll_failures = 0 WHERE order_id = ?",
                (order_id,),
            )
            conn.commit()
        finally:
            conn.close()

    @staticmethod
    def _row_to_order(row) -> CommerceOrder:
        return CommerceOrder(
            order_id=row[0], source=row[1] or "", brand_id=row[2] or "",
            product_id=row[3] or "", qty=int(row[4] or 1),
            amount=float(row[5] or 0.0), currency=row[6] or "",
            customer_id=row[7] or "", utm=json.loads(row[8] or "{}"),
            fulfillment_status=row[9] or "RECEIVED",
            supplier_name=row[10] or "", supplier_order_id=row[11] or "",
            payment_intent_id=row[12] or "",
            side_effects_done=bool(row[13]), fulfillment_attempts=int(row[14] or 0),
            poll_failures=int(row[15] or 0),
            created_at=row[16] or "", updated_at=row[17] or "",
            shipping=None if row[18] is None else json.loads(row[18]), create_sent=bool(row[19]),
            tax=float(row[20] or 0.0),
        )


# Module singleton (same pattern as the other repositories)
order_repository = OrderRepository()
