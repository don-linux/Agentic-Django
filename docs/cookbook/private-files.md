# Private files

Files that only their owner may read: IDs, invoices, contracts. They go to the `private` storage, which nginx never serves and the bucket policy never opens, and leave through an operation that checks the caller.

`uv add --no-sync pypdf` with `==`, then rebuild (`docker compose -f docker/dev/compose.yaml up -d --build`).

```python
# apps/documents/models.py
from __future__ import annotations

import uuid
from pathlib import Path
from typing import TYPE_CHECKING, override

from django.conf import settings
from django.core.files.storage import storages
from django.core.validators import FileExtensionValidator
from django.db import models

from core.models import BaseModel

if TYPE_CHECKING:
    from django.core.files.storage import Storage


def private_storage() -> Storage:
    return storages["private"]


def document_path(_document: Document, filename: str) -> str:
    return f"documents/{uuid.uuid4().hex}{Path(filename).suffix.lower()}"


class Document(BaseModel):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="documents"
    )
    # What the client called it, for the download.
    name = models.CharField(max_length=255)
    file = models.FileField(
        storage=private_storage,
        upload_to=document_path,
        validators=[FileExtensionValidator(["pdf"])],
    )

    class Meta:
        indexes = [
            models.Index(
                fields=["owner", "created_at", "id"],
                name="documents_document_created_idx",
            )
        ]

    @override
    def __str__(self) -> str:
        return self.name
```

```python
# apps/documents/services.py
from __future__ import annotations

from typing import TYPE_CHECKING

from django.core.exceptions import ValidationError
from django.db import transaction
from pypdf import PdfReader
from pypdf.errors import PyPdfError

from apps.documents.models import Document
from apps.documents.tasks import document_file_delete
from apps.users.selectors import user_lock
from core.tasks import enqueue_on_commit

if TYPE_CHECKING:
    from django.core.files.uploadedfile import UploadedFile

    from apps.users.models import User

MAX_BYTES = 10 * 1024 * 1024


def _is_pdf(file: UploadedFile[bytes]) -> bool:
    try:
        # strict: otherwise it repairs a damaged file and logs a line for each defect,
        # and one file can hold half a million.
        return len(PdfReader(file, strict=True).pages) > 0
    except PyPdfError, AttributeError, ValueError:
        # ValueError: another kind of file, like a PNG. AttributeError: a damaged PDF.
        return False


@transaction.atomic
def document_create(*, owner: User, file: UploadedFile[bytes]) -> Document:
    # Here, not in a validator of the field: that one would ask the storage for the
    # size at every full_clean().
    if (file.size or 0) > MAX_BYTES:
        msg = "The file is larger than 10 MB."
        raise ValidationError({"file": ValidationError(msg, code="file_too_large")})
    if not _is_pdf(file):
        msg = "The file is not a PDF that opens without a password."
        raise ValidationError({"file": ValidationError(msg, code="invalid_pdf")})
    # Refuses if the account was erased since the request began.
    user_lock(user=owner)
    document = Document(owner=owner, name=file.name or "", file=file)
    document.full_clean()
    document.save()
    return document


@transaction.atomic
def document_delete(*, document: Document) -> None:
    document.delete()
    # Django keeps the file. After the commit: a rollback brings the row back.
    enqueue_on_commit(document_file_delete, name=document.file.name)


@transaction.atomic
def documents_erase(*, owner: User) -> None:
    for document in Document.objects.filter(owner=owner):
        document_delete(document=document)
```

