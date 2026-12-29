# Optional authentication features

Accounts sign up with email and password, verified by a code. Everything below is off. Threats and residual risks: [threat-model.md](threat-model.md).

Whichever you turn on: test every new route for anonymous and logged-in clients, add the emails it sends ([../email.md#templates](../email.md#templates)), and update [../api.md#out-of-scope-_allauth](../api.md#out-of-scope-_allauth).

## MFA

`allauth.mfa` is installed with `MFA_SUPPORTED_TYPES = []` ([allauth MFA](https://docs.allauth.org/en/latest/mfa/index.html)). To offer TOTP and recovery codes:

1. Set `MFA_SUPPORTED_TYPES = ["totp", "recovery_codes"]` in `config/settings/base.py`.
2. Replace `apps/users/tests/http/test_mfa.py` with tests for setup, an MFA login and recovery codes.
3. Add `templates/mfa/email/` overrides and `password_set`.
4. Keep the server clock synchronized (`timedatectl status`).
5. allauth stores the TOTP secrets in clear unless you encrypt them. Add `fernet()` and the settings it reads ([../cookbook/encrypted-fields.md](../cookbook/encrypted-fields.md)), and set `MFA_ADAPTER = "apps.users.adapters.MFAAdapter"`:

   ```python
   class MFAAdapter(DefaultMFAAdapter):
       @override
       def encrypt(self, text: str) -> str:
           return fernet().encrypt(text.encode()).decode()

       @override
       def decrypt(self, encrypted_text: str) -> str:
           return fernet().decrypt(encrypted_text).decode()
   ```

6. With `webauthn`, whose authenticators carry a name the user chose, `user_anonymize` must also clear that name from the admin history of a deleted one.
7. The admin login does not ask for it ([../security.md#admin-lockout](../security.md#admin-lockout)).
8. For valuable data, shorten the sessions of every account: `SESSION_ABSOLUTE_AGE` to 24 h and `SESSION_COOKIE_AGE` to 1 h for browsers and the admin, and `SESSION_APP_ABSOLUTE_AGE` and `SESSION_APP_IDLE_AGE` for apps ([../security.md#session-lifetime](../security.md#session-lifetime)).

## Phone

allauth's phone routes are mounted, but `AccountAdapter.clean_phone` refuses every number ([allauth phone](https://docs.allauth.org/en/latest/account/phone.html)). To use SMS codes:

1. Store the number (a `User` field with a conditional `UniqueConstraint`, and a migration).
2. Implement `clean_phone`, `get_phone`, `set_phone`, `set_phone_verified`, `get_user_by_phone` in `apps/users/adapters.py`.
3. Implement `send_verification_code_sms` with your provider; never log the code.
4. Set `ACCOUNT_LOGIN_METHODS = {"email", "phone"}` and add `"phone*"` to `ACCOUNT_SIGNUP_FIELDS`.
5. Update `apps/users/tests/http/test_phone.py`, and clear the number in `user_anonymize` ([../user-deletion.md#anonymize](../user-deletion.md#anonymize)).

## OAuth

`allauth.socialaccount` is not installed ([allauth social accounts](https://docs.allauth.org/en/latest/socialaccount/index.html)). To add a provider:

1. Use the extra `django-allauth[headless,idp-oidc,mfa,socialaccount]` and `uv lock`.
2. Add `"allauth.socialaccount"` and the provider app to `THIRD_PARTY_APPS`, configure `SOCIALACCOUNT_PROVIDERS`, `migrate`.
3. Add `path("accounts/", include("allauth.urls"))` to `config/urls.py` and a `socialaccount_login_error` page to `build_headless_frontend_urls`.
4. The redirect is for browsers. An app gets the provider's token with its SDK and posts it to `/_allauth/app/v1/auth/provider/token`, which allauth supports for Google, Apple, Facebook and OpenID Connect.
5. Add a `DefaultSocialAccountAdapter` subclass to `apps/users/adapters.py` and set `SOCIALACCOUNT_ADAPTER` to it. Its `populate_user` calls `super()` and fills `User.name` from `data`, since allauth only knows a first and a last name.
6. Delete the user's `SocialAccount` and `SocialToken` rows in `user_anonymize`, with a test, and let a user without a password [delete the account](../user-deletion.md#anonymize).
