---
name: add-model-endpoint
description: Add a domain model and its /api/v1 endpoint using this template's layout — BaseModel with a UUIDv7 public_id and timestamps, keyword-only services, selectors, Ninja schemas and operations, OpenAPI, tests including negative paths, a Bruno request, and a named migration. Use when the user asks to add a model, a resource, a CRUD or list/detail endpoint, or a new API under /api/v1.
---

# Add a model and its API endpoint

Follow the steps in order. Rules: [AGENTS.md](../../../AGENTS.md) and [docs/api.md](../../../docs/api.md), which hold the reasons. Existing example: `apps/users/`; `User` is special (it builds on `AbstractBaseUser`), so new models follow the code below instead.

If `pyproject.toml` still has `name = "project"` and the user is starting a product, run [personalize-django-template](../personalize-django-template/SKILL.md) first. For a file field, read [docs/files.md](../../../docs/files.md) too; for background work, [docs/tasks.md](../../../docs/tasks.md).

A code block that starts with a path is that whole file, and a `diff` block is an edit to it; CI runs them with the [recipes](../../../docs/cookbook/README.md).

Before writing code, settle: English names, fields, routes, who may see a row, and which rules refuse a request. Show them as a short plan if the user asked for one.

## 1. App and model

```text
apps/orders/
  __init__.py  apps.py  models.py  services.py  selectors.py
  api/__init__.py  api/views.py          # schemas and operations
  migrations/__init__.py
  tests/__init__.py  tests/factories.py  tests/test_services.py
  tests/http/__init__.py  tests/http/test_orders.py
```

`AppConfig.name = "apps.orders"`, registered in `LOCAL_APPS`.

```python
# apps/orders/models.py
from __future__ import annotations

from typing import override

from django.db import models

from apps.users.models import User
from core.models import BaseModel


class Order(BaseModel):
    customer = models.ForeignKey(User, on_delete=models.PROTECT, related_name="orders")
    number = models.CharField(max_length=20)
    note = models.CharField(max_length=500, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["customer", "number"], name="orders_order_number_uniq"
            )
        ]
        indexes = [
            models.Index(
                fields=["customer", "created_at", "id"], name="orders_order_created_idx"
            )
        ]

    @override
    def __str__(self) -> str:
        return self.number
```

