# Graph Report - Agentic-Django  (2026-12-29)

## Corpus Check
- 294 files · ~96,178 words
- Verdict: corpus is large enough that graph structure adds value.

## Summary
- 3432 nodes · 7244 edges · 223 communities (169 shown, 54 thin omitted)
- Extraction: 93% EXTRACTED · 7% INFERRED · 0% AMBIGUOUS · INFERRED: 477 edges (avg confidence: 0.91)
- Token cost: 521,477 input · 0 output

## Community Hubs (Navigation)
- Valkey Cache Backend & Breaker
- Core Middleware & Shared Fixtures
- Valkey & Celery Worker Tests
- Account Recovery & Password Tests
- Agent Rules & Development Guide
- Headless Auth & Convention Tests
- User Model, Services & Admin
- User Admin Permission Tests
- Browser Client & Error View Tests
- Request ID & JSON Error Middleware
- OpenAPI Conformance & Client IP
- User & Email Admin
- Image Publish Workflow
- Production Deploy Checks
- Production Settings & Logging Tests
- API Instance & Throttles
- API Exception Handlers
- Decisions, CI & Supply Chain
- Compose File Tests
- Deploy, CI & Supply Chain
- Server Client Tokens
- API, Security & Files Guides
- Users API Views
- Session Lifetime Tests
- API Schemas & Storable Text
- Shared Pytest Fixtures
- User Deactivation & Session End
- Primary Email Sync & Signup Form
- Environment Settings Loader
- Settings Modules & Guards
- Sessions & Password Validation
- BaseModel & Model Conventions
- Celery Worker Test Tasks
- Threat Model, Email & MFA
- Dependabot Configuration
- API Error Format Tests
- Cookbook Recipes
- User Factory & Users API Tests
- Background Tasks & Idempotency
- URLs & Admin Search Tests
- Account Email Tests
- Celery Task Logging
- Session Store & Lifetime
- Security Event Tests
- Production API Docs & Local Settings Tests
- Login Helper & Account Journey
- REST Conventions & Upload Tests
- Settings Loading Test Helpers
- Dependency Audit Workflow
- Gunicorn & JSON Logging Tests
- Clients & Production Launch
- CI Job Steps
- User Manager Tests
- Organizations Recipe & Signup Form
- CI Docker Build Steps
- Login & Account Journey Tests
- Production Django Service
- Email Text Templates
- README & Bruno Overview
- Anonymize Command & Session Admin Tests
- Admin Lockout Tests
- Bruno Collection Settings
- Sentry Event Filtering
- Sentry Privacy Tests
- Production PostgreSQL Service
- Environment Value Types
- User Admin Forms
- Account Adapter
- User Manager & Queryset
- Emailed Codes & Session Fixation
- Hard Delete Command Tests
- Production Start & Secret Guards
- Architecture & Layer Rules
- Session List & Sign Out
- Query Budget Tests
- Storage Settings Tests
- Environment Example Tests
- JSON Log Formatter
- Task Enqueueing Tests
- Health Probe Tests
- Argon2 Password Hasher
- Production Valkey Service
- Security Event Signals
- Email Address Admin Tests
- Email Template Tests
- CSRF & Credential Tests
- Domain Errors & Error Contract
- Security Notification Tests
- Bruno: Verify Email
- Bruno: Update Me
- Bruno: Delete Account
- Bruno: Update User
- Bruno: End Session
- Version Pin & Backup Tests
- Production Celery Worker
- Publish Triggers & Pinned Tools
- User Write Service Tests
- Email & Signup Views
- User Row Lock
- Account Deletion Tests
- Bruno: Sign Up
- Bruno: Log In
- Bruno: Request Password Reset
- Pagination & Ninja Test Support
- Production Celery Beat
- CI Triggers & Concurrency
- Session Race Tests
- Signup Race Tests
- Hung Server Test Sockets
- Request ID Log Filter
- Production Image Build
- CI PostgreSQL Environment
- Enqueue on Commit & Outbox
- User Anonymization
- Primary Email Conflict Tests
- Bruno: Resend Code
- Bruno: Current Session
- Bruno: Get Me
- Bruno: List Users
- Bruno: Get User
- Bruno: List Sessions
- Bruno: Log Out
- Session Cookie Authentication
- Celery Worker Process Helper
- Valkey Settings Tests
- Development Image Build
- Production Compose File
- Production Service Dependencies
- Background Report Recipe
- Pinned Tools & CI Setup
- Access Denied Events
- Route Listing Test Helpers
- Authenticator Admin Tests
- Flows After Erasure Tests
- Debug Report Redaction
- Production Log Rotation
- Python Setup Action
- CI Test Services
- Pre-commit Hooks
- Anonymize User Command
- Settings Sources & Secrets Directory
- CORS Tests
- API Error Response Tests
- Development Service Dependencies
- Development Environment Variables
- Production Health Checks
- Gunicorn Configuration
- Private Files Recipe
- User Id by Email
- User Update Service
- Task Publishing
- Shared Throttle State Tests
- Development Celery Worker
- Development Health Checks
- Development PostgreSQL Service
- Development Compose Services
- Markdown Lint Rules
- Headless Adapter & Public Id
- Bruno Folder: Sign Up
- Bruno Folder: Verify Email
- Bruno Folder: Log In
- Bruno Folder: Me
- Bruno Folder: Users
- Bruno Folder: Sessions
- Bruno Folder: Change Password
- Bruno Folder: Log Out
- Bruno Folder: Reset Password
- Local Settings Guard
- Context Words Validator
- Content Security Policy Tests
- Error Report Email Tests
- Development Celery Beat
- Development Django Service
- Production Environment Variables
- Production Smoke Script
- Email Rate Limit Tests
- Closed Request Body Tests
- Broker Publish Fixtures
- Devcontainer Compose File
- CI Tool Versions
- Email Added Notification
- Password Change View
- Bruno Local Environment
- API Operation IDs
- Maximum Length Validator
- Trusted Proxies Fixture
- OAuth Client Secret Adapter
- Hard Delete Command Arguments
- Cache Header Test Views
- Host Prefix Cookie Tests
- Celery Log Context Task
- Weak Password Endpoint Tests
- Streaming Response Test Helpers
- Encrypted Search Hash
- User Fields Test Type
- Password Change During Rotation Tests
- Shared Throttle Integration Test
- Outbox Recipe
- test_authenticator_routes_are_not_mounted()
- organization_create()
- organization_list() selector
- email_changed_subject.txt (Subject: Your email address was c
- email_deleted_subject.txt (Subject: An email address was rem
- password_changed_subject.txt (Subject: Your password was cha
- password_reset_subject.txt (Subject: Your password was reset

## God Nodes (most connected - your core abstractions)
1. `User` - 231 edges
2. `verified_user()` - 138 edges
3. `UserFactory` - 71 edges
4. `log_in()` - 68 edges
5. `load_settings()` - 46 edges
6. `load_production_settings()` - 43 edges
7. `ValkeyCache` - 41 edges
8. `post_login()` - 38 edges
9. `session_token()` - 37 edges
10. `Decisions` - 37 edges

## Surprising Connections (you probably didn't know these)
- `Personal data is erased with the account (add it to user_anonymize)` --references--> `user_anonymize()`  [EXTRACTED]
  .agents/skills/add-model-endpoint/SKILL.md → apps/users/services.py
- `user_anonymize()` --calls--> `documents_erase()`  [EXTRACTED]
  apps/users/services.py → docs/cookbook/private-files.md
- `memberships_end()` --references--> `user_anonymize()`  [EXTRACTED]
  docs/cookbook/organizations.md → apps/users/services.py
- `Endpoint test checklist (happy path, 401, 404, 403, 422, business codes, query budget)` --references--> `UserFactory`  [INFERRED]
  .agents/skills/add-model-endpoint/SKILL.md → apps/users/tests/factories.py
- `Ninja schemas (Out with public_id alias, InputSchema, FilterSchema)` --references--> `InputSchema`  [EXTRACTED]
  .agents/skills/add-model-endpoint/SKILL.md → core/api/schemas.py

## Import Cycles
- None detected.

## Hyperedges (group relationships)
- **Model-to-endpoint recipe layers** — _agents_skills_add_model_endpoint_skill_basemodel, _agents_skills_add_model_endpoint_skill_service_conventions, _agents_skills_add_model_endpoint_skill_selector_rules, _agents_skills_add_model_endpoint_skill_schemas, _agents_skills_add_model_endpoint_skill_operation_declaration, _agents_skills_add_model_endpoint_skill_test_checklist [EXTRACTED 1.00]
- **Three client kinds and how each authenticates** — docs_clients_browser, docs_clients_mobile_desktop, docs_clients_server_client_credentials [EXTRACTED 1.00]
- **Work published after the transaction commits** — core_tasks_enqueue_on_commit, docs_cookbook_background_report_report_request, docs_cookbook_outbox_outbox_add, docs_cookbook_email_through_celery_send_rendered_email [EXTRACTED 1.00]
- **Security notification email template chain** — templates_account_email_base_message, templates_account_email_base_notification, templates_account_email_email_added_message [EXTRACTED 1.00]
- **Production refuses a bad environment at load and at start** — docs_decisions_two_layer_environment_guard, docs_security_production_secrets, docs_security_deploy_checks, docs_deploy_start_sh, docs_settings_production [EXTRACTED 1.00]
- **Recipe steps that extend account erasure** — apps_users_services_user_anonymize, docs_cookbook_private_files_documents_erase, docs_cookbook_organizations_memberships_end, docs_auth_readme_oauth, docs_auth_readme_phone [EXTRACTED 1.00]
- **API contract compatibility guard** — agents_openapi_regeneration, agents_http_contract_tests, _agents_skills_maintain_django_template_skill_apply_procedure, _github_oasdiff_levels [INFERRED 0.85]
- **User erasure that holds across backups and restores** — docs_user_deletion_anonymize, docs_deploy_backups, docs_deploy_restore, docs_decisions_backup_line_tested [INFERRED 0.85]
- **Row locks that make repeated or concurrent work take turns** — docs_cookbook_background_report_report_build, docs_cookbook_idempotent_create_order_create, docs_cookbook_organizations_lock, docs_cookbook_outbox_outbox_deliver [INFERRED 0.85]
- **Enumeration-safe account state emails (unknown account / account already exists)** — templates_account_email_unknown_account_message, templates_account_email_unknown_account_subject, templates_account_email_account_already_exists_message, templates_account_email_account_already_exists_subject, templates_account_email_unknown_account_message_account_enumeration_prevention [INFERRED 0.85]
- **In-app one-time code flows (email verification and password reset)** — templates_account_email_email_confirmation_message, templates_account_email_email_confirmation_signup_message, templates_account_email_email_confirmation_subject, templates_account_email_password_reset_code_message, templates_account_email_password_reset_code_subject, templates_account_email_email_confirmation_message_in_app_verification_code, templates_account_email_password_reset_code_message_password_reset_by_code [INFERRED 0.85]

## Communities (223 total, 54 thin omitted)

### Community 0 - "Valkey Cache Backend & Breaker"
Cohesion: 0.05
Nodes (34): Breaker, breaker_for(), ValkeyCache, closed_port_backend(), outage_session_token(), dead(), _Server, test_a_failed_server_does_not_stop_calls_to_another() (+26 more)

### Community 1 - "Core Middleware & Shared Fixtures"
Cohesion: 0.05
Nodes (7): probe(), SkipFailedProbes, _forget_request_id(), _readiness_failure(), _OnCommitErrors, unchecked_on_commit_errors(), test_a_streaming_response_runs_under_the_id_until_it_is_sent()

### Community 2 - "Valkey & Celery Worker Tests"
Cohesion: 0.06
Nodes (26): Migration, build_valkey_cache(), valkey_url(), _hung_valkey(), test_readiness_is_503_after_one_timeout_when_valkey_hangs(), test_the_api_is_served_when_valkey_hangs_after_a_single_wait(), broker_url(), _lines() (+18 more)

### Community 3 - "Account Recovery & Password Tests"
Cohesion: 0.08
Nodes (8): _address(), test_adding_an_address_longer_than_smtp_delivers_is_refused(), test_signup_keeps_the_longest_address_whole(), test_signup_refuses_an_address_longer_than_smtp_delivers(), test_a_password_with_a_context_word_is_refused(), test_signup_refuses_the_service_name_in_a_password(), test_the_words_come_from_the_setting_by_default(), test_words_shorter_than_four_characters_are_ignored()

### Community 4 - "Agent Rules & Development Guide"
Cohesion: 0.06
Nodes (29): personalize-django-template skill, Template placeholders (project, Project, project-name, example.com, project_db, admin@example.com), Personalization questions and derived values (name, slug, Docker name, domain, database, time zone, author, license), AGENTS.md (agent rules), scripts/check.sh (lint / test / openapi), name, volumes, postgres_db_data (+21 more)

### Community 5 - "Headless Auth & Convention Tests"
Cohesion: 0.06
Nodes (26): UsersConfig, _pending_reset(), _pending_verify_email(), test_a_wrong_reset_code_answers_alike_for_a_known_and_an_unknown_address(), test_a_wrong_reset_post_answers_alike_for_a_known_and_an_unknown_address(), test_admin_preflight_has_no_cors(), test_allauth_html_pages_are_not_mounted(), test_allauth_preflight_allows_configured_origin() (+18 more)

### Community 7 - "User Admin Permission Tests"
Cohesion: 0.09
Nodes (9): _AdminWithReadOnlyLastLogin, _change_data(), _messages(), _staff_with(), TestAdminActiveFlag, TestStaffWhoMayOnlyView, TestStaffWithoutSuperuser, TestUserAdmin (+1 more)

### Community 8 - "Browser Client & Error View Tests"
Cohesion: 0.08
Nodes (19): Browser, test_a_browser_signs_up_uses_the_api_and_logs_out(), test_a_login_from_another_site_is_refused(), test_a_password_change_keeps_this_browser_and_ends_the_other_sessions(), test_both_clients_get_the_views_the_project_replaces(), _call(), test_a_method_the_phone_route_does_not_have_is_405(), test_a_user_has_no_phone() (+11 more)

### Community 9 - "Request ID & JSON Error Middleware"
Cohesion: 0.06
Nodes (17): ApiCommonMiddleware, ApiJsonErrorMiddleware, ApiNoStoreMiddleware, HealthCheckMiddleware, _plain_text(), RequestIdMiddleware, test_a_body_allauth_cannot_decode_is_the_json_bad_request(), test_a_json_error_is_left_alone() (+9 more)

### Community 10 - "OpenAPI Conformance & Client IP"
Cohesion: 0.07
Nodes (12): get_client_ip(), _forwarded_chains(), _request(), test_a_header_without_an_address_falls_back_to_remote_addr(), test_axes_uses_the_shared_client_ip_rule(), test_fewer_hops_than_trusted_proxies_take_the_leftmost(), test_outside_production_a_forwarded_header_does_not_count(), test_what_the_client_writes_before_the_trusted_hops_does_not_count() (+4 more)

### Community 11 - "User & Email Admin"
Cohesion: 0.10
Nodes (6): AuthenticatorAdmin, EmailAddressAdmin, _is_superuser(), _UserAction, UserAdmin, UserSessionAdmin

### Community 12 - "Image Publish Workflow"
Cohesion: 0.05
Nodes (39): GH_TOKEN, IDENTITY, IMAGE, TAG, jobs, publish, actions, contents (+31 more)

### Community 13 - "Production Deploy Checks"
Cohesion: 0.11
Nodes (19): check_encrypted_connections(), check_public_names(), check_valkey_password(), _is_private(), _is_real(), _is_safe_url(), _check_deploy(), _refused() (+11 more)

### Community 14 - "Production Settings & Logging Tests"
Cohesion: 0.10
Nodes (28): load_production_settings(), load_settings_in_a_new_process(), test_an_empty_database_url_is_unset(), test_database_url_wins_over_postgres_vars(), test_databases_come_from_postgres_vars_when_url_is_unset(), test_production_bounds_connections_and_queries(), test_production_can_turn_server_side_cursors_off_for_a_pooler(), test_production_migrate_settings_drop_the_statement_timeout() (+20 more)

### Community 15 - "API Instance & Throttles"
Cohesion: 0.07
Nodes (10): AnonThrottle, UserThrottle, test_the_api_is_throttled(), test_the_schema_and_the_docs_are_for_staff(), test_two_components_of_the_contract_do_not_share_a_name(), _CheckoutThrottle, _ok(), test_a_forged_forwarded_header_does_not_change_the_client() (+2 more)

### Community 16 - "API Exception Handlers"
Cohesion: 0.10
Nodes (23): _django_errors(), _ninja_errors(), _register_domain_handlers(), conflict(), duplicate(), on_application_error(), on_django_validation(), on_integrity_error() (+15 more)

### Community 17 - "Decisions, CI & Supply Chain"
Cohesion: 0.07
Nodes (12): backup.sh script, Contract conformance with schemathesis, ci.yml workflow jobs (secrets, lint, api-contract, test, docker), Docker job (Trivy scan and production smoke test), gitleaks secrets job, Typed clients generated from the OpenAPI contracts, Decisions, Database backups (backup.sh, 30-day retention, no session tables) (+4 more)

### Community 18 - "Compose File Tests"
Cohesion: 0.14
Nodes (26): _command(), development(), _load(), production(), _run_valkey_command(), test_a_server_that_a_provider_runs_can_be_left_out(), test_beat_is_optional(), test_devcontainer_copies_a_missing_env_file_and_keeps_an_existing_one() (+18 more)

### Community 19 - "Deploy, CI & Supply Chain"
Cohesion: 0.08
Nodes (21): maintain-django-template skill, Dependabot (weekly update proposals), migrate.sh script, CI, pip-audit dependency audit, Dependabot updates (weekly, 7-day cooldown), Docker image pins, Required status checks on main (+13 more)

### Community 20 - "Server Client Tokens"
Cohesion: 0.08
Nodes (11): ClientToken, SessionToken, client_token(), oauth_client(), post_client_login(), erp(), test_a_server_reaches_only_what_its_scope_opens(), test_a_wrong_secret_gets_no_token() (+3 more)

### Community 21 - "API, Security & Files Guides"
Cohesion: 0.09
Nodes (17): add-model-endpoint skill, API conventions, /_allauth/ contract (allauth's own format), Optional authentication features, File uploads, Upload endpoint (multipart POST), Next steps (post-copy checklist), Docs index (+9 more)

### Community 22 - "Users API Views"
Cohesion: 0.10
Nodes (16): AccountDeleteIn, UserOut, users_get(), users_list(), users_me_delete_account(), users_me_get(), users_me_update(), users_update() (+8 more)

### Community 23 - "Session Lifetime Tests"
Cohesion: 0.15
Nodes (24): test_an_app_token_is_no_cookie(), _reset_after(), test_the_code_is_refused_after_ten_minutes(), test_the_code_signs_the_account_in_until_ten_minutes(), test_the_reset_code_is_refused_after_three_minutes(), test_the_reset_code_works_until_three_minutes(), _verify_after(), session_token() (+16 more)

### Community 24 - "API Schemas & Storable Text"
Cohesion: 0.09
Nodes (14): _check_datetime(), _check_text(), ErrorSchema, FieldErrorSchema, FilterSchema, storable(), ValidationErrorSchema, _ChildIn (+6 more)

### Community 25 - "Shared Pytest Fixtures"
Cohesion: 0.08
Nodes (12): assert_constant_queries(), _clear_cache(), clear_caches(), _fresh_valkey_breakers(), no_email_rate_limits(), on_commit_errors(), _outside_a_request(), security_events() (+4 more)

### Community 26 - "User Deactivation & Session End"
Cohesion: 0.11
Nodes (14): Options, anonymized_email(), sessions_end(), user_deactivate(), user_reactivate(), _on_login(), _signed_in(), test_an_imported_account_can_still_be_deactivated_and_erased() (+6 more)

### Community 27 - "Primary Email Sync & Signup Form"
Cohesion: 0.11
Nodes (11): _UserService, SignupForm, User, Meta, user_primary_email_sync(), _sessions_listed_during_a_login(), _addresses(), test_a_user_without_addresses_gets_a_primary_verified_one() (+3 more)

### Community 28 - "Environment Settings Loader"
Cohesion: 0.14
Nodes (19): BaseEnv, ProductionEnv, read_env(), _other_value(), production_env(), _settings(), test_a_list_is_comma_separated(), test_a_password_may_not_hold_the_name_of_the_service() (+11 more)

### Community 29 - "Settings Modules & Guards"
Cohesion: 0.10
Nodes (8): build_headless_frontend_urls(), LoggerConfig, LoggingConfig, Mailer, MailerOptions, Storage, test_headless_frontend_urls_drop_a_trailing_slash(), django-anymail HTTPS API fallback

### Community 30 - "Sessions & Password Validation"
Cohesion: 0.09
Nodes (6): is_outside_admin(), lockout_username(), _start_clock(), _password(), test_256_characters_are_accepted(), test_signup_refuses_a_too_long_password()

### Community 31 - "BaseModel & Model Conventions"
Cohesion: 0.08
Nodes (16): Domain model on BaseModel (UUIDv7 public_id and timestamps), BaseModel, Meta, note(), test_a_model_gets_a_public_id_of_its_own_and_its_times(), test_updated_at_goes_with_every_partial_save(), private_storage() (reports), ReportRun (+8 more)

### Community 32 - "Celery Worker Test Tasks"
Cohesion: 0.10
Nodes (6): holds_for(), _append(), crash(), hold(), record(), wait_until()

### Community 33 - "Threat Model, Email & MFA"
Cohesion: 0.09
Nodes (13): MFAAdapter (encrypts TOTP secrets with fernet()), Authentication threat model, Sending email through Celery recipe, Customer, DJANGO_FIELD_ENCRYPTION_KEYS / FIELD_ENCRYPTION_KEYS, EncryptedTextField, fernet() (cached MultiFernet), Fernet field encryption (cryptography) (+5 more)

### Community 34 - "Dependabot Configuration"
Cohesion: 0.07
Nodes (26): default-days, exclude, patterns, patterns, patterns, docker, docker-compose, github-actions (+18 more)

### Community 35 - "API Error Format Tests"
Cohesion: 0.12
Nodes (12): InputSchema, client_for(), _ItemIn, _OrderIn, test_a_duplicate_only_the_database_sees_is_a_conflict(), view(), test_a_tampered_cursor_is_a_validation_error(), test_a_validation_error_is_ninjas_own_list() (+4 more)

### Community 36 - "Cookbook Recipes"
Cohesion: 0.08
Nodes (13): X-Session-Token or session cookie credentials, Append-only tables recipe, django-pgtrigger (pgtrigger.Protect), LedgerEntry, LedgerEntryAdmin (read-only admin), Audit log recipe, _audit_without_email() pre_save receiver, django-auditlog (+5 more)

### Community 37 - "User Factory & Users API Tests"
Cohesion: 0.16
Nodes (17): UserFactory, Meta, test_a_cookie_is_no_app_token(), _detail(), test_a_user_reads_and_renames_themselves(), test_an_empty_patch_changes_nothing(), test_an_invalid_patch_changes_nothing(), test_an_undeclared_method_is_a_json_405() (+9 more)

### Community 38 - "Background Tasks & Idempotency"
Cohesion: 0.09
Nodes (14): Recipe: a report built in the background, 202 Accepted then polling, A create the client may repeat (recipe), order_create(), orders_create (201 new, 200 repeat), Work that must not be lost (outbox) recipe, outbox_add(), OutboxMessage (+6 more)

### Community 39 - "URLs & Admin Search Tests"
Cohesion: 0.09
Nodes (5): PhoneView, _plan(), _searchable_models(), test_an_admin_search_uses_an_index(), test_every_searchable_admin_is_checked()

### Community 40 - "Account Email Tests"
Cohesion: 0.12
Nodes (8): _pending(), _signup(), test_a_broken_email_template_is_not_swallowed(), test_a_certificate_the_system_does_not_trust_does_not_fail_the_request(), test_an_smtp_failure_log_leaves_out_the_recipient(), test_production_reads_the_mailer_timeout_from_env(), test_production_reads_the_subject_prefix_of_account_emails(), test_resends_are_capped_and_login_starts_a_new_flow()

### Community 41 - "Celery Task Logging"
Cohesion: 0.12
Nodes (10): add_request_id(), bind_log_context(), clear_log_context(), bind_task(), unbind_task(), _record(), test_a_json_line_written_inside_a_task_names_the_task(), test_celery_loggers_write_through_the_console_handler() (+2 more)

### Community 42 - "Session Store & Lifetime"
Cohesion: 0.11
Nodes (6): rekey_password_hash(), SessionStore, keep_alive(), LifetimeSessionTokenStrategy, SessionLifetimeMiddleware, SessionRecordMiddleware

### Community 43 - "Security Event Tests"
Cohesion: 0.21
Nodes (18): _security(), test_a_change_refused_for_another_reason_is_not_a_wrong_current_password(), test_a_failed_login_for_an_unknown_address_names_no_account(), test_a_failed_login_names_the_account_and_nothing_a_client_sent(), test_a_login_and_a_logout_are_logged(), test_a_logout_by_an_anonymous_client_is_not_an_event(), test_a_password_change_is_logged(), test_a_password_reset_is_logged() (+10 more)

### Community 44 - "Production API Docs & Local Settings Tests"
Cohesion: 0.12
Nodes (12): _child_env(), _environment(), _fresh_settings_modules(), run_python(), test_importing_the_package_keeps_production_as_the_default_settings(), test_the_worker_finds_the_tasks_of_every_app(), _load(), test_a_remote_database_from_the_env_file_is_refused() (+4 more)

### Community 45 - "Login Helper & Account Journey"
Cohesion: 0.12
Nodes (13): test_a_password_change_ends_the_old_sessions_and_issues_a_new_one(), test_a_user_adds_an_email_verifies_it_makes_it_primary_and_logs_in_with_it(), test_logging_out_ends_only_that_session(), test_an_address_another_account_verified_stays_with_that_account(), _logged_in(), test_promoting_an_email_needs_reauthentication(), _limit(), test_a_login_past_the_limit_ends_the_oldest_session() (+5 more)

### Community 46 - "REST Conventions & Upload Tests"
Cohesion: 0.13
Nodes (10): token_for(), verify_email(), test_an_api_view_that_sets_its_own_cache_control_keeps_it(), test_api_path_without_trailing_slash_is_404_not_a_redirect(), test_api_responses_are_not_cacheable_by_default(), test_error_answers_of_the_api_and_allauth_are_not_cacheable(), test_no_store_is_only_for_the_api(), _json_body_of() (+2 more)

### Community 47 - "Settings Loading Test Helpers"
Cohesion: 0.17
Nodes (14): load_settings(), test_a_longer_time_limit_moves_the_redelivery_too(), test_a_stopping_worker_finishes_its_tasks_before_docker_kills_it(), test_an_explicit_broker_url_replaces_the_built_one(), test_the_broker_is_database_one_of_the_same_valkey(), test_the_certificate_of_a_tls_broker_is_verified(), _env_file(), test_a_missing_file_is_not_an_error() (+6 more)

### Community 48 - "Dependency Audit Workflow"
Cohesion: 0.09
Nodes (22): runs-on, steps, timeout-minutes, concurrency, cancel-in-progress, group, jobs, audit (+14 more)

### Community 49 - "Gunicorn & JSON Logging Tests"
Cohesion: 0.19
Nodes (11): _access_atoms(), _access_record(), _configure_gunicorn(), _gunicorn_conf(), restore_logging(), test_a_probe_request_line_in_a_header_keeps_the_request_in_the_log(), test_a_stopping_web_process_answers_its_requests_before_docker_kills_it(), test_gunicorn_access_log_drops_the_health_probe() (+3 more)

### Community 50 - "Clients & Production Launch"
Cohesion: 0.11
Nodes (18): Throttling (user, anon and per-operation scopes), Authentication flow (allauth headless signup, verify by code, X-Session-Token), Clients, Email links to frontend pages (FRONTEND_URL, HEADLESS_FRONTEND_URLS), Mobile and desktop client (X-Session-Token), Next.js in production behind nginx, Server client (OAuth 2.0 client credentials grant, scoped Bearer token), Capacity sizing (RAM, Argon2 memory, connections) (+10 more)

### Community 51 - "CI Job Steps"
Cohesion: 0.14
Nodes (22): if, runs-on, steps, timeout-minutes, runs-on, steps, timeout-minutes, jobs (+14 more)

### Community 52 - "User Manager Tests"
Cohesion: 0.14
Nodes (6): _fullwidth(), test_commands_find_an_address_in_any_case(), test_create_user_in_a_migration_normalizes_the_email(), test_createsuperuser_command(), TestEmailNormalizedOnEveryWrite, TestUserManager

### Community 53 - "Organizations Recipe & Signup Form"
Cohesion: 0.11
Nodes (20): invitation_accept(), invitation_create(), invitation_list() selector, invitation_withdraw(), invitations_accept (POST /invitations/{id}/accept/), InvitationThrottle (organizations.invitation), InvitedSignupForm, _keep_an_owner() (409 owner_required) (+12 more)

### Community 54 - "CI Docker Build Steps"
Cohesion: 0.10
Nodes (21): with, build-args, cache-from, cache-to, context, exit-code, fetch-depth, file (+13 more)

### Community 55 - "Login & Account Journey Tests"
Cohesion: 0.13
Nodes (12): test_sign_up_verify_log_in_edit_the_profile_and_log_out(), test_login_lockout_is_400_too_many_login_attempts_without_retry_after(), test_a_unicode_spelling_of_an_address_does_not_log_in(), _password_login(), test_a_deactivated_account_answers_its_password_like_a_wrong_one(), test_a_deactivated_accounts_password_counts_as_a_failed_login(), test_a_failed_login_costs_one_password_hash(), test_headless_signup_is_rate_limited() (+4 more)

### Community 56 - "Production Django Service"
Cohesion: 0.12
Nodes (20): create_host_path, volumes, cap_drop, env_file, image, init, mem_limit, pids_limit (+12 more)

### Community 57 - "Email Text Templates"
Cohesion: 0.14
Nodes (15): account_already_exists_message.txt (Account Already Exists Email Body), account_already_exists_subject.txt (Subject: Account already exists), base_message.txt (Base Email Message Layout), frontend_url (Frontend App Link in Emails), Email Signature Block (-- delimiter, email_signature_name, frontend_url), base_notification.txt (Base Security Notification Email), email_added_message.txt (Email Added Notification Body), email_added_subject.txt (Subject: An email address was added to your account) (+7 more)

### Community 58 - "README & Bruno Overview"
Cohesion: 0.12
Nodes (10): Bruno collection (manual API requests), README.md: Agentic Django, django-allauth (headless mode; MFA, phone and OAuth off), Django Ninja (OpenAPI 3.1 JSON API), HackSoft Django Styleguide (services and selectors), Mailpit (development email on port 8025), Password change and password reset by emailed code, PostgreSQL 19 (durable data, sessions included) (+2 more)

### Community 59 - "Anonymize Command & Session Admin Tests"
Cohesion: 0.17
Nodes (11): _row(), test_a_search_finds_the_sessions(), test_a_session_is_read_only_in_the_admin(), _run(), test_a_rule_that_refuses_is_a_command_error(), test_a_wrong_confirmation_changes_nothing(), test_noinput_with_the_email_erases_the_person_and_keeps_the_row(), test_the_id_of_nobody_is_refused() (+3 more)

### Community 60 - "Admin Lockout Tests"
Cohesion: 0.29
Nodes (13): _admin_login(), _fail_admin_logins(), _logged_in(), staff(), _staff(), test_a_lockout_holds_one_username_from_one_ip_only(), test_admin_lockout_does_not_block_headless_login(), test_admin_login_locks_after_failure_limit() (+5 more)

### Community 61 - "Bruno Collection Settings"
Cohesion: 0.11
Nodes (18): key, placement, type, value, ignore, presets, bundled, extensions (+10 more)

### Community 62 - "Sentry Event Filtering"
Cohesion: 0.13
Nodes (7): before_send(), _filtered(), init_sentry(), test_a_name_that_only_contains_a_short_word_is_kept(), test_a_value_under_a_secret_name_is_filtered(), test_sentry_is_on_only_with_a_dsn(), test_the_credentials_of_a_url_are_filtered()

### Community 63 - "Sentry Privacy Tests"
Cohesion: 0.22
Nodes (12): failed_request(), failed_task(), _leaks(), _sent(), test_a_caller_cannot_turn_tracing_on(), test_a_failed_request_reports_its_id(), test_a_failed_request_sends_nothing_private(), test_a_failed_task_sends_nothing_private() (+4 more)

### Community 64 - "Production PostgreSQL Service"
Cohesion: 0.11
Nodes (19): POSTGRES_DB, POSTGRES_PASSWORD, POSTGRES_USER, cap_drop, command, environment, image, mem_limit (+11 more)

### Community 65 - "Environment Value Types"
Cohesion: 0.12
Nodes (7): admin_path(), real_secret(), redis_url(), required(), split_commas(), strong_key(), test_required_refuses_only_none()

### Community 66 - "User Admin Forms"
Cohesion: 0.16
Nodes (9): _clean_unique_email(), UserAdminChangeForm, Meta, UserAdminCreationForm, Meta, _creation_form(), _email_error_codes(), TestUserAdminChangeForm (+1 more)

### Community 68 - "User Manager & Queryset"
Cohesion: 0.14
Nodes (3): _rehearse(), UserManager, UserQuerySet

### Community 69 - "Emailed Codes & Session Fixation"
Cohesion: 0.18
Nodes (12): test_a_reset_ends_every_session_and_the_new_password_logs_in(), _reset(), _reset_request(), test_a_reset_code_works_once(), test_a_reset_code_works_only_in_the_session_that_asked_for_it(), test_the_third_wrong_reset_code_ends_the_flow(), test_the_third_wrong_verification_code_ends_the_flow(), test_mixed_case_signup_and_login() (+4 more)

### Community 70 - "Hard Delete Command Tests"
Cohesion: 0.21
Nodes (11): protected_email_addresses(), _run(), test_a_malformed_public_id_is_refused(), test_an_unknown_public_id_is_an_error(), test_interactive_confirmation(), test_noinput_with_the_email_deletes_the_user_and_its_cascade(), test_noinput_without_a_matching_email_deletes_nothing(), test_protected_rows_stop_the_delete() (+3 more)

### Community 71 - "Production Start & Secret Guards"
Cohesion: 0.12
Nodes (13): start.sh script, POSTGRES_IDLE_IN_TRANSACTION_TIMEOUT_MS, POSTGRES_STATEMENT_TIMEOUT_MS, REMAP_SIGTERM, start-worker.sh script, Production Compose stack, Production start sequence (check --deploy, migrate, Gunicorn), Running the image on a container platform (+5 more)

### Community 72 - "Architecture & Layer Rules"
Cohesion: 0.12
Nodes (8): Architecture, Database timeouts (statement 30 s, idle in transaction 60 s, connect 5 s; worker 300 s), Deployment topology (host proxy, gunicorn and WhiteNoise, PostgreSQL, Valkey, worker), HackSoft Django Styleguide, Health probes (/health/live/ and /health/), Request ids (X-Request-ID in every log line, Sentry event and task), N+1 detection with django-zeal, Local settings

### Community 73 - "Session List & Sign Out"
Cohesion: 0.22
Nodes (12): user_sign_out(), test_a_login_stays_listed_when_another_request_lists_the_sessions(), _admin_client(), _recorded(), _staff(), test_a_cookie_session_is_recorded_for_its_own_user_not_a_token_sent_with_it(), test_a_recorded_cookie_session_costs_no_query_afterwards(), test_a_session_the_admin_gave_a_new_key_is_recorded_again() (+4 more)

### Community 74 - "Query Budget Tests"
Cohesion: 0.22
Nodes (10): budget_user(), test_admin_change_view_query_count_does_not_grow_with_users(), test_admin_changelist_query_count_does_not_grow_with_users(), test_detail_budget(), test_list_budget(), test_list_query_count_does_not_grow_with_other_users(), test_login_budget(), test_me_budget() (+2 more)

### Community 75 - "Storage Settings Tests"
Cohesion: 0.17
Nodes (9): SettingsRefusedError, test_a_database_needs_a_url_or_every_postgres_variable(), _storages(), test_s3_addresses_a_public_file_without_a_signature(), test_s3_backend_is_selected_by_environment(), test_s3_without_a_bucket_is_refused(), test_s3_without_the_image_extra_is_refused(), test_the_private_folder_is_next_to_the_public_one() (+1 more)

### Community 76 - "Environment Example Tests"
Cohesion: 0.21
Nodes (12): LocalEnv, _assignments(), _keys(), _refusal(), _shell_variables(), test_a_filled_production_example_loads(), test_a_verbatim_copy_of_the_development_example_loads(), test_a_verbatim_copy_of_the_production_example_is_refused() (+4 more)

### Community 77 - "JSON Log Formatter"
Cohesion: 0.17
Nodes (8): AccessJsonFormatter, JsonFormatter, _unescape(), _boom(), _record(), test_json_formatter_includes_the_process_the_traceback_and_the_stack(), test_json_formatter_writes_an_extra_json_cannot_encode_as_text(), test_the_configured_console_handler_writes_the_request_id()

### Community 78 - "Task Enqueueing Tests"
Cohesion: 0.21
Nodes (8): ping(), _enqueue_errors(), _notify(), test_a_failed_publish_is_logged_and_the_other_callbacks_still_run(), test_a_task_is_published_once_after_the_commit(), test_arguments_must_be_plain_json_values(), test_enqueue_on_commit_is_bounded_when_the_broker_hangs(), test_enqueue_on_commit_survives_a_closed_broker()

### Community 79 - "Health Probe Tests"
Cohesion: 0.17
Nodes (10): test_a_script_prefix_does_not_hide_the_probe(), test_head_answers_each_probe_as_get_does_without_the_body(), test_health_database_unavailable(), test_health_ignores_disallowed_host(), test_health_is_strict_while_the_cache_fails_open(), test_health_ok(), test_health_rejects_non_get_as_plain_text(), test_health_skips_ssl_redirect() (+2 more)

### Community 80 - "Argon2 Password Hasher"
Cohesion: 0.16
Nodes (6): Argon2PasswordHasher, _cost(), test_a_hash_from_djangos_argon2_verifies_with_the_template_hasher(), test_a_new_password_is_hashed_with_the_template_hasher(), test_a_pbkdf2_hash_from_djangos_default_settings_still_verifies(), test_the_hasher_hashes_with_the_cost_from_settings()

### Community 81 - "Production Valkey Service"
Cohesion: 0.12
Nodes (16): VALKEY_MAXMEMORY, VALKEY_PASSWORD, valkey, cap_drop, command, environment, image, mem_limit (+8 more)

### Community 82 - "Security Event Signals"
Cohesion: 0.23
Nodes (7): log_security_event(), _on_admin_locked_out(), _on_authentication_step(), _on_email_confirmed(), _on_login_failed(), _on_user_event(), public_id()

### Community 83 - "Email Address Admin Tests"
Cohesion: 0.26
Nodes (8): test_a_search_finds_the_address(), test_an_address_already_verified_is_not_confirmed_again(), test_an_address_another_account_verified_stays_unverified(), test_only_a_superuser_verifies_an_address_of_staff(), test_staff_who_may_only_view_cannot_verify(), test_the_action_verifies_an_address(), test_the_primary_address_is_not_changed_here(), _verify()

### Community 84 - "Email Template Tests"
Cohesion: 0.31
Nodes (10): _assert_headless_body(), _signup(), _signup_and_verify(), _subject(), test_add_email_uses_distinct_copy_not_the_signup_wording(), test_already_exists_email_uses_the_project_copy(), test_password_reset_of_a_known_address_uses_the_project_code_subject(), test_signup_uses_the_project_verification_subject_and_signup_copy() (+2 more)

### Community 85 - "CSRF & Credential Tests"
Cohesion: 0.23
Nodes (9): _csrf_client(), _csrf_token(), test_a_bad_token_falls_back_to_the_session_cookie_and_its_csrf_token(), test_a_live_session_of_a_deactivated_user_is_no_credential(), test_a_session_cookie_with_a_nul_is_no_session(), test_a_session_cookie_without_the_csrf_token_is_a_json_403(), test_a_session_cookie_writes_with_the_csrf_token(), test_a_token_wins_over_another_users_session_cookie() (+1 more)

### Community 86 - "Domain Errors & Error Contract"
Cohesion: 0.15
Nodes (3): ApplicationError, RuleStatus, Error codes registry

### Community 87 - "Security Notification Tests"
Cohesion: 0.21
Nodes (10): _assert_notification(), _password_change_notice(), _reauthenticated_client(), test_a_password_change_is_announced(), test_a_password_reset_is_announced(), test_a_takeover_through_a_new_primary_address_reaches_the_old_one(), test_a_verified_new_address_is_announced_to_the_primary_address(), test_the_notice_gives_the_time_in_utc_whatever_the_server_time_zone() (+2 more)

### Community 88 - "Bruno: Verify Email"
Cohesion: 0.14
Nodes (13): data, type, http, auth, body, method, url, info (+5 more)

### Community 89 - "Bruno: Update Me"
Cohesion: 0.14
Nodes (13): data, type, http, auth, body, method, url, info (+5 more)

### Community 90 - "Bruno: Delete Account"
Cohesion: 0.14
Nodes (13): data, type, http, auth, body, method, url, info (+5 more)

### Community 91 - "Bruno: Update User"
Cohesion: 0.14
Nodes (13): data, type, http, auth, body, method, url, info (+5 more)

### Community 92 - "Bruno: End Session"
Cohesion: 0.14
Nodes (13): data, type, http, auth, body, method, url, info (+5 more)

### Community 93 - "Version Pin & Backup Tests"
Cohesion: 0.18
Nodes (5): test_a_generated_secret_needs_no_escaping(), test_the_dump_leaves_out_the_rows_of_every_table_with_session_keys(), test_each_image_tag_has_one_digest_everywhere(), test_a_tool_has_one_version(), test_an_image_has_one_version()

### Community 94 - "Production Celery Worker"
Cohesion: 0.14
Nodes (14): cap_drop, command, env_file, image, init, mem_limit, pids_limit, read_only (+6 more)

### Community 95 - "Publish Triggers & Pinned Tools"
Cohesion: 0.15
Nodes (9): oasdiff-levels.txt (oasdiff severity overrides), concurrency, cancel-in-progress, group, name, on, push, permissions (+1 more)

### Community 96 - "User Write Service Tests"
Cohesion: 0.23
Nodes (6): _full_account(), _stored(), test_a_stale_user_does_not_undo_another_write(), test_a_write_leaves_every_other_user_alone(), test_a_write_that_fails_halfway_changes_nothing(), test_an_account_deactivated_since_it_was_read_is_not_written()

### Community 97 - "Email & Signup Views"
Cohesion: 0.22
Nodes (3): _email_taken(), EmailView, SignupView

### Community 98 - "User Row Lock"
Cohesion: 0.24
Nodes (8): user_lock(), _add_a_row_of(), _do_not_wait(), _lock(), test_another_request_can_add_a_row_of_a_locked_user(), test_two_requests_never_hold_the_lock_at_once(), document_create(), documents_create (multipart POST)

### Community 99 - "Account Deletion Tests"
Cohesion: 0.29
Nodes (9): _delete(), test_a_browser_loses_its_cookie_too(), test_a_staff_account_is_refused(), test_a_wrong_password_changes_nothing(), test_an_anonymous_request_is_a_401(), test_another_users_cookie_next_to_the_token_stays_signed_in(), test_guessing_the_password_is_limited(), test_the_password_erases_the_account_and_ends_every_session() (+1 more)

### Community 100 - "Bruno: Sign Up"
Cohesion: 0.15
Nodes (12): data, type, http, body, method, url, info, name (+4 more)

### Community 101 - "Bruno: Log In"
Cohesion: 0.15
Nodes (12): data, type, http, body, method, url, info, name (+4 more)

### Community 102 - "Bruno: Request Password Reset"
Cohesion: 0.15
Nodes (12): data, type, http, body, method, url, info, name (+4 more)

### Community 104 - "Production Celery Beat"
Cohesion: 0.15
Nodes (13): cap_drop, command, env_file, image, init, mem_limit, pids_limit, profiles (+5 more)

### Community 105 - "CI Triggers & Concurrency"
Cohesion: 0.17
Nodes (10): concurrency, cancel-in-progress, group, name, on, pull_request, push, permissions (+2 more)

### Community 106 - "Session Race Tests"
Cohesion: 0.26
Nodes (9): _assert_erased(), _erase(), test_a_login_that_crosses_an_erasure_is_refused(), erased_meanwhile(), test_a_password_change_does_not_give_back_a_role(), test_a_password_change_does_not_undo_an_erasure(), erased_meanwhile(), test_a_request_that_crosses_an_erasure_writes_nothing_back() (+1 more)

### Community 107 - "Signup Race Tests"
Cohesion: 0.26
Nodes (5): _refuse_every_user(), _signup_at_once(), test_a_signup_that_loses_the_race_is_told_the_address_is_taken(), test_an_integrity_error_of_another_constraint_stays_an_error(), test_racing_signups_for_one_address_create_one_account_and_no_error()

### Community 109 - "Request ID Log Filter"
Cohesion: 0.20
Nodes (5): RequestIdFilter, _Collect, test_a_response_django_logs_keeps_the_request_id(), test_json_formatter_writes_one_object_with_request_id_and_extra(), _with_request_id()

### Community 110 - "Production Image Build"
Cohesion: 0.26
Nodes (12): APP_NAME, APP_RELEASE, USER_GID, USER_UID, UV_EXTRAS, args, context, dockerfile (+4 more)

### Community 111 - "CI PostgreSQL Environment"
Cohesion: 0.20
Nodes (12): env, DJANGO_SETTINGS_MODULE, POSTGRES_DB, POSTGRES_HOST, POSTGRES_PASSWORD, POSTGRES_PORT, POSTGRES_USER, env (+4 more)

### Community 112 - "Enqueue on Commit & Outbox"
Cohesion: 0.18
Nodes (5): enqueue_on_commit(), send_rendered_email task (users.send_rendered_email), CELERY_BEAT_SCHEDULE orders-outbox-sweep (every 60s), outbox_sweep() service, orders.outbox_sweep task

### Community 113 - "User Anonymization"
Cohesion: 0.36
Nodes (7): user_anonymize(), test_anonymize_erases_personal_data_and_keeps_the_row(), test_anonymize_removes_addresses_and_authenticators(), test_anonymize_rolls_back_when_full_clean_fails(), test_anonymize_scrubs_the_admin_history(), test_anonymize_signs_the_user_out_and_frees_the_email(), _verified_user()

### Community 114 - "Primary Email Conflict Tests"
Cohesion: 0.35
Nodes (6): _make_primary(), _owner_verifies(), _refuse_the_claimed_address(), _sign_up_without_verifying(), test_an_integrity_error_of_another_constraint_is_not_answered_as_email_taken(), test_making_an_address_another_account_holds_primary_is_refused_whole()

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

### Community 122 - "Session Cookie Authentication"
Cohesion: 0.18
Nodes (5): ClientRequest, SessionCookie, _orders(), _stock(), Upstream workarounds tracked until fixed

### Community 124 - "Valkey Settings Tests"
Cohesion: 0.24
Nodes (7): _default_cache(), _key_prefix(), test_an_empty_cache_key_prefix_falls_back_to_the_default(), test_every_environment_but_tests_caches_in_valkey(), test_the_cache_fails_fast(), test_timeouts_and_database_come_from_the_environment(), test_valkey_url_sets_the_database_and_keeps_scheme_and_query()

### Community 125 - "Development Image Build"
Cohesion: 0.29
Nodes (11): HOST_GID, HOST_UID, args, context, dockerfile, build, build, build (+3 more)

### Community 126 - "Production Compose File"
Cohesion: 0.18
Nodes (9): name, services, volumes, postgres_db_data, valkey_data, x-django-image, image, x-logging (+1 more)

### Community 127 - "Production Service Dependencies"
Cohesion: 0.22
Nodes (11): depends_on, depends_on, django, postgres_db, valkey, condition, depends_on, condition (+3 more)

### Community 128 - "Background Report Recipe"
Cohesion: 0.18
Nodes (10): report_build(), report_fail(), report_generate task (reports.generate), report_generate_killed() task_failure receiver, report_lost task (reports.lost), report_request(), ReportRunIn, ReportRunOut (+2 more)

### Community 129 - "Pinned Tools & CI Setup"
Cohesion: 0.20
Nodes (9): Python package audit (uv lock dry-run, tree --outdated, pip-audit), description, inputs, install-dependencies, default, description, name, runs (+1 more)

### Community 130 - "Access Denied Events"
Cohesion: 0.40
Nodes (6): PermissionDeniedLogMiddleware, _denials(), test_a_refusal_before_authentication_names_no_account(), test_a_refused_user_is_logged_by_public_id(), test_an_anonymous_csrf_failure_is_logged_without_an_account(), test_other_refusals_are_not_permission_denied_events()

### Community 131 - "Route Listing Test Helpers"
Cohesion: 0.33
Nodes (3): test_no_allauth_route_answers_500_to_an_anonymous_request(), all_routes(), root_urlpatterns()

### Community 132 - "Authenticator Admin Tests"
Cohesion: 0.40
Nodes (6): _authenticator(), test_a_search_finds_the_authenticators_by_owner(), test_a_superuser_deletes_an_authenticator(), test_an_authenticator_is_not_added_or_changed_in_the_admin(), test_an_authenticator_page_never_shows_the_raw_secret(), test_only_a_superuser_deletes_an_authenticator()

### Community 133 - "Flows After Erasure Tests"
Cohesion: 0.27
Nodes (6): _started(), test_a_reset_code_does_not_set_a_password(), test_a_signup_code_does_not_bring_the_address_back(), test_a_signup_code_does_not_verify_a_deactivated_account(), test_a_signup_code_does_not_verify_an_address_that_staff_corrected(), _verify()

### Community 134 - "Debug Report Redaction"
Cohesion: 0.29
Nodes (3): SafeExceptionReporterFilter, test_safe_settings_never_contain_the_valkey_password(), test_the_smtp_login_is_hidden_and_the_rest_of_the_mailer_is_not()

### Community 135 - "Production Log Rotation"
Cohesion: 0.31
Nodes (10): logging, logging, logging, driver, options, max-file, max-size, logging (+2 more)

### Community 136 - "Python Setup Action"
Cohesion: 0.20
Nodes (10): steps, if, name, run, shell, uses, with, cache-python (+2 more)

### Community 137 - "CI Test Services"
Cohesion: 0.20
Nodes (10): VALKEY_URL, test, valkey, env, runs-on, services, timeout-minutes, image (+2 more)

### Community 138 - "Pre-commit Hooks"
Cohesion: 0.22
Nodes (7): exclude, args, id, repos, hooks, repo, rev

### Community 141 - "CORS Tests"
Cohesion: 0.44
Nodes (4): test_a_browser_client_may_read_the_contract_headers(), test_a_browser_client_may_send_the_headless_headers(), test_an_unknown_origin_gets_no_cors_headers(), test_static_files_are_served_but_not_readable_from_any_origin()

### Community 142 - "API Error Response Tests"
Cohesion: 0.31
Nodes (4): test_a_body_over_the_size_limit_is_400(), test_a_malformed_body_is_400(), test_unauthenticated_is_401_with_its_header(), test_users_me_returns_429_with_retry_after()

### Community 143 - "Development Service Dependencies"
Cohesion: 0.25
Nodes (9): depends_on, depends_on, mailpit, postgres_db, valkey, depends_on, condition, condition (+1 more)

### Community 144 - "Development Environment Variables"
Cohesion: 0.42
Nodes (9): environment, environment, environment, DJANGO_MAILER_HOST, DJANGO_MAILER_PORT, DJANGO_SETTINGS_MODULE, POSTGRES_HOST, POSTGRES_PORT (+1 more)

### Community 145 - "Production Health Checks"
Cohesion: 0.56
Nodes (9): healthcheck, healthcheck, interval, retries, start_period, test, timeout, healthcheck (+1 more)

### Community 146 - "Gunicorn Configuration"
Cohesion: 0.25
Nodes (3): on_starting(), SkipHealthAccessLog, Gunicorn configuration

### Community 147 - "Private Files Recipe"
Cohesion: 0.22
Nodes (7): Private files recipe, document_delete(), document_list() selector, DocumentAdmin, documents_delete (DELETE), documents_download (GET file), documents_erase()

### Community 148 - "User Id by Email"
Cohesion: 0.29
Nodes (3): user_public_id_by_email(), credentials_user_id(), test_an_address_typed_differently_names_the_same_account()

### Community 149 - "User Update Service"
Cohesion: 0.32
Nodes (4): user_update(), UserChanges, test_user_update_does_not_overwrite_unrelated_columns(), test_user_update_validates_max_length()

### Community 151 - "Shared Throttle State Tests"
Cohesion: 0.25
Nodes (3): test_another_threads_check_does_not_let_a_limited_client_through(), test_production_shares_one_proxy_count(), test_threads_do_not_share_the_state_of_a_check()

### Community 152 - "Development Celery Worker"
Cohesion: 0.25
Nodes (8): command, env_file, image, init, scale, stop_grace_period, volumes, celery_worker

### Community 153 - "Development Health Checks"
Cohesion: 0.54
Nodes (8): healthcheck, interval, retries, start_period, test, timeout, healthcheck, healthcheck

### Community 154 - "Development PostgreSQL Service"
Cohesion: 0.25
Nodes (8): DJANGO_SECRET_KEY, env_file, environment, image, ports, shm_size, volumes, postgres_db

### Community 155 - "Development Compose Services"
Cohesion: 0.25
Nodes (8): image, ports, services, mailpit, valkey, command, image, ports

### Community 156 - "Markdown Lint Rules"
Cohesion: 0.25
Nodes (7): config, default, MD013, MD024, globs, ignores, siblings_only

### Community 158 - "Bruno Folder: Sign Up"
Cohesion: 0.29
Nodes (6): info, name, seq, type, request, auth

### Community 159 - "Bruno Folder: Verify Email"
Cohesion: 0.29
Nodes (6): info, name, seq, type, request, auth

### Community 160 - "Bruno Folder: Log In"
Cohesion: 0.29
Nodes (6): info, name, seq, type, request, auth

### Community 161 - "Bruno Folder: Me"
Cohesion: 0.29
Nodes (6): info, name, seq, type, request, auth

### Community 162 - "Bruno Folder: Users"
Cohesion: 0.29
Nodes (6): info, name, seq, type, request, auth

### Community 163 - "Bruno Folder: Sessions"
Cohesion: 0.29
Nodes (6): info, name, seq, type, request, auth

### Community 164 - "Bruno Folder: Change Password"
Cohesion: 0.29
Nodes (6): info, name, seq, type, request, auth

### Community 165 - "Bruno Folder: Log Out"
Cohesion: 0.29
Nodes (6): info, name, seq, type, request, auth

### Community 166 - "Bruno Folder: Reset Password"
Cohesion: 0.29
Nodes (6): info, name, seq, type, request, auth

### Community 169 - "Content Security Policy Tests"
Cohesion: 0.52
Nodes (4): _policy(), test_admin_login_is_served_with_the_policy(), test_admin_pages_need_no_inline_script_and_nonce_their_styles(), test_swagger_init_script_is_a_static_file()

### Community 171 - "Development Celery Beat"
Cohesion: 0.29
Nodes (7): command, env_file, image, init, profiles, volumes, celery_beat

### Community 172 - "Development Django Service"
Cohesion: 0.29
Nodes (7): command, env_file, image, init, ports, volumes, django

### Community 173 - "Production Environment Variables"
Cohesion: 0.57
Nodes (7): environment, environment, environment, DJANGO_SETTINGS_MODULE, POSTGRES_HOST, POSTGRES_PORT, VALKEY_URL

### Community 174 - "Production Smoke Script"
Cohesion: 0.57
Nodes (6): answers(), compose(), finish(), manage(), secret(), smoke-production.sh script

### Community 175 - "Email Rate Limit Tests"
Cohesion: 0.40
Nodes (4): test_hourly_cap_stops_reset_emails_to_one_address(), test_hourly_cap_stops_verification_emails_to_one_address(), test_per_minute_cap_stops_a_burst_of_reset_emails_to_one_address(), test_per_minute_cap_stops_resets_from_one_ip_across_addresses()

### Community 176 - "Closed Request Body Tests"
Cohesion: 0.53
Nodes (3): _open_objects(), _request_body_problems(), test_every_published_request_body_is_closed()

### Community 178 - "Devcontainer Compose File"
Cohesion: 0.33
Nodes (5): command, healthcheck, disable, services, django

### Community 179 - "CI Tool Versions"
Cohesion: 0.33
Nodes (6): GITLEAKS_SHA256, GITLEAKS_VERSION, OASDIFF_SHA256, OASDIFF_VERSION, SKIP, env

### Community 182 - "Bruno Local Environment"
Cohesion: 0.40
Nodes (4): name, variables, name, value

### Community 196 - "Password Change During Rotation Tests"
Cohesion: 0.67
Nodes (3): _me(), test_a_password_change_during_a_rotation_still_ends_other_tokens(), test_an_app_token_outlives_a_rotation_it_was_used_during()

## Ambiguous Edges - Review These
- `account_already_exists_message.txt (Account Already Exists Email Body)` → `Password Reset by Emailed Code`  [AMBIGUOUS]
  templates/account/email/account_already_exists_message.txt · relation: conceptually_related_to

## Knowledge Gaps
- **65 isolated node(s):** `account_already_exists_subject.txt (Subject: Account already exists)`, `email_added_subject.txt (Subject: An email address was added to your account)`, `email_changed_subject.txt (Subject: Your email address was changed)`, `email_deleted_subject.txt (Subject: An email address was removed from your account)`, `password_changed_subject.txt (Subject: Your password was changed)` (+60 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 1325 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **54 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `User` connect `Primary Email Sync & Signup Form` to `Core Middleware & Shared Fixtures`, `Account Recovery & Password Tests`, `Agent Rules & Development Guide`, `Headless Auth & Convention Tests`, `User Model, Services & Admin`, `User Admin Permission Tests`, `OpenAPI Conformance & Client IP`, `User & Email Admin`, `API Instance & Throttles`, `API, Security & Files Guides`, `Users API Views`, `Shared Pytest Fixtures`, `User Deactivation & Session End`, `Sessions & Password Validation`, `API Error Format Tests`, `User Factory & Users API Tests`, `Account Email Tests`, `Security Event Tests`, `Login Helper & Account Journey`, `REST Conventions & Upload Tests`, `User Manager Tests`, `Login & Account Journey Tests`, `Anonymize Command & Session Admin Tests`, `Admin Lockout Tests`, `User Admin Forms`, `User Manager & Queryset`, `Emailed Codes & Session Fixation`, `Hard Delete Command Tests`, `Session List & Sign Out`, `Query Budget Tests`, `CSRF & Credential Tests`, `User Write Service Tests`, `User Row Lock`, `Account Deletion Tests`, `Session Race Tests`, `Signup Race Tests`, `User Anonymization`, `Primary Email Conflict Tests`, `Flows After Erasure Tests`, `Anonymize User Command`, `User Id by Email`, `User Update Service`, `Headless Adapter & Public Id`, `Content Security Policy Tests`, `Hard Delete Command Arguments`, `Weak Password Endpoint Tests`, `Password Change During Rotation Tests`, `Shared Throttle Integration Test`?**
  _High betweenness centrality (0.180) - this node is a cross-community bridge._
- **Are the 140 inferred relationships involving `User` (e.g. with `EmailAddressAdmin` and `UserAdmin`) actually correct?**
  _`User` has 140 INFERRED edges - model-reasoned connections that need verification._
- **What connects `account_already_exists_subject.txt (Subject: Account already exists)`, `email_added_subject.txt (Subject: An email address was added to your account)`, `email_changed_subject.txt (Subject: Your email address was changed)` to the rest of the system?**
  _65 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Valkey Cache Backend & Breaker` be split into smaller, more focused modules?**
  _Cohesion score 0.051582278481012656 - nodes in this community are weakly interconnected._
- **Why does `AGENTS.md (agent rules)` connect `Agent Rules & Development Guide` to `Decisions, CI & Supply Chain`, `Deploy, CI & Supply Chain`, `API, Security & Files Guides`, `Shared Pytest Fixtures`, `Primary Email Sync & Signup Form`, `BaseModel & Model Conventions`, `Threat Model, Email & MFA`, `Background Tasks & Idempotency`, `README & Bruno Overview`, `Architecture & Layer Rules`?**
  _High betweenness centrality (0.095) - this node is a cross-community bridge._
- **Are the 2 inferred relationships involving `verified_user()` (e.g. with `User` and `UserFactory`) actually correct?**
  _`verified_user()` has 2 INFERRED edges - model-reasoned connections that need verification._

### Low-confidence Hints
_AMBIGUOUS edges — the extractor was unsure. Verify before acting on these._

- **What is the exact relationship between `account_already_exists_message.txt (Account Already Exists Email Body)` and `Password Reset by Emailed Code`?**
  _Edge tagged AMBIGUOUS (relation: conceptually_related_to) - confidence is low._