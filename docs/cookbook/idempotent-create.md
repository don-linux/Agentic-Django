# A create the client may repeat

A phone that loses the connection does not know whether the order was made. With an `Idempotency-Key` it sends the request again, and gets the first order instead of a second one. Use it where a duplicate costs money: orders, payments, stock movements.

The key is a column of the row it created, so both commit together. This extends the `Order` of the [add-model-endpoint](../../.agents/skills/add-model-endpoint/SKILL.md) skill:

```python
# apps/orders/models.py, in Order
idempotency_key = models.UUIDField(null=True, blank=True, editable=False)

# ... and in its Meta.constraints
models.UniqueConstraint(
    fields=["customer", "idempotency_key"], name="orders_order_idempotency_uniq"
)
```

Add both before the model's first migration. On a table with rows, follow [ci.md#migration-lint](../ci.md#migration-lint).

```python
# apps/orders/services.py
@transaction.atomic
def order_create(
    *, customer: User, idempotency_key: UUID, number: str, note: str = ""
) -> tuple[Order, bool]:
    """The order, and whether this call created it."""
    # Two copies of a request take turns, so the second finds the order.
    user_lock(user=customer)
    stored = Order.objects.filter(
        customer=customer, idempotency_key=idempotency_key
    ).first()
    if stored is not None:
        # Compare what never changes after the create.
        if stored.number != number:
            msg = "This Idempotency-Key belongs to another order."
            raise ApplicationError(msg, code="idempotency_key_reused")
        return stored, False
    order = Order(
        customer=customer, idempotency_key=idempotency_key, number=number, note=note
    )
    order.full_clean()
    order.save()
    return order, True
```

```python
# apps/orders/api/views.py
@router.post("/", response={200: OrderOut, 201: OrderOut, 409: ErrorSchema, **ERRORS})
def orders_create(
    request: UserRequest,
    idempotency_key: HeaderEx[UUID, P(alias="Idempotency-Key")],
    body: OrderIn,
) -> Status[Order]:
    order, created = order_create(
        customer=request.user, idempotency_key=idempotency_key, **body.model_dump()
    )
    return Status(201 if created else 200, order)
```

- **`user_lock` comes first** (`apps.users.selectors`). Without it, the second copy would go on to the stock check and answer `insufficient_stock` for an order that exists.
- **Decimals and datetimes:** end the create with `order.refresh_from_db(fields=["total"])`. Without it the first answer shows the value as sent (`10`) and the repeat shows it as stored (`10.00`).
- **The alias is needed**: without it the contract calls the header `idempotency_key`, and Gunicorn drops a name with an underscore.
- The client makes one UUID per order, not per request, and repeats with the same one after a timeout or a 5xx.
- A required header breaks the clients of an endpoint already in use. There, take `UUID | None = None` and skip the lookup without a key.
- For a browser on another origin, add `"idempotency-key"` to `CORS_ALLOW_HEADERS`.

Tests: the same key gives 201 and then 200 with the same `id`, and one row; eight threads with one key give one 201 and seven 200; the same key with another number is 409 `idempotency_key_reused`; the same key from another customer creates another order.
