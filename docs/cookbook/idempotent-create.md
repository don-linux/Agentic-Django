# A create the client may repeat

A phone that loses the connection does not know whether the order was made. With an `Idempotency-Key` it sends the request again, and gets the first order instead of a second one. Use it where a duplicate costs money: orders, payments, stock movements.

The key is a column of the row it created, so both commit together. This extends the `Order` of the [add-model-endpoint](../../.agents/skills/add-model-endpoint/SKILL.md) skill:

```diff
# apps/orders/models.py
     note = models.CharField(max_length=500, blank=True)
+    idempotency_key = models.UUIDField(null=True, blank=True, editable=False)
@@
                 fields=["customer", "number"], name="orders_order_number_uniq"
-            )
+            ),
+            models.UniqueConstraint(
+                fields=["customer", "idempotency_key"],
+                name="orders_order_idempotency_uniq",
+            ),
```

Add both before the model's first migration. On a table with rows, follow [ci.md#migration-lint](../ci.md#migration-lint).

```diff
# apps/orders/services.py
 from apps.orders.models import Order
+from apps.users.selectors import user_lock
+from core.exceptions import ApplicationError

 if TYPE_CHECKING:
+    from uuid import UUID
+
     from apps.users.models import User
@@
-def order_create(*, customer: User, number: str, note: str = "") -> Order:
-    order = Order(customer=customer, number=number, note=note)
+def order_create(
+    *, customer: User, idempotency_key: UUID, number: str, note: str = ""
+) -> tuple[Order, bool]:
+    """The order, and whether this call created it."""
+    # Two copies of a request take turns, so the second finds the order.
+    user_lock(user=customer)
+    stored = Order.objects.filter(
+        customer=customer, idempotency_key=idempotency_key
+    ).first()
+    if stored is not None:
+        # Compare what never changes after the create.
+        if stored.number != number:
+            msg = "This Idempotency-Key belongs to another order."
+            raise ApplicationError(msg, code="idempotency_key_reused")
+        return stored, False
+    order = Order(
+        customer=customer, idempotency_key=idempotency_key, number=number, note=note
+    )
     order.full_clean()
     order.save()
-    return order
+    return order, True


 class OrderChanges(TypedDict, total=False):
```

```diff
# apps/orders/api/views.py
-from ninja import Query, Router, Schema, Status
+from ninja import HeaderEx, P, Query, Router, Schema, Status
@@
-@router.post("/", response={201: OrderOut, 409: ErrorSchema, **ERRORS})
-def orders_create(request: UserRequest, body: OrderIn) -> Status[Order]:
-    return Status(201, order_create(customer=request.user, **body.model_dump()))
+@router.post("/", response={200: OrderOut, 201: OrderOut, 409: ErrorSchema, **ERRORS})
+def orders_create(
+    request: UserRequest,
+    idempotency_key: HeaderEx[UUID, P(alias="Idempotency-Key")],
+    body: OrderIn,
+) -> Status[Order]:
+    order, created = order_create(
+        customer=request.user, idempotency_key=idempotency_key, **body.model_dump()
+    )
+    return Status(201 if created else 200, order)
```

- **`user_lock` comes first** (`apps.users.selectors`). Without it, the second copy would go on to the stock check and answer `insufficient_stock` for an order that exists.
- **Decimals and datetimes:** end the create with `order.refresh_from_db(fields=["total"])`. Without it the first answer shows the value as sent (`10`) and the repeat shows it as stored (`10.00`).
- **The alias is needed**: without it the contract calls the header `idempotency_key`, and Gunicorn drops a name with an underscore.
- The client makes one UUID per order, not per request, and repeats with the same one after a timeout or a 5xx.
- A required header breaks the clients of an endpoint already in use. There, take `UUID | None = None` and skip the lookup without a key.
- For a browser on another origin, add `"idempotency-key"` to `CORS_ALLOW_HEADERS`.

```python
# apps/orders/tests/http/test_idempotent_create.py
from __future__ import annotations

import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest
from django.db import connection
from django.test import Client

from apps.orders.models import Order
from core.tests.accounts import session_token

KEY = str(uuid.uuid4())


def _create(token: str, number: str = "A-1") -> tuple[int, dict[str, str]]:
    try:
        response = Client().post(
            "/api/v1/orders/",
            {"number": number},
            content_type="application/json",
            headers={"X-Session-Token": token, "Idempotency-Key": KEY},
        )
        return response.status_code, response.json()
    finally:
        # Each thread has a connection of its own.
        connection.close()


@pytest.mark.django_db(transaction=True)
def test_copies_of_a_request_create_one_order() -> None:
    token = session_token("ana@example.com")

    with ThreadPoolExecutor(8) as pool:
        answers = list(pool.map(_create, [token] * 8))

    assert sorted(status for status, _ in answers) == [200] * 7 + [201]
    assert len({body["id"] for _, body in answers}) == 1
    assert Order.objects.count() == 1

    status, body = _create(token, number="A-2")
    assert (status, body["code"]) == (409, "idempotency_key_reused")

    # The key of another customer is another key.
    assert _create(session_token("bob@example.com"))[0] == 201
```
