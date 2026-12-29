# File uploads

No file field ships. A whole example, from the model to the download: [cookbook/private-files.md](cookbook/private-files.md).

## Public and private

| Storage | Who reads it | Where |
| --- | --- | --- |
| `default` | Anyone with the URL | `uploads/public/`, which nginx serves at `/media/`, or `public/` in the bucket |
| `private` | Who your operation lets | `uploads/private/`, or `private/` in the bucket |

Avatars and product pictures are public. IDs, invoices and anything about one user are private: `FileField(storage=...)` takes a function that returns `storages["private"]`.

## Names

- `upload_to` is a top-level function that discards the client's name and returns `<app>/<uuid hex><.ext>`.
- Keep the original name, if needed, in a field of its own.
- Each field that takes uploads has a `FileExtensionValidator` allow-list, and the service refuses a file over its limit.
- Django never deletes the old file. The service that replaces or deletes one enqueues a task that removes it and retries, since the storage may not answer ([example](cookbook/private-files.md)).

## Permissions

Public files are `0644`, so that the host's nginx can read them. Private ones are `0600`.

## Endpoint

- An upload is its own `POST`. With other data, `body: DocumentIn, file: File[UploadedFile]` takes two parts: the file, and `body` as JSON, checked like any request ([Ninja: extra fields](https://django-ninja.dev/guide/files/#request-files-with-extra-fields)). `Form[...]` ignores a key it does not know.
- The output schema gives a public file's absolute URL: `request.build_absolute_uri(photo.image.url)`.

## Images

- `uv add --no-sync pillow` with `==`: `ImageField` needs it. Never accept SVG or HTML.
- A photo carries the place it was taken in its EXIF data. Store a new copy of what users upload ([Pillow: exif_transpose](https://pillow.readthedocs.io/en/stable/reference/ImageOps.html#PIL.ImageOps.exif_transpose)):

```python
# A small file can hold a huge picture. Decoding takes some 12 bytes a pixel, 300 MiB for
# this many, out of DOCKER_PROD_DJANGO_MEM_LIMIT.
MAX_PIXELS = 25_000_000


def image_clean(*, upload: UploadedFile[bytes]) -> ContentFile[bytes]:
    """The same picture as a JPEG, upright and with no metadata but its colors."""
    msg = "Upload a JPEG, PNG or WebP picture of up to 25 megapixels."
    refused = ValidationError({"image": ValidationError(msg, code="invalid_image")})
    try:
        with Image.open(upload, formats=["JPEG", "PNG", "WEBP"]) as source:
            # Only the header has been read so far.
            if source.width * source.height > MAX_PIXELS:
                raise refused
            colors = source.info.get("icc_profile")
            image = ImageOps.exif_transpose(source).convert("RGB")
    except (
        OSError,
        SyntaxError,
        ValueError,
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
    ) as error:
        raise refused from error
    image.info.clear()
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", icc_profile=colors)
    return ContentFile(buffer.getvalue(), name="image.jpg")
```

Test a photo with a location, a text file named `.jpg` and a picture over the limit.

## Limits and content type

- Keep each field's limit below nginx's `client_max_body_size` (20 MB in the example).
- Never trust the client's `Content-Type`; nginx serves `/media/` with `nosniff` and a sandbox CSP ([deploy.md#nginx](deploy.md#nginx)).

## S3-compatible storage (optional)

1. Set `DOCKER_PROD_UV_EXTRAS=s3` (adds boto3 to the image).
2. Set `DJANGO_STORAGE_BACKEND=s3`, `DJANGO_AWS_STORAGE_BUCKET_NAME`, `DJANGO_AWS_S3_REGION_NAME`, `DJANGO_AWS_S3_ENDPOINT_URL` (non-AWS), `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`.
   boto3 reads the two keys, not the settings: with [secret files](security.md#secret-files), mount a credentials file instead and set `AWS_SHARED_CREDENTIALS_FILE` to its path ([boto3: credentials](https://docs.aws.amazon.com/boto3/latest/guide/credentials.html)).
   URLs carry the host of the endpoint, so the clients must reach it. `DJANGO_AWS_S3_CUSTOM_DOMAIN`, a host without a scheme, replaces it for public files, never for signed ones; a server that takes the bucket in the path (RustFS, SeaweedFS) needs `<host>/<bucket>`.
3. `docker compose -f docker/prod/compose.yaml up -d --build`.
4. Bucket policy: only `public/*` readable ([django-storages S3](https://django-storages.readthedocs.io/en/latest/backends/amazon-S3.html)). On AWS, first turn off `BlockPublicPolicy` and `RestrictPublicBuckets` for this bucket:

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

nginx's `/media/` headers do not apply to a bucket. `core.s3.S3Storage` stores the type of the file's extension, never the one that the client sent. If a field accepts a type that a browser could run, add `"ContentDisposition": "attachment"` for it there.
