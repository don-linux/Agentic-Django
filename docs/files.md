# File uploads

The template has no file field and ships no file helpers; this is the convention for the first field.

## Names

- `upload_to` is a callable that drops the client's file name and any directory parts and returns a generated one, such as `<app>/<field>/<uuid hex><.ext>` ([`FileField.upload_to`](https://docs.djangoproject.com/en/6.1/ref/models/fields/#django.db.models.FileField.upload_to)). Names carry no personal data, cannot be guessed, and never collide, which is what makes the immutable `/media/` cache safe. Migrations store a reference to the callable, so it is a function at a module's top level, or a class with `deconstruct()` ([Serializing values](https://docs.djangoproject.com/en/6.1/topics/migrations/#serializing-values)).
- If the product needs the original name, keep it in a separate `original_name` `CharField` and use it only in `Content-Disposition` when serving the file.
- Every field has an extension allow-list (`FileExtensionValidator`) and a size limit. Django has no built-in size validator: the project writes one.
- Django never deletes the stored file when its row is deleted or the field gets a new file. On a VPS the uploads disk fills up (and PostgreSQL shares it); on S3 every orphan is billed. A service that replaces or deletes a file removes the old one in `transaction.on_commit`, so a rollback never leaves a row pointing to a missing file.

The `default` storage is public: nginx serves it at `MEDIA_URL`, and S3 serves it from `public/`. Use it only for files meant to be world-readable, such as avatars or product images. A user-sensitive file (IDs, invoices, contracts) needs a storage nothing serves publicly and a download operation that looks the file up with a selector scoped to the caller; the template ships neither. In development uploads go to `media/` at the repository root (`/app/media` in the container).

## Permissions

Django writes uploaded files with mode `0o644` and directories with `0o755` (`FILE_UPLOAD_PERMISSIONS`, `FILE_UPLOAD_DIRECTORY_PERMISSIONS`), so the host's nginx can read public files. A container umask of `027` without these settings would leave files nginx cannot read, and public media would answer 403.

## Endpoint

- The API accepts `application/json` bodies only (`core.api.parsers.JSONParser`), so an upload is a dedicated operation that takes `file: File[UploadedFile]` (both from `ninja`; Django's own `UploadedFile` class fails schema generation) and `Form[...]` fields instead of a JSON body ([Ninja: file uploads](https://django-ninja.dev/guide/files/)). Every operation with a JSON body answers a multipart body with 415 `unsupported_media_type`. Metadata next to the file goes in `Form[...]` fields, not a `Body` schema: Ninja parses a schema part of a multipart request through a request with no content type, which `core.api.parsers.JSONParser` answers with 415 (`ninja/params/models.py` in 1.8.0).
- Pass the upload operation `response=` and `openapi_extra=response_docs(...)` like any other.
- A download declares its 200 with the file's media type in `openapi_extra` (`"content": {"application/pdf": {"schema": {"type": "string", "format": "binary"}}}`), and returns an `HttpResponse`, which Ninja keeps as is ([Ninja: returning an HttpResponse](https://django-ninja.dev/guide/responses/#returning-a-django-httpresponse)). `ApiContractMiddleware` negotiates `Accept` against that media type: `Accept: application/pdf` gets the file, `Accept: application/json` a 406.
- The output schema returns the file's absolute URL, built from the request when the view has one.

## Images

- Use `ImageField`, and add Pillow (latest release, pinned with `==`) only then: it checks that the file really decodes as an image.
- Keep `Image.MAX_IMAGE_PIXELS` at its default, which protects against decompression bombs, and consider re-encoding uploads to strip EXIF data such as GPS coordinates.
- Never accept SVG or HTML: they can run script when opened.

## Limits and content type

- The per-field limit must be at most the proxy's `client_max_body_size` (20 MB in the nginx example). Above it, nginx answers 413 `request_too_large` before Django sees the request.
- Do not trust the client's `Content-Type`. The extension allow-list plus the `nosniff`, sandbox CSP and forced-download headers on `/media/` (see [NEXT-STEPS.md](NEXT-STEPS.md)) decide how a file is served.

Django keeps up to 2.5 MB of a request body or an upload in memory (`DATA_UPLOAD_MAX_MEMORY_SIZE`, `FILE_UPLOAD_MAX_MEMORY_SIZE`) and accepts at most 100 files per request (`DATA_UPLOAD_MAX_NUMBER_FILES`). The three are set explicitly, at Django's defaults, in `config/settings/base.py`: change them there, and keep the proxy's `client_max_body_size` above the largest upload you allow. There is no global file-size cap: each field sets its own ([Names](#names)).

## S3-compatible storage (optional)

By default uploads stay on the VPS, in the uploads folder, which is the cheapest option. To keep them in a bucket on AWS S3 or an S3-compatible service (Cloudflare R2, DigitalOcean Spaces, Backblaze B2, MinIO, Hetzner Object Storage) without changing code:

1. Build the image with the `s3` extra: set `DOCKER_PROD_UV_EXTRAS=s3` in `docker/prod/.env`, and compose passes it as the `UV_EXTRAS` build arg. The default image carries no boto3 (about 30 MB less).
2. Set `DJANGO_STORAGE_BACKEND=s3`, `DJANGO_AWS_STORAGE_BUCKET_NAME`, `DJANGO_AWS_S3_REGION_NAME` and, for providers other than AWS, `DJANGO_AWS_S3_ENDPOINT_URL`. Credentials go in `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY`, which boto3 reads; they are never Django settings.
3. Rebuild and restart: `docker compose -f docker/prod/compose.yaml up -d --build`.

Files live under `public/` and are served by the bucket, or by a CDN through `DJANGO_AWS_S3_CUSTOM_DOMAIN`. Names never collide (`file_overwrite=False`) and objects get no ACL, so access comes only from the bucket policy. That policy must make `public/*` readable and nothing else:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "PublicUploadsOnly",
      "Effect": "Allow",
      "Principal": "*",
      "Action": "s3:GetObject",
      "Resource": "arn:aws:s3:::<bucket>/public/*"
    }
  ]
}
```

Without the policy, public URLs return 403.

- The nginx headers for `/media/` (`nosniff`, the `sandbox` CSP, attachment for HTML and SVG) do not apply to a bucket. If users can upload types a browser could run, set `ContentDisposition: attachment` and the `ContentType` per object (django-storages' `object_parameters` option or `get_object_parameters()`), or keep those types out with the extension allowlist.
- Moving from the uploads folder: `aws s3 sync /srv/project-name/uploads/public s3://<bucket>/public` (add `--endpoint-url` for providers other than AWS), then switch the variables.
- Compose still mounts the uploads folder and `start.sh` still checks that it is writable; with S3 it stays empty.
- `makemigrations --check` shows no change: fields use the `default` storage alias, not the backend.

## Tests

Tests store uploads in memory (`InMemoryStorage`, set in the root `conftest.py`), so they never write to disk.