`user_anonymize` erases them with the account ([user-deletion.md](../user-deletion.md#anonymize)):

```diff
# apps/users/services.py
+from apps.documents.services import documents_erase
 from apps.users.models import User
@@
     user_deactivate(user=user)
+    documents_erase(owner=user)
```

The admin's own delete would leave the file behind:

```python
# apps/documents/admin.py
from __future__ import annotations

from typing import TYPE_CHECKING, override

from django.contrib import admin

from apps.documents.models import Document
from apps.documents.services import document_delete

if TYPE_CHECKING:
    from django.db.models import QuerySet
    from django.http import HttpRequest


@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin[Document]):
    """Staff see whose documents there are, and delete them. They cannot open one."""

    fields = readonly_fields = ("owner", "name", "created_at")
    list_display = ("name", "created_at")

    @override
    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    @override
    def delete_model(self, request: HttpRequest, obj: Document) -> None:
        document_delete(document=obj)

    @override
    def delete_queryset(
        self, request: HttpRequest, queryset: QuerySet[Document]
    ) -> None:
        for document in queryset:
            document_delete(document=document)
```

```python
# apps/documents/tasks.py
from __future__ import annotations

from celery import shared_task

from apps.documents.models import private_storage


@shared_task(
    name="documents.delete_file",
    # A file left behind is personal data that was not erased, and each storage has
    # errors of its own: try again after any of them, for half a day or more.
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_backoff_max=600,
    max_retries=150,
)
def document_file_delete(*, name: str) -> None:
    private_storage().delete(name)
```

```python
# apps/documents/selectors.py
from __future__ import annotations

from typing import TYPE_CHECKING

from apps.documents.models import Document

if TYPE_CHECKING:
    from django.db.models import QuerySet

    from apps.users.models import User


def document_list(*, user: User) -> QuerySet[Document]:
    return Document.objects.filter(owner=user).order_by("-created_at", "-id")
```

```python
# apps/documents/api/views.py
from datetime import datetime
from uuid import UUID

from django.db.models import QuerySet
from django.http import FileResponse
from django.shortcuts import get_object_or_404
from ninja import File, Router, Schema, Status, UploadedFile
from ninja.pagination import paginate
from pydantic import Field

from apps.documents.models import Document
from apps.documents.selectors import document_list
from apps.documents.services import document_create, document_delete
from apps.users.requests import UserRequest
from core.api.schemas import ERRORS

router = Router(tags=["documents"])

BINARY = {
    "description": "OK",
    "content": {
        "application/octet-stream": {"schema": {"type": "string", "format": "binary"}}
    },
}


class DocumentOut(Schema):
    id: UUID = Field(validation_alias="public_id")
    name: str
    created_at: datetime


@router.get("/", response={200: list[DocumentOut], **ERRORS})
@paginate
def documents_list(request: UserRequest) -> QuerySet[Document]:
    return document_list(user=request.user)


@router.post("/", response={201: DocumentOut, **ERRORS})
def documents_create(
    request: UserRequest, file: File[UploadedFile]
) -> Status[Document]:
    return Status(201, document_create(owner=request.user, file=file))


@router.get(
    "/{document_id}/file/",
    response=ERRORS,
    openapi_extra={"responses": {200: BINARY}},
)
def documents_download(request: UserRequest, document_id: UUID) -> FileResponse:
    document = get_object_or_404(
        document_list(user=request.user), public_id=document_id
    )
    # One type for every file: the browser saves it, and never runs it here.
    return FileResponse(
        document.file.open(),
        as_attachment=True,
        filename=document.name,
        content_type="application/octet-stream",
    )


@router.delete("/{document_id}/", response={204: None, **ERRORS})
def documents_delete(request: UserRequest, document_id: UUID) -> Status[None]:
    document = get_object_or_404(
        document_list(user=request.user), public_id=document_id
    )
    document_delete(document=document)
    return Status(204, None)
```

```diff
# config/api.py
+from apps.documents.api.views import router as documents_router
 from apps.users.api.views import router as users_router
@@
 api.add_router("/users/", users_router)
+api.add_router("/documents/", documents_router)
```

- **Take an upload with `POST`, to replace a file too.** Django reads files only there; Ninja's `File` on `PUT` or `PATCH` asks for a middleware that makes a multipart request to any JSON route a 500.
- An extension says nothing about the content, so [pypdf](https://pypdf.readthedocs.io/en/stable/user/security.html) opens the file. That proves it is a PDF, not that it is harmless: a PDF can carry scripts and other files. Before users who do not trust each other open it, pass it through a virus scanner. A 10 MB file made to be slow can take pypdf 5 seconds: keep `MAX_BYTES` low.
- The download holds a Gunicorn thread while nginx reads it from Django, not while the client does. For files over a few tens of megabytes on S3, answer a signed URL instead: `document.file.storage.url(document.file.name, parameters={"ResponseContentDisposition": ...}, expire=60)`, with `content_disposition_header(True, document.name)` from `django.utils.http`, or the browser opens the file under its stored name.
- A transaction that fails after the save leaves a file without a row. Nothing serves it; save last, so that little can fail after.

Tests, besides those of any endpoint:

```python
# apps/documents/tests/factories.py
from __future__ import annotations

from io import BytesIO

from django.core.files.base import ContentFile
from factory.declarations import LazyFunction, SubFactory
from factory.django import DjangoModelFactory
from pypdf import PdfWriter

from apps.documents.models import Document
from apps.users.tests.factories import UserFactory


def pdf() -> bytes:
    """Return a PDF of one blank page."""
    writer = PdfWriter()
    writer.add_blank_page(width=72, height=72)
    content = BytesIO()
    writer.write(content)
    return content.getvalue()


class DocumentFactory(DjangoModelFactory[Document]):
    owner = SubFactory(UserFactory)
    name = "a.pdf"
    file = LazyFunction(lambda: ContentFile(pdf(), name="a.pdf"))

    class Meta:
        model = Document
```

```python
# apps/documents/tests/test_documents.py
from __future__ import annotations

from typing import TYPE_CHECKING, cast
from unittest import mock

import pytest
from celery.exceptions import Retry
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client

from apps.documents.models import Document
from apps.documents.services import MAX_BYTES
from apps.documents.tasks import document_file_delete
from apps.documents.tests.factories import pdf
from apps.users.services import user_anonymize
from core.tests.accounts import session_token

if TYPE_CHECKING:
    from collections.abc import Callable

    from django.http import FileResponse
    from pytest_django.fixtures import DjangoCaptureOnCommitCallbacks

pytestmark = pytest.mark.django_db

URL = "/api/v1/documents/"
ADMIN_URL = "/admin/documents/document/"
CONTENT = pdf()


@pytest.fixture
def document(user_client: Client) -> Document:
    upload = SimpleUploadedFile("año.PDF", CONTENT)
    response = user_client.post(URL, {"file": upload})
    assert response.status_code == 201, response.json()
    return Document.objects.get(public_id=response.json()["id"])


def test_only_the_owner_downloads_it(document: Document, user_client: Client) -> None:
    url = f"{URL}{document.public_id}/file/"
    stranger = Client(headers={"X-Session-Token": session_token("eve@example.com")})

    download = cast("FileResponse", user_client.get(url))

    assert download.getvalue() == CONTENT
    assert download["Content-Disposition"] == (
        "attachment; filename*=utf-8''a%C3%B1o.PDF"
    )
    assert "año" not in str(document.file.name)
    assert stranger.get(url).status_code == 404
    assert Client().get(url).status_code == 401


@pytest.mark.parametrize(
    ("name", "content", "code"),
    [
        ("a.exe", CONTENT, "invalid_extension"),
        ("a.pdf", CONTENT.ljust(MAX_BYTES + 1), "file_too_large"),
        ("a.pdf", b"%PDF-1.7 <script>", "invalid_pdf"),
        ("a.pdf", b"\x89PNG\r\n\x1a\n", "invalid_pdf"),
        ("a.pdf", CONTENT.replace(b"4 0 R", b"3 0 R"), "invalid_pdf"),
        ("a.pdf", CONTENT.replace(b"startxref\n2", b"startxref\n1"), "invalid_pdf"),
        (
            "a.pdf",
            CONTENT.replace(b"<<\n/Type /Catalog", b"2 0 R\n/Type /Cata"),
            "invalid_pdf",
        ),
    ],
    ids=["extension", "size", "script", "image", "no-pages", "repairable", "damaged"],
)
def test_a_file_is_refused(
    user_client: Client, name: str, content: bytes, code: str
) -> None:
    response = user_client.post(URL, {"file": SimpleUploadedFile(name, content)})

    assert response.status_code == 422
    assert [error["type"] for error in response.json()["errors"]] == [code]
    assert not Document.objects.exists()


@pytest.mark.parametrize(
    "delete",
    [
        lambda document, owner, **_: owner.delete(f"{URL}{document.public_id}/"),
        lambda document, staff, **_: staff.post(
            f"{ADMIN_URL}{document.pk}/delete/", {"post": "yes"}
        ),
        lambda document, staff, **_: staff.post(
            ADMIN_URL,
            {
                "action": "delete_selected",
                "_selected_action": document.pk,
                "post": "yes",
            },
        ),
        lambda document, **_: user_anonymize(user=document.owner),
    ],
    ids=["api", "admin", "admin-action", "account"],
)
def test_the_file_goes_with_the_row(
    document: Document,
    user_client: Client,
    admin_client: Client,
    django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
    delete: Callable[..., object],
) -> None:
    storage, name = document.file.storage, str(document.file.name)

    with (
        mock.patch.object(document_file_delete, "apply_async") as publish,
        django_capture_on_commit_callbacks(execute=True),
    ):
        delete(document, owner=user_client, staff=admin_client)
        publish.assert_not_called()

    assert not Document.objects.exists()
    publish.assert_called_once_with(kwargs={"name": name})
    # The storage does not answer the first time.
    with (
        mock.patch.object(storage, "delete", side_effect=ConnectionError),
        pytest.raises(Retry),
    ):
        document_file_delete.apply(kwargs={"name": name})
    document_file_delete.apply(kwargs={"name": name})
    assert not storage.exists(name)
```

```diff
# core/tests/test_openapi_conformance.py
+from apps.documents.tests.factories import DocumentFactory
 from apps.users.models import User
@@
     "user_id": lambda caller: str(caller.public_id),
+    "document_id": lambda caller: str(DocumentFactory.create(owner=caller).public_id),
```
