# Clients

How each kind of client signs in and calls `/api/v1/`. The account flows (sign up, log in, codes, passwords, sessions) are allauth's; its [specification](https://docs.allauth.org/en/latest/headless/openapi-specification/) lists every request, and the [Bruno collection](../bruno/README.md) sends the usual ones.

| Client | Signs in under | Sends |
| --- | --- | --- |
| Next.js, React or any browser app | `/_allauth/browser/v1/` | the session cookie, plus `X-CSRFToken` on writes |
| Mobile or desktop app | `/_allauth/app/v1/` | `X-Session-Token` |
| Another server | `/identity/o/api/token` | `Authorization: Bearer` |

A 401 from the API means that there is no session, or that it still has a step to finish. Signing up and logging in may answer 401 too, with the pending step in `data.flows` (`verify_email`, or `mfa_authenticate` with [MFA](auth/README.md#mfa)): do that step with the same cookie or token. Otherwise, sign in again.

Two emails link to pages of your frontend, under `FRONTEND_URL` (`HEADLESS_FRONTEND_URLS` in `config/settings/base.py`):

| Page | Who gets the link |
| --- | --- |
| `/account/password/reset` | Whoever signs up with an address that has an account |
| `/account/signup` | Whoever resets the password of an address without one |

## Browser

Serve the frontend and the API from one origin. There is then no CORS, and scripts never see the credential: the session cookie is `HttpOnly`.

- In production, let the host's nginx send the API's paths to Django and every other path to the frontend ([below](#nextjs-in-production)).
- In development, let the frontend's server proxy those two paths.

Next.js:

```js
// next.config.mjs
const api = process.env.API_ORIGIN; // http://localhost:8000; "next build" stores it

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

Next passes `X-Forwarded-For` on as the client sent it and adds nothing. If it also proxies in production, keep a proxy that appends to that header in front of Next, and count only that one in `DJANGO_TRUSTED_PROXY_COUNT`: otherwise a client chooses its own IP and escapes the rate limits.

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

A Server Component calls Django itself, with the visitor's cookies and address:

```js
import { cookies, headers } from "next/headers";

const response = await fetch(`${process.env.API_ORIGIN}/api/v1/users/me/`, {
  headers: {
    Cookie: (await cookies()).toString(),
    "X-Forwarded-For": (await headers()).get("x-forwarded-for") ?? "",
  },
  cache: "no-store",
});
```

A Server Component cannot pass on a new cookie, so the visit does not extend the session: call the API from the browser too.

### Next.js in production

On the server of [deploy.md](deploy.md), with `next start -H 127.0.0.1 -p 3000`: Next listens on every address by default, and whoever reaches it past nginx chooses their own IP. In the nginx sample, replace `location /` with these two:

```nginx
location / {
    proxy_pass http://127.0.0.1:3000;
}

location ~ ^/(_allauth|identity|static)/ {
    limit_req zone=per_ip burst=40 nodelay;
    limit_req zone=sign_in burst=20 nodelay;
    proxy_pass http://127.0.0.1:8000;
}
```

Server Components need a way in of their own. Django answers only to its domain, and `fetch` does not send a `Host` you set. Add this server to the same file, and set `API_ORIGIN=http://127.0.0.1:8001` for both `next build` and `next start`:

```nginx
server {
    listen 127.0.0.1:8001;

    location / {
        proxy_set_header Host example.com;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-For $http_x_forwarded_for;
        proxy_pass http://127.0.0.1:8000;
    }
}
```

### Frontend on another subdomain

`app.example.com` calling `api.example.com` without a proxy needs `CORS_ALLOWED_ORIGINS` and `DJANGO_CSRF_TRUSTED_ORIGINS` set to the frontend's origin, `credentials: "include"` on every `fetch`, and a CSRF cookie that the other subdomain can read: `DJANGO_CSRF_COOKIE_DOMAIN=.example.com`, which also renames it to `__Secure-csrftoken`. List the origin in the `$cors_origin` map of the nginx sample too, or the browser cannot read the errors that nginx answers by itself.

Every subdomain of `example.com` can then read and set that cookie: do it only if you control them all. A frontend on another site cannot use the cookie (`SameSite=Lax`): proxy it.

## Mobile and desktop

- Keep `meta.session_token` in the platform's protected store (Keychain, Keystore) and send it as `X-Session-Token`.
- Replace it whenever a response carries a new one: signing in and changing the password do.
- 410 from `/_allauth/`, or 401 from `/api/` with no step pending, means it ended: discard it and sign in again. It lasts 30 days, or 14 without use ([security.md#session-lifetime](security.md#session-lifetime)).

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

   Both names are in `core.api.auth`. `request.user` is anonymous; `request.auth.client_id` names the caller. The contract does not show the scope: write it in the operation's `description`.
2. In the admin, add a client (OpenID Connect, Clients): scopes and default scopes `stock:read`, grant types `client_credentials`. The secret is shown once.
3. The other server trades them for a token that lasts an hour, and asks for a new one on a 401:

   ```bash
   curl -u "$CLIENT_ID:$CLIENT_SECRET" -d grant_type=client_credentials https://api.example.com/identity/o/api/token
   curl -H "Authorization: Bearer $ACCESS_TOKEN" https://api.example.com/api/v1/stock/
   ```

A token without the operation's scope is a 401 too, as in allauth: if a new token gets another 401, compare the `scope` that came with it.

One client per integration. Deleting it ends its tokens at once. To change a secret, add a second client, move the server to it and delete the first. To end one token: `curl -u "$CLIENT_ID:$CLIENT_SECRET" -d token="$ACCESS_TOKEN" https://api.example.com/identity/o/api/revoke`. Requests count per IP, at the `user` rate ([api.md#throttling](api.md#throttling)).

## Typed clients

Two contracts: this API's, [openapi.json](openapi.json), and allauth's, which the development server serves. For example, with [openapi-typescript](https://openapi-ts.dev/):

```bash
npx openapi-typescript docs/openapi.json -o api.d.ts
npx openapi-typescript http://localhost:8000/_allauth/openapi.json -o auth.d.ts
```

In this API's types each operation has the name of its `operationId`, such as `users_me_get`. allauth's have none: use the path.
