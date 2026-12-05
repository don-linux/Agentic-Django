# 0010. User extends AbstractBaseUser and PermissionsMixin, not AbstractUser

- Status: Accepted
- Date: 2026-11-22
- Amended: 2026-12-05 (the async creators were removed: nothing in the template calls them)

## Context

`User` logs in with its email and has a single `name` field. `AbstractUser` brings `username`, `first_name` and `last_name`, and Django's `UserManager` is built around `username`. A model that extends `AbstractUser` and sets those fields to `None` keeps three problems:

- The async creators inherited from Django's `UserManager`, `acreate_user` and `acreate_superuser`, still require `username` and fail with `TypeError` on every call. No type checker catches it.
- The removed fields and the narrower creator signatures need type-checker suppressions.
- An email-first manager ends up overriding `UserManager._create_user`, an undocumented private helper of Django.

Django's guide covers this case. Its `UserManager` is meant for models whose fields match Django's default user, `username` included. Any other model "needs a custom manager that extends `BaseUserManager`" ([Writing a manager for a custom user model](https://docs.djangoproject.com/en/6.1/topics/auth/customizing/#writing-a-manager-for-a-custom-user-model)).

## Decision

`User` extends `AbstractBaseUser` and `PermissionsMixin`, and declares `is_staff`, `is_active` and `date_joined` itself, with `AbstractUser`'s exact options. `UserManager` extends `BaseUserManager` and implements `create_user` and `create_superuser`, both taking the email first. It has no async creators: the template has no async code that would call them, and `BaseUserManager` brings none, so a project that needs them writes them on top of `_build_user`. The rule is in [AGENTS.md](../../AGENTS.md#data) and [ARCHITECTURE.md](../ARCHITECTURE.md#layers).

## Consequences

**What it gives:**

- `create_user` and `create_superuser` work, with the email first.
- No type-checker suppression on the model or the manager.
- The manager uses only `BaseUserManager`'s documented API.

**What the model does not have:**

- `user.username`, `user.first_name` and `user.last_name` raise `AttributeError`. allauth checks with `hasattr`, so it is unaffected (`ACCOUNT_USER_MODEL_USERNAME_FIELD = None`).
- `User.email_user`, `User.username_validator` and `UserManager.with_perm`.

**What to keep in mind:**

- An async creator added later hashes the password on the event loop, as Django's own `UserManager` does, so `_build_user` stays free of queries.
- `is_active` is annotated with its own field type, as the other fields, not with the union django-stubs gives `AbstractBaseUser.is_active` ([typing.md](../typing.md#model-field-annotations)).
- Do not switch `User` to `AbstractUser` without a new record: Django's `username`-shaped creators would come back.

## Alternatives

- **Keep `AbstractUser` and also override `acreate_user` and `acreate_superuser`:** rejected. Every override needs two more suppressions, the `= None` lines stay, and the model keeps depending on Django's `username`-shaped manager.
- **Override `UserManager._create_user_object`:** rejected. It is private and undocumented.
- **Also inherit `core.models.PublicIdModel`:** rejected. It would move `public_id` in `_meta.fields` and add a third `Meta` parent, for no gain; `User` declares `public_id` itself ([0003](0003-public-uuidv7-ids.md)).
