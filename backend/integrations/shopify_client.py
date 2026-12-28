import logging
import os
import datetime

try:
    import shopify
except ImportError:  # pragma: no cover
    shopify = None

_log = logging.getLogger(__name__)

API_VERSION = "2023-10"
SHOP_URL = os.getenv("SHOPIFY_STORE_URL")
ACCESS_TOKEN = os.getenv("SHOPIFY_ACCESS_TOKEN")


def init_shopify():
    if not SHOP_URL or not ACCESS_TOKEN or shopify is None:
        return False

    session = shopify.Session(SHOP_URL, API_VERSION, ACCESS_TOKEN)
    shopify.ShopifyResource.activate_session(session)
    return True


def get_orders(last_n_minutes=60):
    """Orders of the last ``last_n_minutes``, or None if Shopify can't be read.

    Every caller treats the result as observed sales, so no credentials and a
    failed read are both unavailable: neither sales nor a period without sales.
    """
    now = datetime.datetime.now(datetime.UTC)
    since = now - datetime.timedelta(minutes=last_n_minutes)

    if not SHOP_URL or not ACCESS_TOKEN:
        return None

    try:
        if not init_shopify():
            _log.warning("shopify_orders_unavailable reason=sdk_missing")
            return None
        orders = shopify.Order.find(
            status="any",
            created_at_min=since.isoformat()
        )
        return [
            {
                "id": o.id,
                "total_price": float(o.total_price or 0.0),
                "created_at": o.created_at
            }
            for o in orders
        ]
    except Exception as exc:
        _log.warning("shopify_orders_unavailable reason=%s", type(exc).__name__)
        return None


def compute_metrics(orders):
    """Revenue and order count. Raises ValueError if the orders are unavailable."""
    if orders is None:
        raise ValueError("Shopify orders unavailable")
    revenue = sum(o["total_price"] for o in orders)
    count = len(orders)

    return {
        "revenue": revenue,
        "orders": count
    }
