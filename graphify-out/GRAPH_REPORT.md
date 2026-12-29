# Graph Report - Agentic-Django  (2026-12-29)

## Corpus Check
- 298 files · ~100,769 words
- Verdict: corpus is large enough that graph structure adds value.

## Summary
- 3490 nodes · 7469 edges · 220 communities (168 shown, 52 thin omitted)
- Extraction: 93% EXTRACTED · 7% INFERRED · 0% AMBIGUOUS · INFERRED: 487 edges (avg confidence: 0.91)
- Token cost: 304,932 input · 0 output

## Community Hubs (Navigation)
- Login, Security Events & Verified Users
- Test Accounts, Pytest & Typing
- Session Lifetime & Admin Lockout Tests
- Agent Rules, Architecture & API Guides
- User Services & Anonymization Tests
- Shared Pytest Fixtures
- Browser Client & Error View Tests
- User Model, Manager & Primary Email
- User Admin Permission Tests
- User & Email Admin
- Image Publish Workflow
- API Throttles & Schema Tests
- Security, Clients & Production Launch
- Production Deploy Checks
- Emailed Codes & Notification Tests
- Core Middleware
- Sentry Event Filtering
- Compose File Tests
- User Admin Forms
- Users API Views
- Gunicorn & JSON Logging Tests
- CI, Publishing & Recipe Checks
- Headless Auth & Convention Tests
- API Schemas & Storable Text
- Allauth Views & URLs
- Hard Delete Command Tests
- Valkey Cache Backend
- Typing, Check Script & Maintenance Skill
- Deploy, Backups & Secret Guards
- Environment Example, Pin & Backup Tests
- Dependabot Configuration
- Valkey Test Fixtures & Key Tests
- Decisions & Cookbook Index
- Session List & Sign Out
- Environment Settings Loader
- Database & Env File Settings Tests
- Production Settings & Logging Tests
- Hard Delete Command, Queryset & Initial Migration
- Celery Task Logging
- API Exception Handlers
- Celery Settings & Production API Docs Tests
- Settings Modules & Guards
- CI Workflow & Production Smoke Test
- Security Event Signals
- Account Email Tests
- Background Tasks & Server Clients
- API Error Format Tests
- Cache Outage Tests
- User Manager Tests
- Secret Key Rotation & Route Tests
- REST Conventions & Upload Tests
- Dependency Audit Workflow
- Environment Value Types
- Celery Worker Tests
- README & Bruno Overview
- Account Adapter
- Organizations Recipe & Factories
- CI Docker Build Steps
- Primary Email Conflict Tests
- Email Text Templates
- Add Endpoint Skill & Idempotency
- Domain Errors & Error Contract
- OpenAPI Conformance Tests
- Pinned Tools & CI Setup
- Bruno Collection Settings
- Task Enqueueing Tests
- Health Probe Tests
- Production PostgreSQL Service
- Repository Convention Tests
- Client IP & Trusted Proxies
- Storage Settings Tests
- Development, Settings & Testing Guides
- Session Store & Password Rekeying
- Server Client Token Tests
- API Instance & Closed Request Bodies
- BaseModel & Timestamps
- Anonymize User Command
- Email Address Admin Tests
- Cache Circuit Breaker Tests
- Request ID Middleware Tests
- Production Valkey Service
- Organizations Recipe & Signup Form
- Email Template Tests
- User Factory & Users API Tests
- JSON Error Helpers
- Argon2 Password Hasher
- Production Compose & S3 Storage
- CSRF & Credential Tests
- Access Denied Events
- Bruno: Verify Email
- Bruno: Update Me
- Bruno: Delete Account
- Bruno: Update User
- Bruno: End Session
- JSON Log Formatters & Probe Filter
- Production Image Build
- Production Celery Worker
- Threat Model, Email & MFA
- Account Deletion Tests
- Bruno: Sign Up
- Bruno: Log In
- Bruno: Request Password Reset
- Settings Sources & Secrets Directory
- Local Settings Guard
- Pagination & Ninja Test Support
- Error View Tests
- Production Celery Beat
- Production Django Service
- Task Publishing
- API Authentication Classes
- Session Race Tests
- Development Compose Services
- Production Log Rotation
- User Row Lock
- Query Budget Tests
- Bruno: Resend Code
- Bruno: Current Session
- Bruno: Get Me
- Bruno: List Users
- Bruno: Get User
- Bruno: List Sessions
- Bruno: Log Out
- Password Validation Tests
- Celery Worker Clock & Wait Helpers
- Celery Worker Process Helper
- Celery Worker Test Tasks
- Hung Server Test Sockets
- Valkey Settings Tests
- Development Image Build
- Development Celery Worker
- Production Service Dependencies
- Private Files & Report Models Recipe
- Outbox Recipe
- CI Job Steps
- Pre-commit Hooks
- Anonymize Command Tests
- Authenticator Admin Tests
- Debug Report Redaction
- Request ID Log Filter
- Session Lifetime & Record Middleware
- Development Celery Beat
- Development Django Service
- Encrypted Fields Recipe
- CI Jobs
- CI Test Services
- CI Tool Versions
- Allauth Adapters
- Email Added Notification
- Content Security Policy Tests
- API Error Response Tests
- Local Settings Tests
- Development Environment Variables
- Production Health Checks
- Gunicorn Configuration
- Background Report Recipe
- Cache Breaker Registry
- Session Token Strategy
- OAuth Client Test Helpers
- Valkey Outage HTTP Tests
- Development Health Checks
- Development PostgreSQL Service
- CI PostgreSQL Environment
- Markdown Lint Rules
- Headless Adapter & Public Id
- User Id by Email
- Bruno Folder: Sign Up
- Bruno Folder: Verify Email
- Bruno Folder: Log In
- Bruno Folder: Me
- Bruno Folder: Users
- Bruno Folder: Sessions
- Bruno Folder: Change Password
- Bruno Folder: Log Out
- Bruno Folder: Reset Password
- Context Words Validator
- Production Volumes & Mounts
- Production Environment Variables
- Private Files Upload & PDF Check
- CI Test Job
- Broker Publish Fixtures
- Devcontainer Compose File
- Bruno Local Environment
- Admin Lockout Callables
- Session Cookie Authentication
- Maximum Length Validator
- Trusted Proxies Fixture
- Readiness Tests
- Cache Header Test Views
- Error Test Views
- Host Prefix Cookie Tests
- Production Schema & Docs Tests
- Celery Log Context Task
- Append-only Ledger Recipe
- Report List & Detail Endpoints
- Session Limit Fixture
- Page Size Tests
- Forwarded Chain Strategy
- Duplicate Schema Component Test
- Shared Throttle Integration Test
- email_changed_subject.txt (Subject: Your email address was c
- email_deleted_subject.txt (Subject: An email address was rem
- password_changed_subject.txt (Subject: Your password was cha
- password_reset_subject.txt (Subject: Your password was reset

## God Nodes (most connected - your core abstractions)
1. `User` - 232 edges
2. `verified_user()` - 140 edges
3. `UserFactory` - 71 edges
4. `log_in()` - 68 edges
5. `load_settings()` - 46 edges
6. `load_production_settings()` - 43 edges
7. `ValkeyCache` - 41 edges
8. `post_login()` - 38 edges
9. `session_token()` - 38 edges
10. `Decisions` - 38 edges

## Surprising Connections (you probably didn't know these)
- `InvitationThrottle (organizations.invitation)` --implements--> `UserThrottle`  [EXTRACTED]
  docs/cookbook/organizations.md → core/api/throttling.py
- `Plain Django Ninja` --rationale_for--> `UserThrottle`  [INFERRED]
  docs/DECISIONS.md → core/api/throttling.py
- `Upstream workarounds tracked until fixed` --references--> `UserThrottle`  [INFERRED]
  docs/typing.md → core/api/throttling.py
- `OutboxMessage` --implements--> `BaseModel`  [EXTRACTED]
  docs/cookbook/outbox.md → core/models.py
- `ReportRunIn` --implements--> `InputSchema`  [EXTRACTED]
  docs/cookbook/background-report.md → core/api/schemas.py

## Import Cycles
- None detected.

## Hyperedges (group relationships)
- **Model-to-endpoint recipe layers** — _agents_skills_add_model_endpoint_skill_basemodel, _agents_skills_add_model_endpoint_skill_service_conventions, _agents_skills_add_model_endpoint_skill_selector_rules, _agents_skills_add_model_endpoint_skill_schemas, _agents_skills_add_model_endpoint_skill_operation_declaration, _agents_skills_add_model_endpoint_skill_test_checklist [EXTRACTED 1.00]
- **Three client kinds and how each authenticates** — docs_clients_browser, docs_clients_mobile_desktop, docs_clients_server_client_credentials [EXTRACTED 1.00]
- **Outbox delivery: row, fast path, sweep** — docs_cookbook_outbox_outboxmessage, docs_cookbook_outbox_outbox_add, docs_cookbook_outbox_outbox_deliver_task, docs_cookbook_outbox_outbox_sweep_task, docs_cookbook_outbox_outbox_sweep, docs_cookbook_outbox_celery_beat_schedule [EXTRACTED 1.00]
- **Every way a report ends as done or failed** — docs_cookbook_background_report_report_generate, docs_cookbook_background_report_report_build, docs_cookbook_background_report_report_fail, docs_cookbook_background_report_report_lost, docs_cookbook_background_report_report_generate_killed [EXTRACTED 1.00]
- **Security notification email template chain** — templates_account_email_base_message, templates_account_email_base_notification, templates_account_email_email_added_message [EXTRACTED 1.00]
- **Production refuses a bad environment at load and at start** — docs_decisions_two_layer_environment_guard, docs_security_production_secrets, docs_security_deploy_checks, docs_deploy_start_sh, docs_settings_production [EXTRACTED 1.00]
- **Recipe code that hooks into account erasure** — apps_users_services_user_anonymize, docs_cookbook_organizations_memberships_end, docs_cookbook_private_files_documents_erase, docs_cookbook_audit_log_audit_without_email [INFERRED 0.75]
- **User erasure that holds across backups and restores** — docs_user_deletion_anonymize, docs_deploy_backups, docs_deploy_restore, docs_decisions_backup_line_tested [INFERRED 0.75]
- **API contract compatibility guard** — agents_openapi_regeneration, agents_http_contract_tests, _agents_skills_maintain_django_template_skill_apply_procedure, _github_oasdiff_levels [INFERRED 0.85]
- **Enumeration-safe account state emails (unknown account / account already exists)** — templates_account_email_unknown_account_message, templates_account_email_unknown_account_subject, templates_account_email_account_already_exists_message, templates_account_email_account_already_exists_subject, templates_account_email_unknown_account_message_account_enumeration_prevention [INFERRED 0.85]
- **In-app one-time code flows (email verification and password reset)** — templates_account_email_email_confirmation_message, templates_account_email_email_confirmation_signup_message, templates_account_email_email_confirmation_subject, templates_account_email_password_reset_code_message, templates_account_email_password_reset_code_subject, templates_account_email_email_confirmation_message_in_app_verification_code, templates_account_email_password_reset_code_message_password_reset_by_code [INFERRED 0.85]

## Communities (220 total, 52 thin omitted)

### Community 0 - "Login, Security Events & Verified Users"
Cohesion: 0.06
Nodes (48): test_a_password_change_ends_the_old_sessions_and_issues_a_new_one(), test_a_user_adds_an_email_verifies_it_makes_it_primary_and_logs_in_with_it(), test_logging_out_ends_only_that_session(), test_sign_up_verify_log_in_edit_the_profile_and_log_out(), test_a_reset_ends_every_session_and_the_new_password_logs_in(), test_an_address_another_account_verified_stays_with_that_account(), TestStaffWhoMayOnlyView, test_login_lockout_is_400_too_many_login_attempts_without_retry_after() (+40 more)

### Community 1 - "Test Accounts, Pytest & Typing"
Cohesion: 0.08
Nodes (8): _address(), test_adding_an_address_longer_than_smtp_delivers_is_refused(), test_signup_keeps_the_longest_address_whole(), test_signup_refuses_an_address_longer_than_smtp_delivers(), test_a_password_with_a_context_word_is_refused(), test_signup_refuses_the_service_name_in_a_password(), test_the_words_come_from_the_setting_by_default(), test_words_shorter_than_four_characters_are_ignored()

### Community 2 - "Session Lifetime & Admin Lockout Tests"
Cohesion: 0.08
Nodes (40): _admin_login(), _fail_admin_logins(), _logged_in(), staff(), _staff(), test_a_lockout_holds_one_username_from_one_ip_only(), test_admin_lockout_does_not_block_headless_login(), test_admin_login_locks_after_failure_limit() (+32 more)

### Community 3 - "Agent Rules, Architecture & API Guides"
Cohesion: 0.06
Nodes (28): personalize-django-template skill, Close-out (uv lock, placeholder sweep, rebuild graphify-out, checks, Compose validation), Left for the user (production secrets, SMTP, SECURITY/CONTRIBUTING placeholders, domain invariants), Template placeholders (project, Project, project-name, example.com, project_db, admin@example.com), Personalization questions and derived values (name, slug, Docker name, domain, database, time zone, author, license), AGENTS.md (agent rules), scripts/check.sh (lint / test / openapi), API conventions (+20 more)

### Community 4 - "User Services & Anonymization Tests"
Cohesion: 0.07
Nodes (30): anonymized_email(), sessions_end(), user_anonymize(), user_deactivate(), user_reactivate(), user_scrub_admin_history(), user_update(), UserChanges (+22 more)

### Community 5 - "Shared Pytest Fixtures"
Cohesion: 0.06
Nodes (20): Endpoint test checklist (happy path, 401, 404, 403, 422, business codes, query budget), assert_constant_queries(), _clear_cache(), clear_caches(), _fresh_valkey_breakers(), no_email_rate_limits(), on_commit_errors(), _outside_a_request() (+12 more)

### Community 6 - "Browser Client & Error View Tests"
Cohesion: 0.07
Nodes (22): Browser, test_a_browser_signs_up_uses_the_api_and_logs_out(), test_a_login_from_another_site_is_refused(), test_a_password_change_keeps_this_browser_and_ends_the_other_sessions(), test_both_clients_get_the_views_the_project_replaces(), _call(), test_a_method_the_phone_route_does_not_have_is_405(), test_a_user_has_no_phone() (+14 more)

### Community 7 - "User Model, Manager & Primary Email"
Cohesion: 0.07
Nodes (17): _UserService, SignupForm, UserManager, User, Meta, user_primary_email_sync(), _started(), test_a_signup_code_does_not_bring_the_address_back() (+9 more)

### Community 8 - "User Admin Permission Tests"
Cohesion: 0.10
Nodes (8): _AdminWithReadOnlyLastLogin, _change_data(), _messages(), _staff_with(), TestAdminActiveFlag, TestStaffWithoutSuperuser, TestUserAdmin, TestUserAdminActions

### Community 9 - "User & Email Admin"
Cohesion: 0.10
Nodes (5): AuthenticatorAdmin, EmailAddressAdmin, _is_superuser(), UserAdmin, UserSessionAdmin

### Community 10 - "Image Publish Workflow"
Cohesion: 0.05
Nodes (39): GH_TOKEN, IDENTITY, IMAGE, TAG, jobs, publish, actions, contents (+31 more)

### Community 11 - "API Throttles & Schema Tests"
Cohesion: 0.09
Nodes (12): _signup_at_once(), AnonThrottle, UserThrottle, test_the_api_is_throttled(), _CheckoutThrottle, _ok(), test_a_forged_forwarded_header_does_not_change_the_client(), test_a_subclass_with_a_scope_counts_apart() (+4 more)

### Community 12 - "Security, Clients & Production Launch"
Cohesion: 0.07
Nodes (24): X-Session-Token or session cookie credentials, Clients, Frontend on another subdomain (CORS and shared CSRF cookie), Email links to frontend pages (FRONTEND_URL, HEADLESS_FRONTEND_URLS), Mobile and desktop client (X-Session-Token), Next.js in production behind nginx, Typed clients generated from the OpenAPI contracts, Capacity sizing (RAM, Argon2 memory, connections) (+16 more)

### Community 13 - "Production Deploy Checks"
Cohesion: 0.11
Nodes (19): check_encrypted_connections(), check_public_names(), check_valkey_password(), _is_private(), _is_real(), _is_safe_url(), _check_deploy(), _refused() (+11 more)

### Community 14 - "Emailed Codes & Notification Tests"
Cohesion: 0.10
Nodes (22): _reset(), _reset_request(), test_a_reset_code_works_once(), test_a_reset_code_works_only_in_the_session_that_asked_for_it(), test_the_third_wrong_reset_code_ends_the_flow(), test_the_third_wrong_verification_code_ends_the_flow(), test_a_reset_code_does_not_set_a_password(), test_mixed_case_signup_and_login() (+14 more)

### Community 15 - "Core Middleware"
Cohesion: 0.08
Nodes (9): probe(), ApiCommonMiddleware, ApiJsonErrorMiddleware, ApiNoStoreMiddleware, _forget_request_id(), HealthCheckMiddleware, _plain_text(), _readiness_failure() (+1 more)

### Community 16 - "Sentry Event Filtering"
Cohesion: 0.10
Nodes (18): before_send(), _filtered(), init_sentry(), failed_request(), failed_task(), _leaks(), _sent(), test_a_caller_cannot_turn_tracing_on() (+10 more)

### Community 17 - "Compose File Tests"
Cohesion: 0.13
Nodes (27): _command(), development(), _load(), production(), _run_valkey_command(), test_a_server_that_a_provider_runs_can_be_left_out(), test_beat_is_optional(), test_devcontainer_copies_a_missing_env_file_and_keeps_an_existing_one() (+19 more)

### Community 18 - "User Admin Forms"
Cohesion: 0.09
Nodes (11): _UserAction, _clean_unique_email(), UserAdminChangeForm, Meta, UserAdminCreationForm, Meta, _on_login(), _creation_form() (+3 more)

### Community 19 - "Users API Views"
Cohesion: 0.10
Nodes (14): AccountDeleteIn, UserOut, users_get(), users_list(), users_me_delete_account(), users_me_get(), users_me_update(), users_update() (+6 more)

### Community 20 - "Gunicorn & JSON Logging Tests"
Cohesion: 0.13
Nodes (18): JsonFormatter, _access_atoms(), _access_record(), _boom(), _configure_gunicorn(), _gunicorn_conf(), _record(), restore_logging() (+10 more)

### Community 21 - "CI, Publishing & Recipe Checks"
Cohesion: 0.09
Nodes (22): Replacement plan (fixed list of code, config and docs files; edit only after confirmation), CI, ci.yml workflow jobs (secrets, lint, api-contract, test, cookbook, docker), Cookbook check (recipes pasted into a copy of the template), Docker job (Trivy scan and production smoke test), Required status checks on main, gitleaks secrets job, GitHub setup (CI, protect main, Dependabot alerts, private vulnerability reporting) (+14 more)

### Community 22 - "Headless Auth & Convention Tests"
Cohesion: 0.10
Nodes (18): UsersConfig, _pending_reset(), _pending_verify_email(), test_a_wrong_reset_code_answers_alike_for_a_known_and_an_unknown_address(), test_a_wrong_reset_post_answers_alike_for_a_known_and_an_unknown_address(), test_admin_preflight_has_no_cors(), test_allauth_html_pages_are_not_mounted(), test_allauth_preflight_allows_configured_origin() (+10 more)

### Community 23 - "API Schemas & Storable Text"
Cohesion: 0.09
Nodes (16): Ninja schemas (Out with public_id alias, InputSchema, FilterSchema), _check_datetime(), _check_text(), ErrorSchema, FieldErrorSchema, FilterSchema, storable(), ValidationErrorSchema (+8 more)

### Community 24 - "Allauth Views & URLs"
Cohesion: 0.09
Nodes (5): _email_taken(), EmailView, PasswordChangeView, PhoneView, SignupView

### Community 25 - "Hard Delete Command Tests"
Cohesion: 0.11
Nodes (16): UserFactory, Meta, test_a_cookie_is_no_app_token(), test_queryset_delete_is_refused(), test_user_delete_is_refused(), protected_email_addresses(), _run(), test_a_malformed_public_id_is_refused() (+8 more)

### Community 26 - "Valkey Cache Backend"
Cohesion: 0.15
Nodes (11): ValkeyCache, test_an_outage_is_logged_only_by_the_call_that_found_it(), test_counters_find_no_key(), test_no_call_reaches_a_server_that_just_failed(), test_ping_never_fails_open(), test_reads_answer_as_an_empty_cache(), test_the_readiness_ping_does_not_wait_on_a_server_that_just_failed(), test_writes_fail_open_without_raising() (+3 more)

### Community 27 - "Typing, Check Script & Maintenance Skill"
Cohesion: 0.10
Nodes (23): maintain-django-template skill, Apply procedure (one commit per upgrade with checks green; contract changes reported), Dependabot (weekly update proposals), End-of-life check (endoflife.date: python, django, postgresql, valkey), Docker image digest pins (postgres and valkey equal in Compose and CI), Python minor and PostgreSQL/Valkey major upgrades, Upgrade tiers (0 security, 1 patch, 2 minor, 3 major/breaking), then wait for approval, Dependabot updates (weekly, 7-day cooldown) (+15 more)

### Community 28 - "Deploy, Backups & Secret Guards"
Cohesion: 0.09
Nodes (18): backup.sh script, migrate.sh script, start.sh script, Database timeouts (statement 30 s, idle in transaction 60 s, connect 5 s; worker 300 s), Deployment topology (host proxy, gunicorn and WhiteNoise, PostgreSQL, Valkey, worker), Health probes (/health/live/ and /health/), Request ids (X-Request-ID in every log line, Sentry event and task), Deploy (+10 more)

### Community 29 - "Environment Example, Pin & Backup Tests"
Cohesion: 0.11
Nodes (17): test_the_dump_leaves_out_the_rows_of_every_table_with_session_keys(), test_each_image_tag_has_one_digest_everywhere(), _assignments(), _keys(), _refusal(), _shell_variables(), test_a_commented_number_of_the_production_example_is_the_default(), test_a_filled_production_example_loads() (+9 more)

### Community 30 - "Dependabot Configuration"
Cohesion: 0.07
Nodes (29): dependency-name, dependency-type, default-days, exclude, patterns, patterns, patterns, docker (+21 more)

### Community 31 - "Valkey Test Fixtures & Key Tests"
Cohesion: 0.11
Nodes (12): build_valkey_cache(), test_every_key_the_application_writes_has_a_ttl(), cache_config(), __new__(), run_keys(), run_prefix(), second_worker(), build() (+4 more)

### Community 32 - "Decisions & Cookbook Index"
Cohesion: 0.08
Nodes (19): Contract conformance with schemathesis, pip-audit dependency audit, Append-only tables recipe, Corrections as new rows, Audit log recipe, Audit log of who changed what, old and new values, django.contrib.admin LogEntry, Encrypting sensitive fields recipe (+11 more)

### Community 33 - "Session List & Sign Out"
Cohesion: 0.12
Nodes (16): user_sign_out(), test_a_login_stays_listed_when_another_request_lists_the_sessions(), _admin_client(), _recorded(), _staff(), test_a_cookie_session_is_recorded_for_its_own_user_not_a_token_sent_with_it(), test_a_recorded_cookie_session_costs_no_query_afterwards(), test_a_session_the_admin_gave_a_new_key_is_recorded_again() (+8 more)

### Community 34 - "Environment Settings Loader"
Cohesion: 0.16
Nodes (17): BaseEnv, ProductionEnv, read_env(), _other_value(), production_env(), _settings(), test_a_list_is_comma_separated(), test_a_secret_file_supplies_a_variable() (+9 more)

### Community 35 - "Database & Env File Settings Tests"
Cohesion: 0.12
Nodes (20): load_settings(), test_a_database_needs_a_url_or_every_postgres_variable(), test_an_empty_database_url_is_unset(), test_database_url_wins_over_postgres_vars(), test_databases_come_from_postgres_vars_when_url_is_unset(), test_production_bounds_connections_and_queries(), test_production_can_turn_server_side_cursors_off_for_a_pooler(), test_production_migrate_settings_drop_the_statement_timeout() (+12 more)

### Community 36 - "Production Settings & Logging Tests"
Cohesion: 0.13
Nodes (20): load_production_settings(), load_settings_in_a_new_process(), test_celery_loggers_write_through_the_console_handler(), _request_handlers(), test_admins_from_env_get_error_emails(), test_no_error_emails_without_admins(), test_production_error_emails_use_the_fail_silent_mailer(), test_production_lines_are_json_with_the_request_id() (+12 more)

### Community 37 - "Hard Delete Command, Queryset & Initial Migration"
Cohesion: 0.09
Nodes (6): Command, Options, _rehearse(), UserQuerySet, Migration, Hard delete user (test accounts and mistakes)

### Community 38 - "Celery Task Logging"
Cohesion: 0.12
Nodes (9): add_request_id(), bind_log_context(), clear_log_context(), bind_task(), unbind_task(), _record(), test_a_json_line_written_inside_a_task_names_the_task(), test_the_arguments_celery_attaches_to_its_lines_never_reach_the_log() (+1 more)

### Community 39 - "API Exception Handlers"
Cohesion: 0.11
Nodes (17): _django_errors(), _ninja_errors(), _register_domain_handlers(), conflict(), duplicate(), on_application_error(), on_django_validation(), on_integrity_error() (+9 more)

### Community 40 - "Celery Settings & Production API Docs Tests"
Cohesion: 0.10
Nodes (15): _child_env(), database_env(), _environment(), _fresh_settings_modules(), run_python(), test_a_longer_time_limit_moves_the_redelivery_too(), test_a_stopping_worker_finishes_its_tasks_before_docker_kills_it(), test_an_explicit_broker_url_replaces_the_built_one() (+7 more)

### Community 41 - "Settings Modules & Guards"
Cohesion: 0.11
Nodes (8): build_headless_frontend_urls(), LoggerConfig, LoggingConfig, Mailer, MailerOptions, Storage, test_headless_frontend_urls_drop_a_trailing_slash(), django-anymail HTTPS API fallback

### Community 42 - "CI Workflow & Production Smoke Test"
Cohesion: 0.10
Nodes (21): Hand-pinned tools (uv, gitleaks, oasdiff, pre-commit, nginx, cosign), oasdiff-levels.txt (oasdiff severity overrides), Docker image pins, Hand-bumped tool pins, Single production image for web and worker, concurrency, cancel-in-progress, group (+13 more)

### Community 43 - "Security Event Signals"
Cohesion: 0.16
Nodes (9): credentials_user_id(), log_security_event(), _on_admin_locked_out(), _on_authentication_step(), _on_email_confirmed(), _on_login_failed(), _on_user_event(), public_id() (+1 more)

### Community 44 - "Account Email Tests"
Cohesion: 0.12
Nodes (8): _pending(), _signup(), test_a_broken_email_template_is_not_swallowed(), test_a_certificate_the_system_does_not_trust_does_not_fail_the_request(), test_an_smtp_failure_log_leaves_out_the_recipient(), test_production_reads_the_mailer_timeout_from_env(), test_production_reads_the_subject_prefix_of_account_emails(), test_resends_are_capped_and_login_starts_a_new_flow()

### Community 45 - "Background Tasks & Server Clients"
Cohesion: 0.12
Nodes (17): Ninja operations (response maps spreading ERRORS, router mounted in config/api.py), POSTGRES_IDLE_IN_TRANSACTION_TIMEOUT_MS, POSTGRES_STATEMENT_TIMEOUT_MS, REMAP_SIGTERM, start-worker.sh script, Throttling (user, anon and per-operation scopes), Server client (OAuth 2.0 client credentials grant, scoped Bearer token), Recipe: a report built in the background (+9 more)

### Community 46 - "API Error Format Tests"
Cohesion: 0.13
Nodes (11): InputSchema, client_for(), _ItemIn, _OrderIn, test_a_duplicate_only_the_database_sees_is_a_conflict(), view(), test_a_tampered_cursor_is_a_validation_error(), test_a_validation_error_is_ninjas_own_list() (+3 more)

### Community 47 - "Cache Outage Tests"
Cohesion: 0.13
Nodes (12): closed_port_backend(), outage_session_token(), dead(), test_a_failed_server_does_not_stop_calls_to_another(), test_a_key_without_timeout_gets_max_ttl(), test_a_logout_works_during_an_outage(), test_a_throttled_request_is_served_during_an_outage(), test_a_timeout_fails_open() (+4 more)

### Community 48 - "User Manager Tests"
Cohesion: 0.12
Nodes (6): _fullwidth(), test_commands_find_an_address_in_any_case(), test_create_user_in_a_migration_normalizes_the_email(), test_createsuperuser_command(), TestEmailNormalizedOnEveryWrite, TestUserManager

### Community 49 - "Secret Key Rotation & Route Tests"
Cohesion: 0.12
Nodes (8): test_no_allauth_route_answers_500_to_an_anonymous_request(), _me(), test_a_browser_session_outlives_a_rotation_without_a_new_cookie(), test_a_password_change_during_a_rotation_still_ends_other_tokens(), test_an_app_token_outlives_a_rotation_it_was_used_during(), test_another_device_does_not_end_a_token_during_a_rotation(), all_routes(), root_urlpatterns()

### Community 50 - "REST Conventions & Upload Tests"
Cohesion: 0.13
Nodes (10): token_for(), verify_email(), test_an_api_view_that_sets_its_own_cache_control_keeps_it(), test_api_path_without_trailing_slash_is_404_not_a_redirect(), test_api_responses_are_not_cacheable_by_default(), test_error_answers_of_the_api_and_allauth_are_not_cacheable(), test_no_store_is_only_for_the_api(), _json_body_of() (+2 more)

### Community 51 - "Dependency Audit Workflow"
Cohesion: 0.09
Nodes (22): runs-on, steps, timeout-minutes, concurrency, cancel-in-progress, group, jobs, audit (+14 more)

### Community 52 - "Environment Value Types"
Cohesion: 0.11
Nodes (8): admin_path(), real_secret(), redis_url(), required(), split_commas(), strong_key(), test_required_refuses_only_none(), DJANGO_FIELD_ENCRYPTION_KEYS / FIELD_ENCRYPTION_KEYS

### Community 53 - "Celery Worker Tests"
Cohesion: 0.21
Nodes (11): valkey_url(), broker_url(), _lines(), lone_worker(), send(), test_a_busy_worker_takes_no_more_messages_than_it_runs(), test_a_task_leaves_no_result_behind(), test_a_task_whose_process_is_killed_is_sent_again_up_to_max_retries() (+3 more)

### Community 54 - "README & Bruno Overview"
Cohesion: 0.10
Nodes (13): Bruno request convention (numbered folder, one request per action), Bruno collection (manual API requests), README.md: Agentic Django, Celery (wired, ships no business task), django-allauth (headless mode; MFA, phone and OAuth off), Django Ninja (OpenAPI 3.1 JSON API), HackSoft Django Styleguide (services and selectors), Mailpit (development email on port 8025) (+5 more)

### Community 55 - "Account Adapter"
Cohesion: 0.13
Nodes (3): AccountAdapter, _log_send_failure(), Sending your own email through allauth's adapter

### Community 56 - "Organizations Recipe & Factories"
Cohesion: 0.13
Nodes (20): Organizations, roles and invitations recipe, Invitation, invitation_accept(), invitation_list() selector, InvitationFactory, invitations_accept (POST /invitations/{id}/accept/), InvitedSignupForm, Membership (+12 more)

### Community 57 - "CI Docker Build Steps"
Cohesion: 0.10
Nodes (21): with, build-args, cache-from, cache-to, context, exit-code, fetch-depth, file (+13 more)

### Community 58 - "Primary Email Conflict Tests"
Cohesion: 0.17
Nodes (10): _make_primary(), _owner_verifies(), _refuse_the_claimed_address(), _sign_up_without_verifying(), test_an_integrity_error_of_another_constraint_is_not_answered_as_email_taken(), test_making_an_address_another_account_holds_primary_is_refused_whole(), _refuse_every_user(), test_a_signup_that_loses_the_race_is_told_the_address_is_taken() (+2 more)

### Community 59 - "Email Text Templates"
Cohesion: 0.14
Nodes (15): account_already_exists_message.txt (Account Already Exists Email Body), account_already_exists_subject.txt (Subject: Account already exists), base_message.txt (Base Email Message Layout), frontend_url (Frontend App Link in Emails), Email Signature Block (-- delimiter, email_signature_name, frontend_url), base_notification.txt (Base Security Notification Email), email_added_message.txt (Email Added Notification Body), email_added_subject.txt (Subject: An email address was added to your account) (+7 more)

### Community 60 - "Add Endpoint Skill & Idempotency"
Cohesion: 0.14
Nodes (11): add-model-endpoint skill, New app layout (models, services, selectors, api/views, migrations, tests), Close-out (regenerate docs/openapi.json and run scripts/check.sh, no new suppression), Detail routes /{order_id}/ look up public_id within the caller's scope, List endpoint rules (bare @paginate, FilterSchema, Literal ordering), Migration lint (django-migration-linter), A create the client may repeat (recipe), Idempotency-Key stored on the created row (+3 more)

### Community 61 - "Domain Errors & Error Contract"
Cohesion: 0.13
Nodes (7): Domain errors: ApplicationError with registered code; duplicates answer 409 already_exists, ApplicationError, RuleStatus, Error codes registry, order_create(), orders_create (201 new, 200 repeat), test_idempotent_create.py (concurrent copies create one order)

### Community 62 - "OpenAPI Conformance Tests"
Cohesion: 0.12
Nodes (4): OpenAPI conformance test registration (factory in OWNED_IDS for detail routes), api_schema(), credentials(), test_every_operation_matches_the_contract()

### Community 63 - "Pinned Tools & CI Setup"
Cohesion: 0.11
Nodes (18): Python package audit (uv lock dry-run, tree --outdated, pip-audit), description, inputs, install-dependencies, default, description, name, runs (+10 more)

### Community 64 - "Bruno Collection Settings"
Cohesion: 0.11
Nodes (18): key, placement, type, value, ignore, presets, bundled, extensions (+10 more)

### Community 65 - "Task Enqueueing Tests"
Cohesion: 0.18
Nodes (8): ping(), _enqueue_errors(), _notify(), test_a_failed_publish_is_logged_and_the_other_callbacks_still_run(), test_a_task_is_published_once_after_the_commit(), test_arguments_must_be_plain_json_values(), test_enqueue_on_commit_is_bounded_when_the_broker_hangs(), test_enqueue_on_commit_survives_a_closed_broker()

### Community 66 - "Health Probe Tests"
Cohesion: 0.20
Nodes (10): test_a_script_prefix_does_not_hide_the_probe(), test_head_answers_each_probe_as_get_does_without_the_body(), test_health_database_unavailable(), test_health_ignores_disallowed_host(), test_health_is_strict_while_the_cache_fails_open(), test_health_ok(), test_health_rejects_non_get_as_plain_text(), test_health_skips_ssl_redirect() (+2 more)

### Community 67 - "Production PostgreSQL Service"
Cohesion: 0.11
Nodes (19): POSTGRES_DB, POSTGRES_PASSWORD, POSTGRES_USER, cap_drop, command, environment, image, mem_limit (+11 more)

### Community 68 - "Repository Convention Tests"
Cohesion: 0.18
Nodes (9): _name(), _python_files(), test_an_api_path_is_kebab_case_with_a_trailing_slash(), test_no_new_suppression(), test_only_conftest_clears_a_cache(), test_only_the_settings_read_the_environment(), test_services_and_selectors_take_keyword_only_arguments(), Conventions enforced by linters and tests (+1 more)

### Community 69 - "Client IP & Trusted Proxies"
Cohesion: 0.20
Nodes (8): get_client_ip(), _request(), test_a_header_without_an_address_falls_back_to_remote_addr(), test_axes_uses_the_shared_client_ip_rule(), test_fewer_hops_than_trusted_proxies_take_the_leftmost(), test_outside_production_a_forwarded_header_does_not_count(), test_what_the_client_writes_before_the_trusted_hops_does_not_count(), test_without_remote_addr_the_client_ip_is_empty()

### Community 70 - "Storage Settings Tests"
Cohesion: 0.16
Nodes (9): SettingsRefusedError, _storages(), test_s3_addresses_a_public_file_without_a_signature(), test_s3_backend_is_selected_by_environment(), test_s3_stores_the_type_of_the_name_not_the_one_the_client_sent(), test_s3_without_a_bucket_is_refused(), test_s3_without_the_image_extra_is_refused(), test_the_private_folder_is_next_to_the_public_one() (+1 more)

### Community 71 - "Development, Settings & Testing Guides"
Cohesion: 0.12
Nodes (16): Development, Testing async code with async_to_sync, Testing concurrent requests with threads and a barrier, Branch coverage at 98%, N+1 detection with django-zeal, Pre-commit hooks, Production settings loader for tests, Test layout (tests/http contract through literal paths) (+8 more)

### Community 73 - "Server Client Token Tests"
Cohesion: 0.17
Nodes (9): ClientRequest, post_client_login(), _orders(), _stock(), test_a_generated_secret_needs_no_escaping(), test_a_server_reaches_only_what_its_scope_opens(), test_a_wrong_secret_gets_no_token(), test_deleting_the_client_ends_its_tokens() (+1 more)

### Community 74 - "API Instance & Closed Request Bodies"
Cohesion: 0.14
Nodes (4): ProjectAPI, _open_objects(), _request_body_problems(), test_every_published_request_body_is_closed()

### Community 75 - "BaseModel & Timestamps"
Cohesion: 0.16
Nodes (5): BaseModel, Meta, note(), test_a_model_gets_a_public_id_of_its_own_and_its_times(), test_updated_at_goes_with_every_partial_save()

### Community 76 - "Anonymize User Command"
Cohesion: 0.13
Nodes (5): Command, Options, audit_middleware(), django-auditlog, test_audit.py (actor named, no email kept after erasure)

### Community 77 - "Email Address Admin Tests"
Cohesion: 0.23
Nodes (8): test_a_search_finds_the_address(), test_an_address_already_verified_is_not_confirmed_again(), test_an_address_another_account_verified_stays_unverified(), test_only_a_superuser_verifies_an_address_of_staff(), test_staff_who_may_only_view_cannot_verify(), test_the_action_verifies_an_address(), test_the_primary_address_is_not_changed_here(), _verify()

### Community 78 - "Cache Circuit Breaker Tests"
Cohesion: 0.21
Nodes (7): Breaker, _Server, test_a_retry_that_fails_waits_again(), test_after_a_failure_calls_fail_at_once_until_one_retries(), test_an_error_valkey_answered_with_is_not_an_outage(), test_once_valkey_answers_again_calls_run_side_by_side(), test_only_one_call_retries_while_the_others_fail_at_once()

### Community 79 - "Request ID Middleware Tests"
Cohesion: 0.16
Nodes (7): RequestIdMiddleware, _run(), _stream(), test_a_streaming_response_runs_under_the_id_until_it_is_sent(), test_generates_an_id_when_missing(), test_keeps_a_valid_incoming_id(), test_replaces_an_invalid_incoming_id()

### Community 80 - "Production Valkey Service"
Cohesion: 0.12
Nodes (16): VALKEY_MAXMEMORY, VALKEY_PASSWORD, valkey, cap_drop, command, environment, image, mem_limit (+8 more)

### Community 81 - "Organizations Recipe & Signup Form"
Cohesion: 0.15
Nodes (16): invitation_create(), invitation_withdraw(), InvitationThrottle (organizations.invitation), _keep_an_owner() (409 owner_required), _lock() organization row lock, member_list() selector, _member_lock(), member_remove() (+8 more)

### Community 82 - "Email Template Tests"
Cohesion: 0.31
Nodes (10): _assert_headless_body(), _signup(), _signup_and_verify(), _subject(), test_add_email_uses_distinct_copy_not_the_signup_wording(), test_already_exists_email_uses_the_project_copy(), test_password_reset_of_a_known_address_uses_the_project_code_subject(), test_signup_uses_the_project_verification_subject_and_signup_copy() (+2 more)

### Community 83 - "User Factory & Users API Tests"
Cohesion: 0.30
Nodes (12): _detail(), test_a_user_reads_and_renames_themselves(), test_an_empty_patch_changes_nothing(), test_an_invalid_patch_changes_nothing(), test_an_undeclared_method_is_a_json_405(), test_anonymous_requests_are_401(), test_another_user_is_404(), test_name_is_stored_as_sent_and_its_length_counts_spaces() (+4 more)

### Community 84 - "JSON Error Helpers"
Cohesion: 0.26
Nodes (6): bad_request(), json_error(), page_not_found(), permission_denied(), server_error(), test_the_status_names_the_code()

### Community 85 - "Argon2 Password Hasher"
Cohesion: 0.17
Nodes (6): Argon2PasswordHasher, _cost(), test_a_hash_from_djangos_argon2_verifies_with_the_template_hasher(), test_a_new_password_is_hashed_with_the_template_hasher(), test_a_pbkdf2_hash_from_djangos_default_settings_still_verifies(), test_the_hasher_hashes_with_the_cost_from_settings()

### Community 86 - "Production Compose & S3 Storage"
Cohesion: 0.13
Nodes (8): S3Storage, name, services, volumes, postgres_db_data, valkey_data, Object storage on S3 (optional), Production Celery worker

### Community 87 - "CSRF & Credential Tests"
Cohesion: 0.23
Nodes (9): _csrf_client(), _csrf_token(), test_a_bad_token_falls_back_to_the_session_cookie_and_its_csrf_token(), test_a_live_session_of_a_deactivated_user_is_no_credential(), test_a_session_cookie_with_a_nul_is_no_session(), test_a_session_cookie_without_the_csrf_token_is_a_json_403(), test_a_session_cookie_writes_with_the_csrf_token(), test_a_token_wins_over_another_users_session_cookie() (+1 more)

### Community 88 - "Access Denied Events"
Cohesion: 0.26
Nodes (6): PermissionDeniedLogMiddleware, _denials(), test_a_refusal_before_authentication_names_no_account(), test_a_refused_user_is_logged_by_public_id(), test_an_anonymous_csrf_failure_is_logged_without_an_account(), test_other_refusals_are_not_permission_denied_events()

### Community 89 - "Bruno: Verify Email"
Cohesion: 0.14
Nodes (13): data, type, http, auth, body, method, url, info (+5 more)

### Community 90 - "Bruno: Update Me"
Cohesion: 0.14
Nodes (13): data, type, http, auth, body, method, url, info (+5 more)

### Community 91 - "Bruno: Delete Account"
Cohesion: 0.14
Nodes (13): data, type, http, auth, body, method, url, info (+5 more)

### Community 92 - "Bruno: Update User"
Cohesion: 0.14
Nodes (13): data, type, http, auth, body, method, url, info (+5 more)

### Community 93 - "Bruno: End Session"
Cohesion: 0.14
Nodes (13): data, type, http, auth, body, method, url, info (+5 more)

### Community 94 - "JSON Log Formatters & Probe Filter"
Cohesion: 0.15
Nodes (4): AccessJsonFormatter, SkipFailedProbes, _unescape(), test_a_failed_health_probe_sends_no_email()

### Community 95 - "Production Image Build"
Cohesion: 0.21
Nodes (14): APP_NAME, APP_RELEASE, USER_GID, USER_UID, UV_EXTRAS, args, context, dockerfile (+6 more)

### Community 96 - "Production Celery Worker"
Cohesion: 0.14
Nodes (14): cap_drop, command, env_file, image, init, mem_limit, pids_limit, read_only (+6 more)

### Community 98 - "Account Deletion Tests"
Cohesion: 0.29
Nodes (9): _delete(), test_a_browser_loses_its_cookie_too(), test_a_staff_account_is_refused(), test_a_wrong_password_changes_nothing(), test_an_anonymous_request_is_a_401(), test_another_users_cookie_next_to_the_token_stays_signed_in(), test_guessing_the_password_is_limited(), test_the_password_erases_the_account_and_ends_every_session() (+1 more)

### Community 99 - "Bruno: Sign Up"
Cohesion: 0.15
Nodes (12): data, type, http, body, method, url, info, name (+4 more)

### Community 100 - "Bruno: Log In"
Cohesion: 0.15
Nodes (12): data, type, http, body, method, url, info, name (+4 more)

### Community 101 - "Bruno: Request Password Reset"
Cohesion: 0.15
Nodes (12): data, type, http, body, method, url, info, name (+4 more)

### Community 102 - "Settings Sources & Secrets Directory"
Cohesion: 0.18
Nodes (4): EnvironmentVariables, LocalEnv, _secrets_dir(), Typed environment classes (BaseEnv, LocalEnv, ProductionEnv)

### Community 105 - "Error View Tests"
Cohesion: 0.22
Nodes (6): test_a_body_allauth_cannot_decode_is_the_json_bad_request(), test_a_json_error_is_left_alone(), test_debug_html_errors_on_the_api_become_json(), test_debug_json_errors_keep_the_cors_and_frame_headers(), test_debug_technical_404_outside_the_api_stays_html(), test_the_django_handlers_answer_the_whole_error_body()

### Community 106 - "Production Celery Beat"
Cohesion: 0.15
Nodes (13): cap_drop, command, env_file, image, init, mem_limit, pids_limit, profiles (+5 more)

### Community 107 - "Production Django Service"
Cohesion: 0.15
Nodes (13): cap_drop, env_file, image, init, mem_limit, pids_limit, ports, read_only (+5 more)

### Community 110 - "Session Race Tests"
Cohesion: 0.26
Nodes (9): _assert_erased(), _erase(), test_a_login_that_crosses_an_erasure_is_refused(), erased_meanwhile(), test_a_password_change_does_not_give_back_a_role(), test_a_password_change_does_not_undo_an_erasure(), erased_meanwhile(), test_a_request_that_crosses_an_erasure_writes_nothing_back() (+1 more)

### Community 111 - "Development Compose Services"
Cohesion: 0.17
Nodes (11): image, ports, name, services, mailpit, valkey, command, image (+3 more)

### Community 112 - "Production Log Rotation"
Cohesion: 0.24
Nodes (12): logging, logging, logging, driver, options, max-file, max-size, logging (+4 more)

### Community 113 - "User Row Lock"
Cohesion: 0.31
Nodes (6): user_lock(), _add_a_row_of(), _do_not_wait(), _lock(), test_another_request_can_add_a_row_of_a_locked_user(), test_two_requests_never_hold_the_lock_at_once()

### Community 114 - "Query Budget Tests"
Cohesion: 0.29
Nodes (8): test_admin_change_view_query_count_does_not_grow_with_users(), test_admin_changelist_query_count_does_not_grow_with_users(), test_detail_budget(), test_list_budget(), test_list_query_count_does_not_grow_with_other_users(), test_me_budget(), test_update_budget(), test_update_me_budget()

### Community 115 - "Bruno: Resend Code"
Cohesion: 0.18
Nodes (10): http, auth, method, url, info, name, seq, type (+2 more)

### Community 116 - "Bruno: Current Session"
Cohesion: 0.18
Nodes (10): http, auth, method, url, info, name, seq, type (+2 more)

### Community 117 - "Bruno: Get Me"
Cohesion: 0.18
Nodes (10): http, auth, method, url, info, name, seq, type (+2 more)

### Community 118 - "Bruno: List Users"
Cohesion: 0.18
Nodes (10): http, auth, method, url, info, name, seq, type (+2 more)

### Community 119 - "Bruno: Get User"
Cohesion: 0.18
Nodes (10): http, auth, method, url, info, name, seq, type (+2 more)

### Community 120 - "Bruno: List Sessions"
Cohesion: 0.18
Nodes (10): http, auth, method, url, info, name, seq, type (+2 more)

### Community 121 - "Bruno: Log Out"
Cohesion: 0.18
Nodes (10): http, auth, method, url, info, name, seq, type (+2 more)

### Community 122 - "Password Validation Tests"
Cohesion: 0.27
Nodes (5): _password(), test_256_characters_are_accepted(), test_a_password_change_refuses_a_password_close_to_the_user(), test_signup_refuses_a_too_long_password(), test_signup_refuses_a_weak_password()

### Community 123 - "Celery Worker Clock & Wait Helpers"
Cohesion: 0.22
Nodes (3): _start_clock(), holds_for(), wait_until()

### Community 125 - "Celery Worker Test Tasks"
Cohesion: 0.29
Nodes (4): _append(), crash(), hold(), record()

### Community 127 - "Valkey Settings Tests"
Cohesion: 0.24
Nodes (7): _default_cache(), _key_prefix(), test_an_empty_cache_key_prefix_falls_back_to_the_default(), test_every_environment_but_tests_caches_in_valkey(), test_the_cache_fails_fast(), test_timeouts_and_database_come_from_the_environment(), test_valkey_url_sets_the_database_and_keeps_scheme_and_query()

### Community 128 - "Development Image Build"
Cohesion: 0.29
Nodes (11): HOST_GID, HOST_UID, args, context, dockerfile, build, build, build (+3 more)

### Community 129 - "Development Celery Worker"
Cohesion: 0.18
Nodes (11): command, depends_on, env_file, image, init, scale, stop_grace_period, volumes (+3 more)

### Community 130 - "Production Service Dependencies"
Cohesion: 0.22
Nodes (11): depends_on, depends_on, django, postgres_db, valkey, condition, depends_on, condition (+3 more)

### Community 131 - "Private Files & Report Models Recipe"
Cohesion: 0.18
Nodes (9): private_storage() (reports), ReportRun, ReportStatus, document_delete(), document_file_delete task (documents.delete_file), DocumentAdmin, documents_delete (DELETE), documents_erase() (+1 more)

### Community 132 - "Outbox Recipe"
Cohesion: 0.18
Nodes (9): report_build(), CELERY_BEAT_SCHEDULE outbox-sweep (every 60s), outbox_add(), outbox_deliver() service, outbox.deliver task, outbox_sweep() service, outbox.sweep task, OutboxMessage (+1 more)

### Community 133 - "CI Job Steps"
Cohesion: 0.29
Nodes (11): if, runs-on, steps, timeout-minutes, steps, steps, api-contract, steps (+3 more)

### Community 134 - "Pre-commit Hooks"
Cohesion: 0.22
Nodes (8): Permanent suppressions table, exclude, args, id, repos, hooks, repo, rev

### Community 135 - "Anonymize Command Tests"
Cohesion: 0.31
Nodes (6): _run(), test_a_rule_that_refuses_is_a_command_error(), test_a_wrong_confirmation_changes_nothing(), test_noinput_with_the_email_erases_the_person_and_keeps_the_row(), test_the_id_of_nobody_is_refused(), test_the_interactive_prompt_takes_the_email()

### Community 136 - "Authenticator Admin Tests"
Cohesion: 0.40
Nodes (6): _authenticator(), test_a_search_finds_the_authenticators_by_owner(), test_a_superuser_deletes_an_authenticator(), test_an_authenticator_is_not_added_or_changed_in_the_admin(), test_an_authenticator_page_never_shows_the_raw_secret(), test_only_a_superuser_deletes_an_authenticator()

### Community 137 - "Debug Report Redaction"
Cohesion: 0.29
Nodes (3): SafeExceptionReporterFilter, test_safe_settings_never_contain_the_valkey_password(), test_the_smtp_login_is_hidden_and_the_rest_of_the_mailer_is_not()

### Community 138 - "Request ID Log Filter"
Cohesion: 0.22
Nodes (4): RequestIdFilter, _Collect, test_a_response_django_logs_keeps_the_request_id(), _with_request_id()

### Community 140 - "Development Celery Beat"
Cohesion: 0.20
Nodes (10): command, depends_on, env_file, image, init, profiles, volumes, valkey (+2 more)

### Community 141 - "Development Django Service"
Cohesion: 0.20
Nodes (10): mailpit, command, depends_on, env_file, image, init, ports, volumes (+2 more)

### Community 142 - "Encrypted Fields Recipe"
Cohesion: 0.20
Nodes (9): MFAAdapter (encrypts TOTP secrets with fernet()), Customer, customer_create(), DJANGO_SEARCH_HASH_KEY / SEARCH_HASH_KEY, EncryptedTextField, fernet() (cached MultiFernet), search_hash(), Search hash (HMAC) lookups on encrypted columns (+1 more)

### Community 143 - "CI Jobs"
Cohesion: 0.20
Nodes (10): runs-on, timeout-minutes, runs-on, timeout-minutes, jobs, cookbook, docker, lint (+2 more)

### Community 144 - "CI Test Services"
Cohesion: 0.22
Nodes (10): services, image, options, ports, postgres, valkey, services, image (+2 more)

### Community 145 - "CI Tool Versions"
Cohesion: 0.20
Nodes (10): GITLEAKS_SHA256, GITLEAKS_VERSION, OASDIFF_SHA256, OASDIFF_VERSION, SKIP, secrets, runs-on, steps (+2 more)

### Community 148 - "Content Security Policy Tests"
Cohesion: 0.36
Nodes (4): _policy(), test_admin_login_is_served_with_the_policy(), test_admin_pages_need_no_inline_script_and_nonce_their_styles(), test_swagger_init_script_is_a_static_file()

### Community 149 - "API Error Response Tests"
Cohesion: 0.31
Nodes (4): test_a_body_over_the_size_limit_is_400(), test_a_malformed_body_is_400(), test_unauthenticated_is_401_with_its_header(), test_users_me_returns_429_with_retry_after()

### Community 150 - "Local Settings Tests"
Cohesion: 0.33
Nodes (5): _load(), test_a_remote_database_from_the_env_file_is_refused(), test_a_remote_server_is_refused_unless_it_is_allowed(), test_manage_py_uses_the_local_settings_by_default(), test_the_dev_stack_and_loopback_are_accepted()

### Community 151 - "Development Environment Variables"
Cohesion: 0.42
Nodes (9): environment, environment, environment, DJANGO_MAILER_HOST, DJANGO_MAILER_PORT, DJANGO_SETTINGS_MODULE, POSTGRES_HOST, POSTGRES_PORT (+1 more)

### Community 152 - "Production Health Checks"
Cohesion: 0.56
Nodes (9): healthcheck, healthcheck, interval, retries, start_period, test, timeout, healthcheck (+1 more)

### Community 153 - "Gunicorn Configuration"
Cohesion: 0.25
Nodes (3): on_starting(), SkipHealthAccessLog, Gunicorn configuration

### Community 154 - "Background Report Recipe"
Cohesion: 0.22
Nodes (9): report_fail(), report_generate task (reports.generate), report_generate_killed() task_failure receiver, report_lost task (reports.lost), report_request(), ReportRunIn, reports_create (POST /api/v1/reports/, 202), test_reports.py (+1 more)

### Community 157 - "OAuth Client Test Helpers"
Cohesion: 0.25
Nodes (3): client_token(), oauth_client(), erp()

### Community 158 - "Valkey Outage HTTP Tests"
Cohesion: 0.32
Nodes (3): _hung_valkey(), test_readiness_is_503_after_one_timeout_when_valkey_hangs(), test_the_api_is_served_when_valkey_hangs_after_a_single_wait()

### Community 159 - "Development Health Checks"
Cohesion: 0.54
Nodes (8): healthcheck, interval, retries, start_period, test, timeout, healthcheck, healthcheck

### Community 160 - "Development PostgreSQL Service"
Cohesion: 0.25
Nodes (8): DJANGO_SECRET_KEY, env_file, environment, image, ports, shm_size, volumes, postgres_db

### Community 161 - "CI PostgreSQL Environment"
Cohesion: 0.32
Nodes (8): env, DJANGO_SETTINGS_MODULE, POSTGRES_DB, POSTGRES_HOST, POSTGRES_PASSWORD, POSTGRES_PORT, POSTGRES_USER, env

### Community 162 - "Markdown Lint Rules"
Cohesion: 0.25
Nodes (7): config, default, MD013, MD024, globs, ignores, siblings_only

### Community 163 - "Headless Adapter & Public Id"
Cohesion: 0.33
Nodes (3): HeadlessAdapter, test_a_user_has_no_id_until_it_is_saved(), Typing patterns (plain model fields, Self querysets, UserRequest)

### Community 165 - "Bruno Folder: Sign Up"
Cohesion: 0.29
Nodes (6): info, name, seq, type, request, auth

### Community 166 - "Bruno Folder: Verify Email"
Cohesion: 0.29
Nodes (6): info, name, seq, type, request, auth

### Community 167 - "Bruno Folder: Log In"
Cohesion: 0.29
Nodes (6): info, name, seq, type, request, auth

### Community 168 - "Bruno Folder: Me"
Cohesion: 0.29
Nodes (6): info, name, seq, type, request, auth

### Community 169 - "Bruno Folder: Users"
Cohesion: 0.29
Nodes (6): info, name, seq, type, request, auth

### Community 170 - "Bruno Folder: Sessions"
Cohesion: 0.29
Nodes (6): info, name, seq, type, request, auth

### Community 171 - "Bruno Folder: Change Password"
Cohesion: 0.29
Nodes (6): info, name, seq, type, request, auth

### Community 172 - "Bruno Folder: Log Out"
Cohesion: 0.29
Nodes (6): info, name, seq, type, request, auth

### Community 173 - "Bruno Folder: Reset Password"
Cohesion: 0.29
Nodes (6): info, name, seq, type, request, auth

### Community 175 - "Production Volumes & Mounts"
Cohesion: 0.43
Nodes (7): create_host_path, volumes, volumes, bind, source, target, type

### Community 176 - "Production Environment Variables"
Cohesion: 0.57
Nodes (7): environment, environment, environment, DJANGO_SETTINGS_MODULE, POSTGRES_HOST, POSTGRES_PORT, VALKEY_URL

### Community 177 - "Private Files Upload & PDF Check"
Cohesion: 0.29
Nodes (6): Document model, document_create(), DocumentFactory, documents_create (multipart POST), _is_pdf() (the upload opens as a PDF, or 422 invalid_pdf), pypdf

### Community 178 - "CI Test Job"
Cohesion: 0.29
Nodes (7): env, VALKEY_URL, test, env, runs-on, steps, timeout-minutes

### Community 180 - "Devcontainer Compose File"
Cohesion: 0.33
Nodes (5): command, healthcheck, disable, services, django

### Community 181 - "Bruno Local Environment"
Cohesion: 0.40
Nodes (4): name, variables, name, value

### Community 192 - "Append-only Ledger Recipe"
Cohesion: 0.50
Nodes (4): django-pgtrigger (pgtrigger.Protect), LedgerEntry, LedgerEntryAdmin (read-only admin), test_ledger.py (database refuses a change)

### Community 193 - "Report List & Detail Endpoints"
Cohesion: 0.50
Nodes (4): report_run_list selector, ReportRunOut, reports_get (GET /api/v1/reports/{id}/), reports_list (GET /api/v1/reports/)

## Ambiguous Edges - Review These
- `account_already_exists_message.txt (Account Already Exists Email Body)` → `Password Reset by Emailed Code`  [AMBIGUOUS]
  templates/account/email/account_already_exists_message.txt · relation: conceptually_related_to

## Knowledge Gaps
- **67 isolated node(s):** `POSTGRES_IDLE_IN_TRANSACTION_TIMEOUT_MS`, `POSTGRES_STATEMENT_TIMEOUT_MS`, `REMAP_SIGTERM`, `CycloneDX SBOM on demand`, `Exception report filtering` (+62 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 1318 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **52 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `User` connect `User Model, Manager & Primary Email` to `Login, Security Events & Verified Users`, `Test Accounts, Pytest & Typing`, `Session Lifetime & Admin Lockout Tests`, `Agent Rules, Architecture & API Guides`, `User Services & Anonymization Tests`, `Shared Pytest Fixtures`, `User Admin Permission Tests`, `User & Email Admin`, `API Throttles & Schema Tests`, `Emailed Codes & Notification Tests`, `User Admin Forms`, `Users API Views`, `Headless Auth & Convention Tests`, `Hard Delete Command Tests`, `Session List & Sign Out`, `Hard Delete Command, Queryset & Initial Migration`, `Account Email Tests`, `API Error Format Tests`, `User Manager Tests`, `Secret Key Rotation & Route Tests`, `REST Conventions & Upload Tests`, `Primary Email Conflict Tests`, `Add Endpoint Skill & Idempotency`, `OpenAPI Conformance Tests`, `BaseModel & Timestamps`, `Anonymize User Command`, `User Factory & Users API Tests`, `CSRF & Credential Tests`, `Account Deletion Tests`, `Session Race Tests`, `User Row Lock`, `Query Budget Tests`, `Password Validation Tests`, `Content Security Policy Tests`, `Headless Adapter & Public Id`, `User Id by Email`, `Production Schema & Docs Tests`, `Shared Throttle Integration Test`?**
  _High betweenness centrality (0.179) - this node is a cross-community bridge._
- **Are the 140 inferred relationships involving `User` (e.g. with `EmailAddressAdmin` and `UserAdmin`) actually correct?**
  _`User` has 140 INFERRED edges - model-reasoned connections that need verification._
- **What connects `POSTGRES_IDLE_IN_TRANSACTION_TIMEOUT_MS`, `POSTGRES_STATEMENT_TIMEOUT_MS`, `REMAP_SIGTERM` to the rest of the system?**
  _67 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Login, Security Events & Verified Users` be split into smaller, more focused modules?**
  _Cohesion score 0.05907172995780591 - nodes in this community are weakly interconnected._
- **Why does `Replacement plan (fixed list of code, config and docs files; edit only after confirmation)` connect `CI, Publishing & Recipe Checks` to `Agent Rules, Architecture & API Guides`, `Security, Clients & Production Launch`, `Typing, Check Script & Maintenance Skill`, `Deploy, Backups & Secret Guards`, `Decisions & Cookbook Index`, `Settings Modules & Guards`, `README & Bruno Overview`, `Bruno Collection Settings`, `Development, Settings & Testing Guides`, `API Instance & Closed Request Bodies`, `Production Compose & S3 Storage`, `Development Compose Services`, `CI Jobs`?**
  _High betweenness centrality (0.148) - this node is a cross-community bridge._
- **Are the 2 inferred relationships involving `verified_user()` (e.g. with `User` and `UserFactory`) actually correct?**
  _`verified_user()` has 2 INFERRED edges - model-reasoned connections that need verification._

### Low-confidence Hints
_AMBIGUOUS edges — the extractor was unsure. Verify before acting on these._

- **What is the exact relationship between `account_already_exists_message.txt (Account Already Exists Email Body)` and `Password Reset by Emailed Code`?**
  _Edge tagged AMBIGUOUS (relation: conceptually_related_to) - confidence is low._