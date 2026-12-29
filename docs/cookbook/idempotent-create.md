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

```python
# apps/orders/services.py
@transaction.atomic
def order_create(
    *, customer: User, idempotency_key: UUID, number: str, note: str = ""
) -> tuple[Order, bool]:
    """The order, and whether this call created it."""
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
    request: UserRequest, idempotency_key: Header[UUID], body: OrderIn
) -> Status[Order]:
    order, created = order_create(
        customer=request.user, idempotency_key=idempotency_key, **body.model_dump()
    )
    return Status(201 if created else 200, order)
```

- **Two copies at the same moment**: the constraint refuses one, which answers 409 `already_exists` and undoes everything its transaction did, stock included. The client repeats it and gets the order.
- The client makes one UUID per order, not per request, and repeats with the same one after a timeout, a 5xx or that 409.
- For a browser on another origin, add `"idempotency-key"` to `CORS_ALLOW_HEADERS`.

Tests: the same key gives 201 and then 200 with the same `id`, and one row; the same key with another number is 409 `idempotency_key_reused`; the same key from another customer creates another order.
