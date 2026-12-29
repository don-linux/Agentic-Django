# File uploads

No file field ships. Conventions for the first one ([Django: file uploads](https://docs.djangoproject.com/en/stable/topics/http/file-uploads/)).

## Names

- `upload_to` is a top-level function that discards the client's name and returns `<app>/<field>/<uuid hex><.ext>`.
- Keep the original name, if needed, in a separate `original_name` field.
- Each field has a `FileExtensionValidator` allow-list and its own size validator.
- Django never deletes the old file: the service that replaces or deletes one removes it in `transaction.on_commit`.
- The `default` storage is public. Sensitive files (IDs, invoices) need a private storage and a download operation scoped to the caller.

## Permissions

`FILE_UPLOAD_PERMISSIONS = 0o644` so the host's nginx can read public files.

## Endpoint

- The API takes JSON only, so an upload is its own operation with `file: File[UploadedFile]` and `Form[...]` fields ([Ninja: file uploads](https://django-ninja.dev/guide/files/)).
- A download declares its media type in `openapi_extra` and returns an `HttpResponse`.
- The output schema returns the file's absolute URL.

## Images

Use `ImageField` with Pillow (pinned). Keep `Image.MAX_IMAGE_PIXELS`. Never accept SVG or HTML.

## Limits and content type

- Keep each field's limit below nginx's `client_max_body_size` (20 MB in the example).
- Never trust the client's `Content-Type`; nginx serves `/media/` with `nosniff` and a sandbox CSP ([deploy.md#nginx](deploy.md#nginx)).

## S3-compatible storage (optional)

1. Set `DOCKER_PROD_UV_EXTRAS=s3` (adds boto3 to the image).
2. Set `DJANGO_STORAGE_BACKEND=s3`, `DJANGO_AWS_STORAGE_BUCKET_NAME`, `DJANGO_AWS_S3_REGION_NAME`, `DJANGO_AWS_S3_ENDPOINT_URL` (non-AWS), `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`.
3. `docker compose -f docker/prod/compose.yaml up -d --build`.
4. Bucket policy: only `public/*` readable ([django-storages S3](https://django-storages.readthedocs.io/en/latest/backends/amazon-S3.html)):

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

nginx's `/media/` headers do not apply to a bucket: set `ContentDisposition: attachment` per object for types a browser could run.