- Rules the data must always satisfy are database constraints; add them to the Domain invariants of `AGENTS.md`.
- `PROTECT` by default. `CASCADE` only for a child its parent owns, listed in `CASCADE_ALLOWED` (`core/tests/test_conventions.py`).
- Every filter and ordering a client may use needs an index ([ARCHITECTURE.md#indexes](../../../docs/ARCHITECTURE.md#indexes)).

## 2. Migration

```bash
python manage.py makemigrations orders --name create_order
```

Never edit an applied migration. Populated tables, data migrations and large indexes: [ci.md#migration-lint](../../../docs/ci.md#migration-lint).

## 3. Service (writes)

```python
# apps/orders/services.py
from __future__ import annotations

from typing import TYPE_CHECKING, TypedDict, Unpack

from django.db import transaction

from apps.orders.models import Order

if TYPE_CHECKING:
    from apps.users.models import User


@transaction.atomic
def order_create(*, customer: User, number: str, note: str = "") -> Order:
    order = Order(customer=customer, number=number, note=note)
    order.full_clean()
    order.save()
    return order


class OrderChanges(TypedDict, total=False):
    note: str


@transaction.atomic
def order_update(*, order: Order, **changes: Unpack[OrderChanges]) -> Order:
    for field, value in changes.items():
        setattr(order, field, value)
    order.full_clean()
    order.save(update_fields=list(changes))
    return order


@transaction.atomic
def order_delete(*, order: Order) -> None:
    order.delete()
```

- An update takes only the fields the client sent, so `None` can clear a nullable one.
- Keyword-only arguments, plain values and instances, never a `request` or a schema.
- A duplicate needs no code: the API answers 409 `already_exists` when `full_clean()` or the database finds one ([api.md#domain-errors](../../../docs/api.md#domain-errors)).
- A broken rule raises `ApplicationError` with a code registered in [api.md#error-codes](../../../docs/api.md#error-codes); never an HTTP exception.
- If the client sends a decimal or a datetime, end with `order.refresh_from_db(fields=["total"])`: the answer is then what a later `GET` gives (`10.00`, UTC), not the value as sent.
- Personal data about a user is erased with the account: add it to `user_anonymize` ([user-deletion.md](../../../docs/user-deletion.md#anonymize)).
- Read-modify-write locks the row with `select_for_update(no_key=True)`. Side effects go through `core.tasks.enqueue_on_commit` or `transaction.on_commit`.

## 4. Selector (reads)

```python
# apps/orders/selectors.py
from __future__ import annotations

from typing import TYPE_CHECKING, Literal

from apps.orders.models import Order

if TYPE_CHECKING:
    from django.db.models import QuerySet

    from apps.users.models import User


def order_list(
    *, user: User, ordering: Literal["created_at", "-created_at"] = "-created_at"
) -> QuerySet[Order]:
    return (
        Order.objects.filter(customer=user)
        .select_related("customer")
        .order_by(ordering, "-id")
    )
```

Scope to the caller first, load everything the output schema reads, and give a total order.

## 5. Schemas and operations

```python
# apps/orders/api/views.py
from datetime import datetime
from typing import Literal
from uuid import UUID

from django.db.models import QuerySet
from django.shortcuts import get_object_or_404
from ninja import Query, Router, Schema, Status
from ninja.pagination import paginate
from pydantic import Field

from apps.orders.models import Order
from apps.orders.selectors import order_list
from apps.orders.services import order_create, order_delete, order_update
from apps.users.requests import UserRequest
from core.api.schemas import ERRORS, ErrorSchema, FilterSchema, InputSchema

router = Router(tags=["orders"])


class OrderOut(Schema):
    id: UUID = Field(validation_alias="public_id")
    customer_id: UUID = Field(validation_alias="customer.public_id")
    number: str
    note: str
    created_at: datetime


class OrderIn(InputSchema):
    number: str = Field(min_length=1, max_length=20)
    note: str = Field(default="", max_length=500)


class OrderUpdateIn(InputSchema):
    note: str = Field(default_factory=str, max_length=500)


class OrderFilters(FilterSchema):
    number: str | None = None


@router.get("/", response={200: list[OrderOut], **ERRORS})
@paginate
def orders_list(
    request: UserRequest,
    filters: Query[OrderFilters],
    ordering: Literal["created_at", "-created_at"] = "-created_at",
) -> QuerySet[Order]:
    return filters.filter(order_list(user=request.user, ordering=ordering))


@router.post("/", response={201: OrderOut, 409: ErrorSchema, **ERRORS})
def orders_create(request: UserRequest, body: OrderIn) -> Status[Order]:
    return Status(201, order_create(customer=request.user, **body.model_dump()))


@router.get("/{order_id}/", response={200: OrderOut, **ERRORS})
def orders_get(request: UserRequest, order_id: UUID) -> Order:
    return get_object_or_404(order_list(user=request.user), public_id=order_id)


@router.patch("/{order_id}/", response={200: OrderOut, 409: ErrorSchema, **ERRORS})
def orders_update(request: UserRequest, order_id: UUID, body: OrderUpdateIn) -> Order:
    order = get_object_or_404(order_list(user=request.user), public_id=order_id)
    return order_update(order=order, **body.model_dump(exclude_unset=True))


@router.delete("/{order_id}/", response={204: None, 409: ErrorSchema, **ERRORS})
def orders_delete(request: UserRequest, order_id: UUID) -> Status[None]:
    order = get_object_or_404(order_list(user=request.user), public_id=order_id)
    order_delete(order=order)
    return Status(204, None)
```

```diff
# config/api.py
+from apps.orders.api.views import router as orders_router
 from apps.users.api.views import router as users_router
@@
 api.add_router("/users/", users_router)
+api.add_router("/orders/", orders_router)
```

- Do not add `from __future__ import annotations` to the views: Ninja cannot resolve the annotations of a paginated view with it.
- Field types, related objects and `PATCH`: [api.md#schemas](../../../docs/api.md#schemas). A limit of its own: [api.md#throttling](../../../docs/api.md#throttling).

## 6. Tests

`tests/http/` calls literal `/api/v1/...` paths with the `client` and `user_client` fixtures and never imports `ninja`. One factory per model, called with `.create()` or `.build()`:

```python
# apps/orders/tests/factories.py
from __future__ import annotations

from factory.declarations import Sequence, SubFactory
from factory.django import DjangoModelFactory

from apps.orders.models import Order
from apps.users.tests.factories import UserFactory


class OrderFactory(DjangoModelFactory[Order]):
    customer = SubFactory(UserFactory)
    number = Sequence(lambda n: f"A-{n}")

    class Meta:
        model = Order
```

Every endpoint tests:

- the happy path, with the exact body;
- 401 without credentials, 404 for another user's object, and 403 if a permission applies;
- 422 for an invalid body, and the `code` of each business rule;
- a query budget (`django_assert_num_queries`), and `assert_constant_queries` for a list.

Every service tests its `full_clean()` failure and its business rules. For a detail route, add a factory to `OWNED_IDS`:

```diff
# core/tests/test_openapi_conformance.py
+from apps.orders.tests.factories import OrderFactory
 from apps.users.models import User
@@
     "user_id": lambda caller: str(caller.public_id),
+    "order_id": lambda caller: str(OrderFactory.create(customer=caller).public_id),
```

## 7. Bruno and optional extras

- A numbered folder in `bruno/` with one request per action, as `bruno/05-users/`.
- Admin: `list_select_related` for the foreign keys of `list_display`, `raw_id_fields`, and indexed `search_fields` ([ARCHITECTURE.md#performance](../../../docs/ARCHITECTURE.md#performance)).
- Admin of a model with a column that services change under a lock (a stock, a balance): `ModelAdmin` writes every column back, so a sale during the edit would be undone. Make the column read-only and save only what staff changed:

```python
readonly_fields = ["stock"]


@override
def save_model(
    self,
    request: HttpRequest,
    obj: Product,
    form: forms.ModelForm[Product],
    change: bool,
) -> None:
    # changed_data also names many-to-many fields, which save() refuses.
    many = {field.name for field in obj._meta.many_to_many}
    changed = [name for name in form.changed_data if name not in many]
    obj.save(update_fields=changed if change else None)
```

- Demo data goes in through the API or the admin; reference data in a data migration.

## 8. Close-out

```bash
docker compose -f docker/dev/compose.yaml exec -T django python manage.py export_openapi_schema --settings config.settings.test --api config.api.api --indent 2 > docs/openapi.json
docker compose -f docker/dev/compose.yaml exec django scripts/check.sh
```

Without Docker: `uv run --env-file .env` ([development.md#without-docker](../../../docs/development.md#without-docker)). Fix every failure at its cause, with no new suppression.
