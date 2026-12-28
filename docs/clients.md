# Clients

How each kind of client signs in and calls `/api/v1/`. The account flows (sign up, log in, codes, passwords, sessions) are allauth's; its [specification](https://docs.allauth.org/en/latest/headless/openapi-specification/) lists every request.

| Client | Signs in under | Sends |
| --- | --- | --- |
| Next.js, React or any browser app | `/_allauth/browser/v1/` | the session cookie, plus `X-CSRFToken` on writes |
| Mobile or desktop app | `/_allauth/app/v1/` | `X-Session-Token` |
| Another server | `/identity/o/api/token` | `Authorization: Bearer` |

A 401 from the API means the session ended: sign in again.

## Browser

Serve the frontend and the API from one origin. There is then no CORS, and scripts never see the credential: the session cookie is `HttpOnly`.

- In production, let the host's proxy send `/api/` and `/_allauth/` to Django and every other path to the frontend.
- In development, let the frontend's server proxy those two paths.

Next.js:

```js
// next.config.mjs
const api = process.env.API_ORIGIN; // http://localhost:8000

export default {
  // The API's paths end with "/", which Next would redirect.
  skipTrailingSlashRedirect: true,
  async rewrites() {
    return [
      { source: "/api/:path*/", destination: `${api}/api/:path*/` },
      { source: "/_allauth/:path*", destination: `${api}/_allauth/:path*` },
    ];
  },
};
```

Set `DJANGO_CSRF_TRUSTED_ORIGINS` to the frontend's origin. In development `CORS_ALLOWED_ORIGINS` does it (`http://localhost:3000`).

If Next also proxies in production, as on a host without a proxy of your own, it is one more hop: count it in `DJANGO_TRUSTED_PROXY_COUNT`, or every visitor shares one IP and one rate limit, and accept traffic only from it, or a client can forge its IP.

Before the first write, `GET /_allauth/browser/v1/config` sets the CSRF cookie: `csrftoken` in development, `__Host-csrftoken` in production. Read it again for every write, because signing in changes it:

```js
const csrfToken = () =>
  document.cookie.match(/(?:^|; )(?:__Host-|__Secure-)?csrftoken=([^;]+)/)?.[1] ?? "";

const patch = (path, body) =>
  fetch(path, {
    method: "PATCH",
    headers: { "Content-Type": "application/json", "X-CSRFToken": csrfToken() },
    body: JSON.stringify(body),
  });
```

A Server Component calls Django directly and forwards the visitor's cookies:

```js
import { cookies } from "next/headers";

const response = await fetch(`${process.env.API_ORIGIN}/api/v1/users/me/`, {
  headers: { Cookie: (await cookies()).toString() },
  cache: "no-store",
});
```

A Server Component cannot pass on a new cookie, so the visit does not extend the session: call the API from the browser too.

### Frontend on another subdomain

`app.example.com` calling `api.example.com` without a proxy needs `CORS_ALLOWED_ORIGINS` and `DJANGO_CSRF_TRUSTED_ORIGINS` set to the frontend's origin, `credentials: "include"` on every `fetch`, and a CSRF cookie that the other subdomain can read. A `__Host-` cookie cannot be shared, so change it in `config/settings/production.py`; the session cookie stays as it is:

```python
CSRF_COOKIE_NAME = "__Secure-csrftoken"
CSRF_COOKIE_DOMAIN = ".example.com"
```

Every subdomain of `example.com` can then read and set that cookie: do it only if you control them all. A frontend on another site cannot use the cookie (`SameSite=Lax`): proxy it.

## Mobile and desktop

- Keep `meta.session_token` in the platform's protected store (Keychain, Keystore) and send it as `X-Session-Token`.
- Replace it whenever a response carries a new one: signing in and changing the password do.
- 401 from `/api/` or 410 from `/_allauth/` means it ended: discard it and sign in again. It lasts 14 days, or 7 without use ([security.md#session-lifetime](security.md#session-lifetime)).

## Another server

A server signs in as itself, with the OAuth 2.0 [client credentials grant](https://www.rfc-editor.org/rfc/rfc6749#section-4.4) of [allauth's provider](https://docs.allauth.org/en/latest/idp/openid-connect/index.html). It reaches only the operations that name a scope, never those of a signed-in user.

1. List the scope in `IDP_OIDC_SCOPE_CHOICES` (`config/settings/base.py`) and protect the operation:

   ```python
   @router.get(
       "/stock/",
       auth=ClientToken(scope="stock:read"),
       response={200: list[StockOut], **ERRORS},
   )
   @paginate
   def stock_list(request: ClientRequest) -> QuerySet[Stock]: ...
   ```

   Both names are in `core.api.auth`. `request.user` is anonymous; `request.auth.client_id` names the caller.
2. In the admin, add a client (OpenID Connect, Clients): scopes and default scopes `stock:read`, grant types `client_credentials`. The secret is shown once.
3. The other server trades them for a token that lasts an hour, and asks for a new one on a 401:

   ```bash
   curl -u "$CLIENT_ID:$CLIENT_SECRET" -d grant_type=client_credentials https://api.example.com/identity/o/api/token
   curl -H "Authorization: Bearer $ACCESS_TOKEN" https://api.example.com/api/v1/stock/
   ```

One client per integration. Deleting it ends its tokens at once.

## Typed clients

Generate types from [openapi.json](openapi.json), for example with [openapi-typescript](https://openapi-ts.dev/): `npx openapi-typescript docs/openapi.json -o api.d.ts`. The function names come from each operation's `operationId` (`users_me_get`).
