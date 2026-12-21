# Graph Report - Agentic-Django  (2026-12-21)

## Corpus Check
- 360 files · ~132,699 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 13 file(s) not represented in the graph (top: (none) 8, .example 3, .toml 1)

## Summary
- 4352 nodes · 9841 edges · 264 communities (203 shown, 61 thin omitted)
- Extraction: 93% EXTRACTED · 7% INFERRED · 0% AMBIGUOUS · INFERRED: 709 edges (avg confidence: 0.9)
- Token cost: 515,386 input · 0 output

## Community Hubs (Navigation)
- Email Length HTTP Tests
- Session ID & CSRF Tests
- Email Delivery Tests
- Valkey & Local Settings Guards
- Environment Settings Loader
- Production Settings Tests
- Production Settings Guards
- API Throttling Tests
- User Anonymization Service
- User Admin Permission Tests
- Celery Broker Settings
- Logging & Request ID Filter
- Users API View Tests
- Negative Path HTTP Tests
- Database Settings Tests
- User & Email Admin
- Users API Views
- REST Conventions Tests
- Celery Task Logging
- Core Middleware
- Background Task Enqueueing
- API Auth & Error Format
- Valkey Cache Backend Tests
- Docker Compose Tests
- Storable Text Validation
- Repository Check Helpers
- User Deactivation Service
- Shared Test Fixtures
- Validation Error Shape
- Security Event Signals
- Account Journey Tests
- Allauth Route Contract
- Hard Delete & Anonymize Tests
- Password Validation
- Type Checker Scopes Check
- Admin Search & CSP Tests
- Conflict Responses & Schemas
- Sentry Scrubbing Tests
- Security Docs & Threat Model
- Cookbook Recipes Index
- CI Docker Build Steps
- Account Email Templates
- Hard Delete Command & Managers
- Session Lifetime Clock Tests
- API Exception Handlers
- Sentry Event Scrubbing
- CI & Deploy Docs
- Audit Workflow
- Valkey Cache Backend
- Headless Auth Tests
- Valkey Test Fixtures
- Valkey Settings Tests
- Pagination
- JSON Request Parser
- Valkey Integration Tests
- Request ID Middleware
- JSON Error View Tests
- Error Format Mapping Tests
- Dependabot Config
- Architecture & Layers Docs
- Session List Tests
- Health Probe Tests
- Publish Workflow Build
- Security Event Log Tests
- Prod Compose Dependencies
- Audit Log & Append-Only Recipe
- App Configs & On-Delete Check
- Secret Key Rotation Tests
- API Conventions Docs
- Template Maintenance Skill
- User Admin Forms
- Session End Race
- Account Adapter
- Suppressions Check
- Users OpenAPI Tests
- Client IP Resolution
- OpenAPI Conformance Properties
- JSON Error Pages
- Content Negotiation Routing
- JSON Log Formatter
- Schema Tests
- Healthcheck Script Tests
- Setup Python CI Action
- Headless Adapter
- Sessions View
- Bruno Sign Up
- Bruno Verify Email
- Bruno Log In
- Bruno Request Reset
- HSTS Production Guard
- Cache Circuit Breaker Tests
- Session Store
- Allauth Methods Tests
- Outbox & Background Report Recipe
- README Stack Overview
- Session Keep-Alive Clock
- Throttle State Tests
- User Manager Tests
- Admin Lockout Tests
- Email Template Tests
- Query Budget Tests
- Production Imports Check
- Validation Field Mapping
- ApplicationError Tests
- Allauth Method Middleware
- Sentry Tracing Tests
- Prod Postgres Service
- Tasks & Email Docs
- Development Docs
- CI Job Steps
- API Throttling
- Typing Docs
- Bruno Collection Config
- Error Rollback Tests
- Encrypted Fields Recipe
- CI Service Containers
- Layers Check
- Design Decisions
- Next Steps & Nginx
- Argon2 Password Hashing
- API Builder & Renderer
- Production Email Guard
- Prod Valkey Service
- Signup & Session Views
- Allauth URL Views
- Bruno Update Me
- Bruno Update User
- Bruno End Session
- Celery Worker Tests
- Negotiation Property Tests
- Sentry Task Failure Tests
- Email Address Admin Tests
- Test Client Response Helpers
- Database TLS Guard
- Prod Celery Worker Service
- Prod Django Service
- Bruno & Auth Flow Docs
- Type Checker Decisions
- On-Commit Test Helpers
- Operation Media Types
- Debug Settings Filter
- Dev Compose Services
- Prod Compose Build
- Public APIs Check
- User Manager
- Primary Email Conflict Tests
- Signup Race Tests
- Bruno Resend Code
- Bruno Current Session
- Bruno Get Me
- Bruno List Users
- Bruno Get User
- Bruno List Sessions
- Bruno Log Out
- API Contract Middleware
- Celery Worker Process Harness
- Celery Worker Test Tasks
- HTTP Error Code Tests
- Hung Socket Fixtures
- Dev Compose Build
- Request Types Recipe
- CI Workflow Triggers
- Env Reference Check
- OpenAPI Contract Diff
- Session Lifetime Middleware
- Not Acceptable Tests
- Env Example Tests
- Prod Compose Volumes
- Prod Compose Environment
- Prod Compose Logging
- Publish Workflow Triggers
- Publish Signing Steps
- Agent Rules & Kickoff
- API Cookie Auth Typing
- Anonymize User Command
- User Selectors
- Primary Email Sync
- Public ID Converter
- Negotiation Method Handling
- CORS Tests
- Error Codes Through API
- Dev Compose Dependencies
- Dev Compose Environment
- Prod Healthchecks
- Gunicorn Config
- Tests by Area Chart
- Publish Attestations
- Access Denied Event Tests
- Phone Login Tests
- Access Denied Middleware
- CSP Header Tests
- Dev Postgres Service
- CI Job Graph
- CI Postgres Env
- Markdownlint Config
- Nginx Sample Check
- Email Send Failure Logging
- Email Claim Squatting
- Bruno Sign Up Folder
- Bruno Verify Email Folder
- Bruno Log In Folder
- Bruno Me Folder
- Bruno Users Folder
- Bruno Sessions Folder
- Bruno Change Password Folder
- Bruno Log Out Folder
- Bruno Reset Password Folder
- JSON Parser HTTP Tests
- Dev Celery Beat
- Dev Django Service
- Dev Healthcheck
- Prod Volume Binds
- Pre-commit Hooks
- Email Added Notification
- Closed Request Bodies
- Celery Worker Fixtures
- Sentry Nested Secrets Tests
- Dev Celery Worker
- List Index Check
- CI Test Job
- Check Script
- Route Names Check
- View-Only Staff Admin Tests
- Hard Delete Refusal Fixtures
- Bruno Local Environment
- OpenAPI Response Types
- Celery Worker Polling
- Health SSL Redirect Test
- Trusted Proxy Fixtures
- Debug 500 Error Tests
- Zizmor Config
- Field Annotations Check
- Rate Limit Tests
- Signup Timing Tests
- HTTP Test Marker Hook
- Exception Handler Registration
- Error View Stubs
- Ninja Parser Tests
- Devcontainer Compose
- Sentry Secret Property Test
- Migrate Script
- Start Script
- Worker Start Script
- pyproject Project

## God Nodes (most connected - your core abstractions)
1. `User` - 256 edges
2. `Typing` - 163 edges
3. `verified_user()` - 133 edges
4. `UserFactory` - 99 edges
5. `log_in()` - 80 edges
6. `load_production_settings()` - 70 edges
7. `SettingsRefusedError` - 59 edges
8. `load_settings()` - 54 edges
9. `ValkeyCache` - 46 edges
10. `AGENTS.md (agent rules)` - 42 edges

## Surprising Connections (you probably didn't know these)
- `Secret codes are emailed inside the request, not via Celery` --references--> `AccountAdapter`  [INFERRED]
  docs/cookbook/email-through-celery.md → apps/users/adapters.py
- `Domain invariants (email unique case-insensitively, users never deleted, public_id as API identifier)` --conceptually_related_to--> `User`  [INFERRED]
  AGENTS.md → apps/users/models.py
- `User.name free-text field` --references--> `User`  [EXTRACTED]
  docs/data.md → apps/users/models.py
- `Custom user (AbstractBaseUser + PermissionsMixin, email login)` --references--> `User`  [EXTRACTED]
  docs/DECISIONS.md → apps/users/models.py
- `user_update()` --implements--> `User profile endpoints (GET/PATCH /api/v1/users/me/, user list, lookup by public id)`  [INFERRED]
  apps/users/services.py → README.md

## Import Cycles
- None detected.

## Hyperedges (group relationships)
- **Three type checkers, each for what only it checks** — docs_decisions_three_type_checkers, docs_decisions_ty, docs_decisions_mypy_django_stubs, docs_decisions_pyrefly [EXTRACTED 1.00]
- **API contract enforcement (committed OpenAPI, drift check, oasdiff, conformance test)** — docs_decisions_one_api_v1, agents_openapi_regeneration, docs_decisions_oasdiff, _github_oasdiff_levels_request_property_removed, _agents_skills_add_model_endpoint_skill_openapi_conformance_test [INFERRED 0.85]
- **Template kickoff workflow after copying** — docs_next_steps_after_copy_checklist, _agents_skills_personalize_django_template_skill, security, contributing, bruno_readme, agents_domain_invariants [EXTRACTED 1.00]
- **Append-only four-layer defense (ORM queryset, model, admin, DB trigger)** — docs_cookbook_append_only_appendonlyqueryset, docs_cookbook_append_only_appendonlymodel, docs_cookbook_append_only_appendonlyadmin, docs_cookbook_append_only_append_only_trigger [EXTRACTED 1.00]
- **Background report flow: request, enqueue on commit, build, fail, poll** — docs_cookbook_background_report_reports_create, docs_cookbook_background_report_report_request, docs_cookbook_background_report_report_generate, docs_cookbook_background_report_report_build, docs_cookbook_background_report_report_fail, docs_cookbook_background_report_reports_get [EXTRACTED 1.00]
- **Transactional outbox: record in transaction, fast-path deliver, periodic sweep** — docs_cookbook_outbox_order_pay, docs_cookbook_outbox_outbox_add, docs_cookbook_outbox_outboxmessage, docs_cookbook_outbox_outbox_deliver_task, docs_cookbook_outbox_outbox_deliver, docs_cookbook_outbox_outbox_sweep_task, docs_cookbook_outbox_outbox_sweep, docs_cookbook_outbox_celery_beat_schedule [EXTRACTED 1.00]
- **Side effects deferred to transaction.on_commit** — docs_tasks_writing_a_task, docs_files_generated_upload_names, docs_user_deletion_hard_delete, core_tasks_enqueue_on_commit [INFERRED 0.85]
- **Session token protection controls** — docs_auth_threat_model_session_tokens, docs_auth_threat_model_session_fixation, docs_security_session_lifetime, docs_security_session_list, docs_security_reauthentication, docs_auth_threat_model_concurrent_sessions [INFERRED 0.85]
- **Required CI checks gating main** — docs_ci_required_checks, docs_ci_secrets_job, docs_development_check_sh, docs_api_breaking_changes, docs_ci_docker_smoke, docs_ci_audit [EXTRACTED 1.00]
- **Security notification emails built on base_notification** — templates_account_email_base_notification, templates_account_email_email_added_message, templates_account_email_email_changed_message, templates_account_email_email_deleted_message, templates_account_email_password_changed_message, templates_account_email_password_reset_message, templates_account_email_base_notification_security_change_notification [EXTRACTED 1.00]
- **Enumeration-safe account state emails (unknown account / account already exists)** — templates_account_email_unknown_account_message, templates_account_email_unknown_account_subject, templates_account_email_account_already_exists_message, templates_account_email_account_already_exists_subject, templates_account_email_unknown_account_message_account_enumeration_prevention [INFERRED 0.85]
- **In-app one-time code flows (email verification and password reset)** — templates_account_email_email_confirmation_message, templates_account_email_email_confirmation_signup_message, templates_account_email_email_confirmation_subject, templates_account_email_password_reset_code_message, templates_account_email_password_reset_code_subject, templates_account_email_email_confirmation_message_in_app_verification_code, templates_account_email_password_reset_code_message_password_reset_by_code [INFERRED 0.85]
- **Test suite partitioned into seven protection areas (1,125 tests)** — docs_assets_tests_by_area_production_configuration_guards, docs_assets_tests_by_area_infrastructure, docs_assets_tests_by_area_api_contract, docs_assets_tests_by_area_accounts_sessions, docs_assets_tests_by_area_security, docs_assets_tests_by_area_admin, docs_assets_tests_by_area_dev_tooling [EXTRACTED 1.00]

## Communities (264 total, 61 thin omitted)

### Community 0 - "Email Length HTTP Tests"
Cohesion: 0.05
Nodes (13): _address(), test_adding_an_address_longer_than_smtp_delivers_is_refused(), test_signup_keeps_the_longest_address_whole(), test_signup_refuses_an_address_longer_than_smtp_delivers(), _logged_in(), test_adding_an_email_right_after_login_needs_reauthentication(), test_promoting_an_email_needs_reauthentication(), test_the_password_unlocks_email_changes() (+5 more)

### Community 1 - "Session ID & CSRF Tests"
Cohesion: 0.07
Nodes (50): test_an_address_another_account_verified_stays_with_that_account(), _row(), _signed_in(), test_a_search_finds_the_sessions(), test_a_session_is_not_added_or_changed_in_the_admin(), test_deleting_a_session_ends_it(), test_deleting_selected_sessions_ends_them(), test_only_a_superuser_ends_a_session_here() (+42 more)

### Community 2 - "Email Delivery Tests"
Cohesion: 0.05
Nodes (32): _pending(), _signup(), smtp_down(), test_a_certificate_the_system_does_not_trust_does_not_fail_the_request(), test_an_smtp_failure_log_leaves_out_the_recipient(), test_password_reset_survives_an_smtp_failure(), test_production_account_emails_carry_the_operators_subject_prefix(), test_production_reads_the_mailer_timeout_from_env() (+24 more)

### Community 3 - "Valkey & Local Settings Guards"
Cohesion: 0.05
Nodes (52): assert_local_targets(), assert_production_celery(), SettingsRefusedError, test_a_private_address_is_not_local(), test_a_remote_broker_url_is_refused(), test_a_remote_database_from_the_env_file_is_refused(), test_a_remote_database_host_is_refused(), test_a_remote_valkey_host_is_refused() (+44 more)

### Community 4 - "Environment Settings Loader"
Cohesion: 0.07
Nodes (29): BaseEnv, empty_as_none(), EnvironmentVariables, LocalEnv, ProductionEnv, read_env(), required(), _secrets_dir() (+21 more)

### Community 5 - "Production Settings Tests"
Cohesion: 0.06
Nodes (45): hosts_in_value(), normalize_host(), load_production_settings(), load_settings_in_a_new_process(), _request_handlers(), test_admins_from_env_get_error_emails(), test_no_error_emails_without_admins(), test_production_error_emails_use_the_fail_silent_mailer() (+37 more)

### Community 6 - "Production Settings Guards"
Cohesion: 0.07
Nodes (24): _allowed_host_problems(), assert_production_argon2(), assert_production_email(), assert_production_hosts(), assert_production_secrets(), assert_production_valkey(), contains_placeholder(), _is_local_host() (+16 more)

### Community 7 - "API Throttling Tests"
Cohesion: 0.07
Nodes (23): assert_throttle_rates(), client_get(), _explicit_rate_client(), _guard_accepts(), _ninja_parses_a_positive_rate(), _open_api(), _rates(), _refused_after() (+15 more)

### Community 8 - "User Anonymization Service"
Cohesion: 0.08
Nodes (22): email_release_unverified_claims(), user_anonymize(), UserFactory, Meta, test_anonymize_erases_personal_data_and_keeps_the_row(), test_anonymize_removes_addresses_and_authenticators(), test_anonymize_rolls_back_when_full_clean_fails(), test_anonymize_scrubs_the_admin_history() (+14 more)

### Community 9 - "User Admin Permission Tests"
Cohesion: 0.10
Nodes (8): _AdminWithReadOnlyLastLogin, _change_data(), _messages(), _staff_with_change_user(), TestAdminActiveFlag, TestStaffWithoutSuperuser, TestUserAdmin, TestUserDeactivationInAdmin

### Community 10 - "Celery Broker Settings"
Cohesion: 0.07
Nodes (23): build_broker_url(), build_headless_frontend_urls(), check_task_time_limits(), LoggerConfig, LoggingConfig, MailerOptions, Storage, _broker_url() (+15 more)

### Community 11 - "Logging & Request ID Filter"
Cohesion: 0.10
Nodes (26): RequestIdFilter, _access_atoms(), _access_record(), _boom(), _Collect, _configure_gunicorn(), _gunicorn_conf(), _record() (+18 more)

### Community 12 - "Users API View Tests"
Cohesion: 0.10
Nodes (12): _UserService, User, Meta, user_update(), test_a_nul_character_in_name_is_a_field_error(), test_a_patch_without_a_field_is_a_400_and_changes_nothing(), TestUsersAPI, tracked_user_update() (+4 more)

### Community 13 - "Negative Path HTTP Tests"
Cohesion: 0.11
Nodes (26): _hung_valkey(), _password_login(), test_a_broken_email_template_is_not_swallowed(), test_a_deactivated_account_answers_its_password_like_a_wrong_one(), test_a_deactivated_accounts_password_counts_as_a_failed_login(), test_a_session_cookie_with_a_nul_is_no_session(), test_a_token_django_could_not_have_made_is_401(), test_an_empty_session_token_is_401_with_authenticate_header() (+18 more)

### Community 14 - "Database Settings Tests"
Cohesion: 0.09
Nodes (26): build_postgres_options(), test_a_malformed_rate_in_the_environment_refuses_to_start(), _child_env(), _environment(), _fresh_settings_modules(), load_settings(), test_a_database_url_password_is_percent_decoded(), test_an_empty_database_url_is_unset() (+18 more)

### Community 15 - "User & Email Admin"
Cohesion: 0.10
Nodes (5): EmailAddressAdmin, _is_superuser(), _UserAction, UserAdmin, UserSessionAdmin

### Community 16 - "Users API Views"
Cohesion: 0.09
Nodes (19): users_get(), users_list(), users_me_get(), users_me_update(), users_update(), UserUpdateIn, user_list(), user_visible() (+11 more)

### Community 17 - "REST Conventions Tests"
Cohesion: 0.08
Nodes (18): token_for(), _cached(), test_an_api_view_that_sets_its_own_cache_control_keeps_it(), test_api_path_without_trailing_slash_is_404_not_a_redirect(), test_api_responses_are_not_cacheable_by_default(), test_api_root_is_not_routed(), test_error_answers_of_the_api_and_allauth_are_not_cacheable(), test_no_store_is_only_for_the_api() (+10 more)

### Community 18 - "Celery Task Logging"
Cohesion: 0.07
Nodes (13): bind_log_context(), clear_log_context(), bind_task(), unbind_task(), _log_context(), _record(), _sentry_tags(), test_a_json_line_written_inside_a_task_names_the_task() (+5 more)

### Community 19 - "Core Middleware"
Cohesion: 0.08
Nodes (8): probe(), ApiCommonMiddleware, ApiJsonErrorMiddleware, ApiNoStoreMiddleware, HealthCheckMiddleware, _plain_text(), _readiness_failure(), tag_error_reports()

### Community 20 - "Background Task Enqueueing"
Cohesion: 0.10
Nodes (15): enqueue_on_commit(), ping(), PublishableTask, apply_async(), _enqueue_errors(), _fail(), real_broker(), _RollbackError (+7 more)

### Community 22 - "Valkey Cache Backend Tests"
Cohesion: 0.10
Nodes (16): OutageLog, closed_port_backend(), outage_session_token(), dead(), _silent_outage_log(), test_a_failed_server_does_not_stop_calls_to_another(), test_a_key_without_timeout_gets_max_ttl(), test_a_logout_that_fails_during_an_outage_changes_nothing() (+8 more)

### Community 23 - "Docker Compose Tests"
Cohesion: 0.13
Nodes (28): _command(), development(), _load(), production(), _run_valkey_command(), test_beat_is_optional(), test_devcontainer_copies_missing_env_files_and_keeps_existing_ones(), test_development_overrides_point_at_compose_services() (+20 more)

### Community 24 - "Storable Text Validation"
Cohesion: 0.09
Nodes (20): InputSchema, storable_text(), _CodeIn, _Child, _client(), _errors(), _nest_dict(), _nest_list() (+12 more)

### Community 25 - "Repository Check Helpers"
Cohesion: 0.12
Nodes (14): problems(), _unpinned(), _workflow_files(), _is_cache_clear(), problems(), _receiver_name(), read_text(), source_files() (+6 more)

### Community 26 - "User Deactivation Service"
Cohesion: 0.14
Nodes (16): _delete_sessions(), sessions_end(), user_deactivate(), user_reactivate(), _session_for(), _signed_in(), test_deactivate_deletes_the_cached_session_so_reactivation_cannot_revive_it(), test_deactivate_keeps_other_users_sessions() (+8 more)

### Community 27 - "Shared Test Fixtures"
Cohesion: 0.10
Nodes (12): assert_constant_queries(), _clear_cache(), clear_caches(), _fresh_valkey_breakers(), _media_storage(), no_email_rate_limits(), security_events(), throttled_api() (+4 more)

### Community 28 - "Validation Error Shape"
Cohesion: 0.11
Nodes (15): _client(), _error(), _fields(), _post(), _raised(), test_a_body_that_is_not_an_object_is_a_non_field_error(), test_a_field_error_keeps_pydantic_s_type(), test_a_leaf_and_a_nested_error_on_the_same_key_keep_both() (+7 more)

### Community 29 - "Security Event Signals"
Cohesion: 0.22
Nodes (19): connect_receivers(), log_security_event(), _on_access_denied(), _on_admin_locked_out(), _on_authentication_step(), _on_email_added(), _on_email_changed(), _on_email_confirmed() (+11 more)

### Community 30 - "Account Journey Tests"
Cohesion: 0.11
Nodes (19): test_a_logged_in_user_changes_the_password_and_logs_in_with_the_new_one(), test_a_password_change_ends_the_sessions_of_the_old_password(), test_a_user_adds_an_email_verifies_it_makes_it_primary_and_logs_in_with_it(), test_logging_out_ends_only_that_session(), test_sign_up_verify_log_in_edit_the_profile_and_log_out(), test_the_password_change_needs_the_current_password(), test_a_reset_ends_every_session_of_the_account(), _reset() (+11 more)

### Community 31 - "Allauth Route Contract"
Cohesion: 0.13
Nodes (12): test_allauth_path_with_a_trailing_slash_is_json_404_not_a_redirect(), test_login_lockout_is_400_too_many_login_attempts_without_retry_after(), test_no_allauth_route_answers_500_to_an_anonymous_request(), test_api_routes_do_not_capture_integer_pk(), test_allow_goes_on_the_405_and_options_only(), test_every_api_route_answers_its_own_json_405(), test_head_is_served_by_the_get_operation(), test_options_lists_the_methods_with_no_body_for_anyone() (+4 more)

### Community 32 - "Hard Delete & Anonymize Tests"
Cohesion: 0.14
Nodes (16): _run(), test_a_wrong_confirmation_changes_nothing(), test_an_unknown_public_id_is_refused(), test_noinput_with_the_email_erases_the_person_and_keeps_the_row(), test_the_interactive_prompt_takes_the_email(), _run(), test_a_malformed_public_id_is_refused(), test_an_unknown_public_id_is_an_error() (+8 more)

### Community 33 - "Password Validation"
Cohesion: 0.11
Nodes (12): ContextWordsValidator, _fold(), MaximumLengthValidator, test_a_password_with_a_context_word_is_refused(), test_the_words_come_from_the_setting_by_default(), test_words_shorter_than_four_characters_are_ignored(), _password(), test_256_characters_are_accepted() (+4 more)

### Community 34 - "Type Checker Scopes Check"
Cohesion: 0.15
Nodes (19): _normalize(), _production_closure(), _read_toml(), _root_package(), excluded_files(), _lint(), read(), strings() (+11 more)

### Community 35 - "Admin Search & CSP Tests"
Cohesion: 0.09
Nodes (9): is_outside_admin(), test_registered_routes_lookup_by_public_id(), _directive(), test_swagger_ui_is_self_hosted_without_inline_script(), test_is_outside_admin_when_the_admin_is_not_routed(), _plan(), _searchable_models(), test_an_admin_search_uses_an_index() (+1 more)

### Community 36 - "Conflict Responses & Schemas"
Cohesion: 0.12
Nodes (12): _one_of(), response_docs(), BaseSchema, ErrorSchema, ValidationErrorSchema, _api_and_client(), create(), _CodeOut (+4 more)

### Community 37 - "Sentry Scrubbing Tests"
Cohesion: 0.15
Nodes (23): _event(), _scrubbed(), _scrubbed_span(), _task_event(), _task_frame(), test_a_key_that_is_not_text_names_no_secret_and_keeps_its_value_scrubbed(), test_a_scrubbed_task_event_holds_no_secret_anywhere(), test_scrub_event_drops_cookies_and_tolerates_events_without_them() (+15 more)

### Community 38 - "Security Docs & Threat Model"
Cohesion: 0.11
Nodes (3): Optional authentication features, Authentication threat model, Security

### Community 39 - "Cookbook Recipes Index"
Cohesion: 0.11
Nodes (21): Append-only tables recipe, Admin audit log recipe, django.contrib.admin LogEntry, Recipe: a report built in the background, Recipe: the base for domain models, Encrypting sensitive fields recipe, AES-256-GCM field encryption, django-fernet-encrypted-fields (Option B) (+13 more)

### Community 40 - "CI Docker Build Steps"
Cohesion: 0.07
Nodes (28): with, build-args, cache, cache-from, cache-to, context, exit-code, fetch-depth (+20 more)

### Community 41 - "Account Email Templates"
Cohesion: 0.10
Nodes (23): account_already_exists_message.txt (Account Already Exists Email Body), account_already_exists_subject.txt (Subject: Account already exists), base_message.txt (Base Email Message Layout), frontend_url (Frontend App Link in Emails), Email Signature Block (-- delimiter, email_signature_name, frontend_url), base_notification.txt (Base Security Notification Email), email_added_message.txt (Email Added Notification Body), email_added_subject.txt (Subject: An email address was added to your account) (+15 more)

### Community 42 - "Hard Delete Command & Managers"
Cohesion: 0.10
Nodes (7): Command, Options, _rehearse(), _without_sessions(), UserQuerySet, anonymized_email(), user_scrub_admin_history()

### Community 43 - "Session Lifetime Clock Tests"
Cohesion: 0.18
Nodes (18): test_hourly_cap_stops_reset_emails_to_one_address(), test_hourly_cap_stops_verification_emails_to_one_address(), test_the_code_is_refused_after_ten_minutes(), test_the_code_signs_the_account_in_until_ten_minutes(), _verify_after(), Clock, clock(), _me() (+10 more)

### Community 45 - "Sentry Event Scrubbing"
Cohesion: 0.15
Nodes (14): _as_dict(), _as_items(), _as_pairs(), init_sentry(), _is_dict(), _is_sequence(), _names_a_secret(), _scrub_attributes() (+6 more)

### Community 46 - "CI & Deploy Docs"
Cohesion: 0.12
Nodes (12): CI, pip-audit dependency audit, ci.yml workflow jobs, Dependabot updates, gitleaks secrets job, Deploy, Gunicorn configuration, PgBouncer transaction pooling (+4 more)

### Community 47 - "Audit Workflow"
Cohesion: 0.07
Nodes (26): runs-on, steps, timeout-minutes, concurrency, cancel-in-progress, group, jobs, audit (+18 more)

### Community 48 - "Valkey Cache Backend"
Cohesion: 0.14
Nodes (10): ValkeyCache, test_an_outage_is_logged_once_per_interval(), test_counters_find_no_key(), test_deletes_raise_while_valkey_is_down(), test_no_call_reaches_a_server_that_just_failed(), test_ping_never_fails_open(), test_rate_limit_bookkeeping_deletes_fail_open(), test_reads_fail_open_as_on_an_empty_cache() (+2 more)

### Community 49 - "Headless Auth Tests"
Cohesion: 0.16
Nodes (21): _has_pending_flow(), _pending_verify_email(), test_a_wrong_reset_code_answers_alike_for_a_known_and_an_unknown_address(), test_admin_preflight_has_no_cors(), test_allauth_preflight_allows_configured_origin(), test_allauth_preflight_rejects_unknown_origin(), test_duplicate_email_signup_prevents_enumeration_and_sends_reset_link(), test_html_login_and_signup_are_gone() (+13 more)

### Community 50 - "Valkey Test Fixtures"
Cohesion: 0.12
Nodes (10): build_valkey_cache(), cache_config(), __new__(), run_prefix(), second_worker(), build(), _server_config(), server_url() (+2 more)

### Community 51 - "Valkey Settings Tests"
Cohesion: 0.12
Nodes (19): positive_seconds(), valkey_url(), _cache(), _default_cache(), _key_prefix(), test_a_url_with_credentials_stops_the_settings_import(), test_an_empty_cache_key_prefix_falls_back_to_the_default(), test_build_valkey_cache_keeps_the_password_out_of_the_location() (+11 more)

### Community 52 - "Pagination"
Cohesion: 0.13
Nodes (8): PageNumberIn, PageNumberPagination, create_users(), EmailOut, list_page(), page_number_api(), test_a_bare_paginate_uses_the_capped_page_number_pagination(), test_page_size_is_20_by_default_and_at_most_100()

### Community 53 - "JSON Request Parser"
Cohesion: 0.11
Nodes (8): _finite_float(), JSONParser, _reject_constant(), _parse(), test_json_parser_lets_request_data_too_big_through(), test_the_parser_reads_every_finite_json_body_as_written(), test_the_parser_refuses_a_non_finite_number_at_any_depth(), test_the_renderer_refuses_a_non_finite_number_at_any_depth()

### Community 54 - "Valkey Integration Tests"
Cohesion: 0.18
Nodes (15): _close_to(), test_a_write_without_timeout_reaches_the_server_with_a_ttl(), test_add_is_atomic_and_incr_keeps_the_ttl(), test_every_key_the_application_writes_has_a_ttl(), test_has_key_and_get_many_forward_the_key(), test_readiness_is_503_quickly_when_the_port_is_closed(), test_readiness_is_503_when_the_valkey_user_cannot_write(), test_readiness_is_503_when_valkey_refuses_the_credentials() (+7 more)

### Community 55 - "Request ID Middleware"
Cohesion: 0.12
Nodes (10): RequestIdMiddleware, _Capture, _run(), view(), test_an_event_sent_during_the_request_carries_its_id(), test_generates_an_id_when_missing(), test_keeps_a_valid_incoming_id(), test_replaces_an_invalid_incoming_id() (+2 more)

### Community 56 - "JSON Error View Tests"
Cohesion: 0.19
Nodes (14): _assert_json_error(), test_a_body_allauth_cannot_decode_is_the_json_bad_request(), test_debug_html_errors_on_the_api_become_json(), test_debug_json_errors_do_not_depend_on_the_urlconf_handlers(), test_debug_json_errors_keep_the_cors_and_frame_headers(), test_debug_middleware_leaves_a_json_error_alone(), test_debug_technical_404_outside_the_api_stays_html(), test_debug_unknown_api_routes_are_json_404() (+6 more)

### Community 57 - "Error Format Mapping Tests"
Cohesion: 0.11
Nodes (13): _client(), test_an_application_error_defaults_to_409_and_includes_extra(), raises(), test_application_error_maps_to_its_status_and_code(), raises(), test_django_dict_validation_error_maps_to_400_json(), test_django_permission_denied_keeps_its_message(), test_django_permission_denied_maps_to_permission_denied() (+5 more)

### Community 58 - "Dependabot Config"
Cohesion: 0.08
Nodes (23): default-days, patterns, patterns, patterns, docker-compose, docker-python, github-actions, python (+15 more)

### Community 59 - "Architecture & Layers Docs"
Cohesion: 0.16
Nodes (4): Only English Code rule, add-model-endpoint skill, AGENTS.md (agent rules), HackSoft Django Styleguide

### Community 60 - "Session List Tests"
Cohesion: 0.15
Nodes (12): Migration, Migration, user_sign_out(), _admin_client(), _recorded(), _staff(), test_a_cookie_session_is_recorded_for_its_own_user_not_a_token_sent_with_it(), test_a_recorded_cookie_session_costs_no_query_afterwards() (+4 more)

### Community 61 - "Health Probe Tests"
Cohesion: 0.17
Nodes (13): test_head_answers_each_probe_as_get_does_without_the_body(), test_health_cache_unavailable(), test_health_database_unavailable(), fail_cursor(), test_health_ignores_disallowed_host(), test_health_is_strict_while_the_cache_fails_open(), test_health_ok(), test_health_rejects_non_get_as_plain_text() (+5 more)

### Community 62 - "Publish Workflow Build"
Cohesion: 0.09
Nodes (23): with, build-args, cache, context, cosign-release, create-storage-record, exit-code, file (+15 more)

### Community 63 - "Security Event Log Tests"
Cohesion: 0.23
Nodes (17): _security(), test_a_change_refused_for_another_reason_is_not_a_wrong_current_password(), test_a_failed_login_for_an_unknown_address_names_no_account(), test_a_failed_login_names_the_account_and_nothing_a_client_sent(), test_a_login_and_a_logout_are_logged(), test_a_password_change_is_logged(), test_a_password_reset_is_logged(), test_a_password_set_is_logged() (+9 more)

### Community 64 - "Prod Compose Dependencies"
Cohesion: 0.10
Nodes (22): cap_drop, command, depends_on, env_file, image, init, mem_limit, pids_limit (+14 more)

### Community 65 - "Audit Log & Append-Only Recipe"
Cohesion: 0.13
Nodes (18): append_only_trigger() migration helper, AppendOnlyAdmin, AppendOnlyError (409 append_only), AppendOnlyManager, AppendOnlyModel, AppendOnlyQuerySet, Actor (dataclass), AdminAuditLog (+10 more)

### Community 66 - "App Configs & On-Delete Check"
Cohesion: 0.11
Nodes (3): UsersConfig, CoreConfig, main()

### Community 67 - "Secret Key Rotation Tests"
Cohesion: 0.13
Nodes (11): test_totp_and_recovery_code_routes_are_not_mounted(), test_a_staff_token_opens_the_docs_next_to_another_users_session(), test_a_superuser_without_staff_opens_the_docs(), test_the_published_name_example_is_accepted_and_stored(), session_token(), UserFields, test_a_repeated_parameter_is_validated_by_its_last_value(), test_a_repeated_parameter_takes_its_last_value() (+3 more)

### Community 68 - "API Conventions Docs"
Cohesion: 0.13
Nodes (4): API conventions, Error codes registry, File uploads, S3-compatible storage (optional)

### Community 69 - "Template Maintenance Skill"
Cohesion: 0.15
Nodes (6): maintain-django-template skill, Dependabot (weekly update proposals), oasdiff-levels.txt (oasdiff severity overrides), oasdiff (OpenAPI breaking-change detector), GitHub Actions CI (secrets scan, lint, API contract, tests, image smoke test, audit), uv (install and lock)

### Community 70 - "User Admin Forms"
Cohesion: 0.16
Nodes (9): _clean_unique_email(), UserAdminChangeForm, Meta, UserAdminCreationForm, Meta, _creation_form(), _email_error_codes(), TestUserAdminChangeForm (+1 more)

### Community 71 - "Session End Race"
Cohesion: 0.15
Nodes (8): connect_receivers(), _on_login(), _end_from_the_session_list(), _request_me(), test_a_copy_cached_after_the_commit_from_a_read_before_it_is_dropped(), test_a_request_before_the_commit_cannot_bring_an_ended_session_back(), race(), _two_sessions()

### Community 73 - "Suppressions Check"
Cohesion: 0.16
Nodes (11): test_the_image_build_env_passes_the_production_guards(), counts(), _covers(), explicit_any(), _ignores(), _is_production(), per_file_ignores(), problems() (+3 more)

### Community 74 - "Users OpenAPI Tests"
Cohesion: 0.20
Nodes (17): _codes(), _schema(), test_cookie_auth_documents_both_cookie_names(), test_list_page_parameter_is_integer(), test_me_documents_401_but_not_404_or_400(), test_patch_body_is_published_with_additional_properties_false(), test_path_parameter_is_id_with_uuid_format(), test_request_bodies_are_json_except_file_uploads() (+9 more)

### Community 75 - "Client IP Resolution"
Cohesion: 0.16
Nodes (9): get_client_ip(), test_a_throttle_taken_straight_from_ninja_finds_the_same_client(), _forwarded_chains(), _request(), test_a_header_without_an_address_falls_back_to_remote_addr(), test_axes_uses_the_shared_client_ip_rule(), test_outside_production_a_forwarded_header_does_not_count(), test_what_the_client_writes_before_the_trusted_hops_does_not_count() (+1 more)

### Community 76 - "OpenAPI Conformance Properties"
Cohesion: 0.11
Nodes (3): api_schema(), caller_token(), test_every_operation_matches_the_contract()

### Community 77 - "JSON Error Pages"
Cohesion: 0.20
Nodes (10): staff_docs_required(), wrapped(), bad_request(), json_error(), page_not_found(), permission_denied(), server_error(), validation_error_body() (+2 more)

### Community 78 - "Content Negotiation Routing"
Cohesion: 0.16
Nodes (9): _covers(), _is_acceptable(), _is_zero_weight(), _openapi_schema(), _Operations, _operations_by_route(), _precedence(), _refuses_only_its_variant() (+1 more)

### Community 79 - "JSON Log Formatter"
Cohesion: 0.17
Nodes (7): AccessJsonFormatter, JsonFormatter, _unescape(), test_json_formatter_includes_the_traceback(), _record(), test_json_log_lines_carry_the_release(), test_release_comes_from_the_environment()

### Community 80 - "Schema Tests"
Cohesion: 0.19
Nodes (9): test_the_docs_page_carries_the_csrf_token_of_the_staff_session(), test_the_docs_page_refuses_an_accept_it_cannot_produce(), test_the_route_allows_get_head_and_options_only(), test_the_route_is_staff_only_by_session(), test_the_route_is_staff_only_by_x_session_token(), test_the_schema_is_the_committed_contract_as_json(), test_the_schema_refuses_an_accept_it_cannot_produce(), _documented_dump() (+1 more)

### Community 81 - "Healthcheck Script Tests"
Cohesion: 0.22
Nodes (7): _django(), healthcheck(), _probe(), _probe_stderr(), test_a_hung_server_is_unhealthy_after_the_timeout(), test_nothing_listening_is_unhealthy(), test_only_the_readiness_ok_is_healthy()

### Community 82 - "Setup Python CI Action"
Cohesion: 0.11
Nodes (18): description, inputs, install-dependencies, default, description, name, runs, steps (+10 more)

### Community 83 - "Headless Adapter"
Cohesion: 0.15
Nodes (3): HeadlessAdapter, HeadlessUser, test_the_headless_user_id_is_none_until_the_user_is_saved()

### Community 84 - "Sessions View"
Cohesion: 0.19
Nodes (3): _live_sessions(), SessionsView, _violated_constraint()

### Community 85 - "Bruno Sign Up"
Cohesion: 0.11
Nodes (17): data, type, http, auth, body, method, url, info (+9 more)

### Community 86 - "Bruno Verify Email"
Cohesion: 0.11
Nodes (17): data, type, http, auth, body, method, url, info (+9 more)

### Community 87 - "Bruno Log In"
Cohesion: 0.11
Nodes (17): data, type, http, auth, body, method, url, info (+9 more)

### Community 88 - "Bruno Request Reset"
Cohesion: 0.11
Nodes (17): data, type, http, auth, body, method, url, info (+9 more)

### Community 89 - "HSTS Production Guard"
Cohesion: 0.16
Nodes (14): assert_production_hsts(), silenced_hsts_system_checks(), _check_deploy(), test_both_flags_on_silences_nothing(), test_check_deploy_passes_in_ci_like_env(), test_check_deploy_passes_with_default_hsts(), test_check_deploy_passes_with_one_year_and_flags_off(), test_defaults_silence_both_flag_checks() (+6 more)

### Community 90 - "Cache Circuit Breaker Tests"
Cohesion: 0.18
Nodes (8): Breaker, breaker_for(), _Server, test_a_retry_that_fails_waits_again(), test_after_a_failure_calls_fail_at_once_until_one_retries(), test_an_error_valkey_answered_with_is_not_an_outage(), test_once_valkey_answers_again_calls_run_side_by_side(), test_only_one_call_retries_while_the_others_fail_at_once()

### Community 91 - "Session Store"
Cohesion: 0.18
Nodes (5): _is_well_formed(), SessionStore, test_a_cached_session_opens_without_the_database(), test_a_key_as_long_as_the_session_column_still_opens_its_session(), test_a_session_whose_cached_copy_cannot_be_deleted_keeps_its_row()

### Community 92 - "Allauth Methods Tests"
Cohesion: 0.17
Nodes (10): _function_view(), _login(), _session(), test_a_function_view_under_allauth_keeps_its_own_method_checks(), test_a_login_with_another_method_is_405_whatever_the_password(), test_a_login_with_another_method_is_no_failed_login(), test_a_phone_method_allauth_does_not_handle_is_405(), test_head_answers_as_the_get() (+2 more)

### Community 93 - "Outbox & Background Report Recipe"
Cohesion: 0.14
Nodes (14): report_build(), report_fail(), report_generate task (reports.generate), report_request(), ReportRun, TRANSIENT_ERRORS, send_rendered_email task (users.send_rendered_email), CELERY_BEAT_SCHEDULE orders-outbox-sweep (every 60s) (+6 more)

### Community 94 - "README Stack Overview"
Cohesion: 0.18
Nodes (6): README.md: Agentic Django, Celery (worker, only task core.ping), Django Ninja (OpenAPI 3.1 JSON API), PostgreSQL, Structured logs with X-Request-ID, Valkey (cache, cached_db sessions, throttle state, Celery broker)

### Community 95 - "Session Keep-Alive Clock"
Cohesion: 0.18
Nodes (5): keep_alive(), LifetimeSessionTokenStrategy, rekey_password_hash(), start_clock(), start_clock_on_login()

### Community 96 - "Throttle State Tests"
Cohesion: 0.21
Nodes (7): AnonThrottle, test_a_request_checked_by_two_throttles_keeps_each_ones_state(), test_concurrent_threads_keep_their_own_state(), test_interleaved_async_checks_keep_their_own_state(), run(), _throttle_with_one_limited_client(), _waited_for_the_limited_client()

### Community 97 - "User Manager Tests"
Cohesion: 0.13
Nodes (4): _fullwidth(), test_createsuperuser_command(), TestEmailNormalizedOnEveryWrite, TestUserManager

### Community 98 - "Admin Lockout Tests"
Cohesion: 0.32
Nodes (12): _admin_login(), _fail_admin_logins(), _logged_in(), staff(), _staff(), test_a_lockout_holds_one_username_from_one_ip_only(), test_admin_lockout_does_not_block_headless_login(), test_admin_login_locks_after_failure_limit() (+4 more)

### Community 99 - "Email Template Tests"
Cohesion: 0.28
Nodes (12): _assert_headless_body(), _signup(), _signup_and_verify(), _subject(), test_add_email_uses_distinct_copy_not_the_signup_wording(), test_already_exists_email_uses_the_project_copy(), test_custom_host_does_not_appear_in_enumeration_or_code_emails(), test_password_reset_of_a_known_address_uses_the_project_code_subject() (+4 more)

### Community 100 - "Query Budget Tests"
Cohesion: 0.23
Nodes (10): budget_user(), test_admin_change_view_query_count_does_not_grow_with_users(), test_admin_changelist_query_count_does_not_grow_with_users(), test_detail_budget(), test_list_budget(), test_list_query_count_does_not_grow_with_other_users(), test_login_budget(), test_me_budget() (+2 more)

### Community 101 - "Production Imports Check"
Cohesion: 0.20
Nodes (8): _app_modules(), _dotted_path_imports(), _imports_by_path(), _load_time_imports(), _missing_from_production(), problems(), _production_settings(), _strings()

### Community 102 - "Validation Field Mapping"
Cohesion: 0.21
Nodes (12): _add(), _branch(), _code_and_detail(), _django_validation_fields(), _error_path(), _field_item(), FieldError, FieldTree (+4 more)

### Community 103 - "ApplicationError Tests"
Cohesion: 0.18
Nodes (10): application_error_body(), error_body(), ErrorBody, protected_error_body(), ApplicationError, test_a_business_rule_never_answers_400(), test_an_error_body_is_code_and_detail(), test_application_error_keeps_its_message_and_defaults_to_409() (+2 more)

### Community 104 - "Allauth Method Middleware"
Cohesion: 0.20
Nodes (3): AllauthMethodMiddleware, allowed_methods(), _view_class()

### Community 105 - "Sentry Tracing Tests"
Cohesion: 0.17
Nodes (11): run_python(), test_production_mounts_the_schema_but_no_swagger_page(), test_the_test_settings_mount_both(), test_a_beat_schedule_opens_no_sentry_cron_monitor(), test_a_failed_request_sends_sentry_neither_who_nor_where_the_client_is(), test_a_traced_cache_read_sends_sentry_no_cache_key(), test_a_traced_span_sends_no_secret_to_sentry(), test_an_event_after_a_query_sends_sentry_no_query_parameter() (+3 more)

### Community 106 - "Prod Postgres Service"
Cohesion: 0.12
Nodes (17): POSTGRES_DB, POSTGRES_PASSWORD, POSTGRES_USER, cap_drop, command, environment, image, mem_limit (+9 more)

### Community 107 - "Tasks & Email Docs"
Cohesion: 0.18
Nodes (6): Sending email through Celery recipe, Work that must not be lost (outbox) recipe, Email, django-anymail HTTPS API fallback, MAILERS SMTP configuration, Background tasks

### Community 108 - "Development Docs"
Cohesion: 0.13
Nodes (6): Development, Docker development setup, Pre-commit hooks, Development without Docker, Settings, Settings module defaults per entry point

### Community 109 - "CI Job Steps"
Cohesion: 0.18
Nodes (17): steps, steps, GITLEAKS_SHA256, GITLEAKS_VERSION, OASDIFF_SHA256, OASDIFF_VERSION, SKIP, VALKEY_CONTAINER (+9 more)

### Community 110 - "API Throttling"
Cohesion: 0.19
Nodes (4): IdentMixin, PerRequestStateMixin, ScopedThrottle, UserThrottle

### Community 111 - "Typing Docs"
Cohesion: 0.13
Nodes (7): UserOut, _is_collection(), _is_mapping(), test_an_output_schema_reads_a_model_that_has_more_attributes(), mypy with django-stubs plugin, pyrefly type checker, ty type checker

### Community 112 - "Bruno Collection Config"
Cohesion: 0.12
Nodes (15): key, placement, type, value, ignore, presets, bundled, extensions (+7 more)

### Community 113 - "Error Rollback Tests"
Cohesion: 0.13
Nodes (8): make_api(), _client(), write_then_fail(), _post_inside_a_request_transaction(), test_a_handled_error_rolls_back_with_atomic_requests(), test_a_bad_dict_key_and_value_is_a_400_through_ninja(), test_two_workers_share_one_throttle_counter(), __init__()

### Community 114 - "Encrypted Fields Recipe"
Cohesion: 0.17
Nodes (14): Customer, customer_create(), customer_get_by_tax_id(), decrypt_str(), DJANGO_FIELD_ENCRYPTION_KEYS / FIELD_ENCRYPTION_KEYS, DJANGO_SEARCH_HASH_KEY / SEARCH_HASH_KEY, encrypt_str(), EncryptedTextField (+6 more)

### Community 115 - "CI Service Containers"
Cohesion: 0.13
Nodes (16): runs-on, services, timeout-minutes, VALKEY_EXTRA_FLAGS, VALKEYCLI_AUTH, docker, image, options (+8 more)

### Community 116 - "Layers Check"
Cohesion: 0.17
Nodes (6): _function_violations(), _import_violations(), problems(), _is_test_module(), problems(), _tests()

### Community 118 - "Next Steps & Nginx"
Cohesion: 0.29
Nodes (4): Template placeholders (project, Project, project-name, example.com, project_db, admin@example.com), NEXT-STEPS.md (post-copy checklist), Docs index (docs/README.md), Post-quantum hybrid key exchange in the nginx sample (OpenSSL 3.5+)

### Community 119 - "Argon2 Password Hashing"
Cohesion: 0.22
Nodes (6): Argon2PasswordHasher, _cost(), test_a_hash_from_djangos_argon2_verifies_with_the_template_hasher(), test_a_new_password_is_hashed_with_the_template_hasher(), test_a_pbkdf2_hash_from_djangos_default_settings_still_verifies(), test_the_hasher_hashes_with_the_cost_from_settings()

### Community 120 - "API Builder & Renderer"
Cohesion: 0.13
Nodes (4): build_api(), CompactJSONRenderer, ContractAPI, DocsOptions

### Community 121 - "Production Email Guard"
Cohesion: 0.16
Nodes (10): smtp_mailers(), test_a_loopback_mail_host_is_refused(), test_a_relay_on_the_host_and_anymail_pass(), test_example_or_broken_values_are_rejected(), test_implicit_tls_passes(), test_production_module_calls_the_email_guard(), test_production_refuses_plain_smtp(), test_production_rejects_empty_from_email() (+2 more)

### Community 122 - "Prod Valkey Service"
Cohesion: 0.13
Nodes (15): VALKEY_MAXMEMORY, VALKEY_PASSWORD, valkey, cap_drop, command, environment, image, mem_limit (+7 more)

### Community 123 - "Signup & Session Views"
Cohesion: 0.15
Nodes (3): session_public_id(), _session_data(), SignupView

### Community 124 - "Allauth URL Views"
Cohesion: 0.14
Nodes (3): EmailView, PasswordChangeView, PasswordResetView

### Community 125 - "Bruno Update Me"
Cohesion: 0.14
Nodes (13): data, type, http, auth, body, method, url, info (+5 more)

### Community 126 - "Bruno Update User"
Cohesion: 0.14
Nodes (13): data, type, http, auth, body, method, url, info (+5 more)

### Community 127 - "Bruno End Session"
Cohesion: 0.14
Nodes (13): data, type, http, auth, body, method, url, info (+5 more)

### Community 128 - "Celery Worker Tests"
Cohesion: 0.36
Nodes (8): wait_until(), _lines(), send(), test_a_busy_worker_takes_no_more_messages_than_it_runs(), test_a_task_leaves_no_result_behind(), test_a_task_whose_process_is_killed_is_sent_again_up_to_max_retries(), test_a_worker_refuses_a_task_sent_as_pickle(), test_the_worker_logs_json_like_the_web_process()

### Community 129 - "Negotiation Property Tests"
Cohesion: 0.18
Nodes (5): _acceptable_to(), _member(), _takes_it_above_zero(), test_the_media_type_with_q_0_is_not_acceptable(), test_the_table_of_accept_headers()

### Community 130 - "Sentry Task Failure Tests"
Cohesion: 0.15
Nodes (9): failed_task_event(), failed_task_run(), _span(), test_a_failed_task_reports_the_request_id_of_its_caller(), test_a_failed_task_sends_no_secret_to_sentry(), test_an_error_log_line_is_its_own_scrubbed_event(), test_an_event_names_the_environment_and_release_production_sets(), test_log_records_reach_sentry_only_as_scrubbed_breadcrumbs() (+1 more)

### Community 131 - "Email Address Admin Tests"
Cohesion: 0.28
Nodes (7): test_a_search_finds_the_address(), test_an_address_already_verified_is_not_confirmed_again(), test_an_address_another_account_verified_stays_unverified(), test_staff_who_may_only_view_cannot_verify(), test_the_primary_address_is_not_changed_here(), test_verifying_an_address_releases_the_accounts_that_only_claimed_it(), _verify()

### Community 133 - "Database TLS Guard"
Cohesion: 0.28
Nodes (8): assert_production_database_tls(), is_on_a_private_network(), test_a_plain_connection_outside_the_private_network_is_refused(), test_hosts_that_may_be_across_the_internet(), test_plain_on_the_private_network_or_verified_tls_is_accepted(), test_private_network_hosts(), test_production_reads_the_host_and_sslmode_of_database_url(), test_tls_without_server_verification_is_refused()

### Community 134 - "Prod Celery Worker Service"
Cohesion: 0.15
Nodes (13): cap_drop, command, env_file, image, init, mem_limit, pids_limit, read_only (+5 more)

### Community 135 - "Prod Django Service"
Cohesion: 0.15
Nodes (13): cap_drop, env_file, image, init, mem_limit, pids_limit, ports, read_only (+5 more)

### Community 136 - "Bruno & Auth Flow Docs"
Cohesion: 0.26
Nodes (4): Bruno collection (manual API requests), django-allauth (headless mode), Mailpit (development email), Password change and password reset by code

### Community 137 - "Type Checker Decisions"
Cohesion: 0.21
Nodes (4): mypy with the django-stubs plugin, pyrefly (strict on the API scope), ty (whole-repository type checker), allowed()

### Community 138 - "On-Commit Test Helpers"
Cohesion: 0.20
Nodes (3): on_commit_errors(), _OnCommitErrors, unchecked_on_commit_errors()

### Community 139 - "Operation Media Types"
Cohesion: 0.23
Nodes (6): acceptable(), _media_ranges(), produced_media_types(), test_a_media_type_is_compared_without_its_parameters(), test_an_operation_produces_what_its_success_declares(), test_an_operation_without_content_has_nothing_to_negotiate()

### Community 140 - "Debug Settings Filter"
Cohesion: 0.27
Nodes (5): SafeExceptionReporterFilter, test_cache_options_hide_the_password_and_keep_the_location(), test_safe_settings_never_contain_the_valkey_password(), test_the_project_filter_is_the_default(), test_the_smtp_login_is_hidden_and_the_rest_of_the_mailer_is_not()

### Community 141 - "Dev Compose Services"
Cohesion: 0.17
Nodes (11): image, ports, name, services, mailpit, valkey, command, image (+3 more)

### Community 142 - "Prod Compose Build"
Cohesion: 0.26
Nodes (12): APP_NAME, APP_RELEASE, USER_GID, USER_UID, UV_EXTRAS, args, context, dockerfile (+4 more)

### Community 143 - "Public APIs Check"
Cohesion: 0.24
Nodes (6): _imported_by_call(), _is_private(), _is_undocumented(), _private_imports(), problems(), _project_modules()

### Community 144 - "User Manager"
Cohesion: 0.22
Nodes (3): _regular_flags(), _superuser_flags(), UserManager

### Community 145 - "Primary Email Conflict Tests"
Cohesion: 0.29
Nodes (7): _make_primary(), _owner_verifies(), _refuse_the_claimed_address(), _sign_up_without_verifying(), test_a_primary_address_an_account_in_use_signs_in_with_is_refused_whole(), test_an_integrity_error_of_another_constraint_is_not_answered_as_email_taken(), test_an_unused_account_that_claimed_the_address_is_anonymized()

### Community 146 - "Signup Race Tests"
Cohesion: 0.27
Nodes (5): _refuse_every_address(), _signup_at_once(), test_a_second_signup_for_a_taken_address_answers_alike(), test_an_integrity_error_of_another_constraint_fails_the_signup_whole(), test_racing_signups_for_one_address_create_one_account_and_no_error()

### Community 147 - "Bruno Resend Code"
Cohesion: 0.18
Nodes (10): http, auth, method, url, info, name, seq, type (+2 more)

### Community 148 - "Bruno Current Session"
Cohesion: 0.18
Nodes (10): http, auth, method, url, info, name, seq, type (+2 more)

### Community 149 - "Bruno Get Me"
Cohesion: 0.18
Nodes (10): http, auth, method, url, info, name, seq, type (+2 more)

### Community 150 - "Bruno List Users"
Cohesion: 0.18
Nodes (10): http, auth, method, url, info, name, seq, type (+2 more)

### Community 151 - "Bruno Get User"
Cohesion: 0.18
Nodes (10): http, auth, method, url, info, name, seq, type (+2 more)

### Community 152 - "Bruno List Sessions"
Cohesion: 0.18
Nodes (10): http, auth, method, url, info, name, seq, type (+2 more)

### Community 153 - "Bruno Log Out"
Cohesion: 0.18
Nodes (10): http, auth, method, url, info, name, seq, type (+2 more)

### Community 156 - "Celery Worker Test Tasks"
Cohesion: 0.27
Nodes (4): _append(), crash(), hold(), record()

### Community 157 - "HTTP Error Code Tests"
Cohesion: 0.25
Nodes (6): _answer(), _client(), test_a_401_http_error_asks_for_the_session_token(), test_a_status_without_one_registered_code_answers_error(), test_an_http_error_answers_the_code_of_its_status(), test_ninja_s_auth_errors_answer_their_own_code()

### Community 159 - "Dev Compose Build"
Cohesion: 0.29
Nodes (11): HOST_GID, HOST_UID, args, context, dockerfile, build, build, build (+3 more)

### Community 160 - "Request Types Recipe"
Cohesion: 0.24
Nodes (11): 202 Accepted + Location polling, _report_url(), ReportRunIn, ReportRunOut, reports_create (POST /api/v1/reports/, 202), _as_utc(), DATE_TIME_PATTERN, _iso_z() (+3 more)

### Community 161 - "CI Workflow Triggers"
Cohesion: 0.18
Nodes (10): concurrency, cancel-in-progress, group, name, on, pull_request, push, permissions (+2 more)

### Community 162 - "Env Reference Check"
Cohesion: 0.29
Nodes (6): _environment_reads(), _example_keys(), problems(), _read_by_compose_and_scripts(), _read_by_python(), _read_by_settings()

### Community 165 - "Not Acceptable Tests"
Cohesion: 0.38
Nodes (5): test_a_path_that_is_not_a_route_is_404_whatever_the_accept(), test_a_route_that_exists_still_refuses_an_accept_it_cannot_produce(), test_an_empty_accept_is_406(), test_no_accept_is_not_406(), test_the_405_and_options_come_before_the_406()

### Community 166 - "Env Example Tests"
Cohesion: 0.36
Nodes (6): _assignments(), _production_env(), _refusal(), test_a_verbatim_copy_of_the_production_example_is_refused(), test_production_example_points_csrf_and_cors_at_the_frontend(), test_real_secrets_alone_do_not_make_the_example_start()

### Community 167 - "Prod Compose Volumes"
Cohesion: 0.20
Nodes (9): name, services, volumes, postgres_db_data, valkey_data, x-django-image, image, x-logging (+1 more)

### Community 168 - "Prod Compose Environment"
Cohesion: 0.33
Nodes (10): environment, environment, environment, DJANGO_SETTINGS_MODULE, POSTGRES_HOST, POSTGRES_IDLE_IN_TRANSACTION_TIMEOUT_MS, POSTGRES_PORT, POSTGRES_STATEMENT_TIMEOUT_MS (+2 more)

### Community 169 - "Prod Compose Logging"
Cohesion: 0.31
Nodes (10): logging, logging, logging, driver, options, max-file, max-size, logging (+2 more)

### Community 170 - "Publish Workflow Triggers"
Cohesion: 0.20
Nodes (9): concurrency, cancel-in-progress, group, jobs, name, on, push, permissions (+1 more)

### Community 171 - "Publish Signing Steps"
Cohesion: 0.20
Nodes (10): GH_TOKEN, IDENTITY, IMAGE, TAG, steps, env, id, name (+2 more)

### Community 172 - "Agent Rules & Kickoff"
Cohesion: 0.36
Nodes (3): personalize-django-template skill, scripts/check.sh (lint / test / openapi), SECURITY.md (security policy)

### Community 175 - "User Selectors"
Cohesion: 0.31
Nodes (3): user_public_id_by_email(), credentials_user_id(), test_an_address_typed_differently_names_the_same_account()

### Community 176 - "Primary Email Sync"
Cohesion: 0.50
Nodes (7): user_primary_email_sync(), _addresses(), test_a_user_without_addresses_gets_a_primary_verified_one(), test_an_existing_secondary_address_is_promoted_as_it_is(), test_another_primary_address_is_replaced(), test_running_it_twice_changes_nothing(), test_the_primary_address_with_this_email_is_kept_as_it_is()

### Community 177 - "Public ID Converter"
Cohesion: 0.22
Nodes (4): PublicIdConverter, _hyphenated_uuid(), PublicId, RFC 9562 (UUID hyphenated form)

### Community 179 - "CORS Tests"
Cohesion: 0.44
Nodes (4): test_a_browser_client_may_read_the_contract_headers(), test_a_browser_client_may_send_the_headless_headers(), test_an_unknown_origin_gets_no_cors_headers(), test_static_files_are_served_but_not_readable_from_any_origin()

### Community 181 - "Dev Compose Dependencies"
Cohesion: 0.25
Nodes (9): depends_on, depends_on, mailpit, postgres_db, valkey, depends_on, condition, condition (+1 more)

### Community 182 - "Dev Compose Environment"
Cohesion: 0.42
Nodes (9): environment, environment, environment, DJANGO_MAILER_HOST, DJANGO_MAILER_PORT, DJANGO_SETTINGS_MODULE, POSTGRES_HOST, POSTGRES_PORT (+1 more)

### Community 183 - "Prod Healthchecks"
Cohesion: 0.56
Nodes (9): healthcheck, healthcheck, interval, retries, start_period, test, timeout, healthcheck (+1 more)

### Community 185 - "Tests by Area Chart"
Cohesion: 0.28
Nodes (9): Accounts & Sessions Tests (195 tests, 17%), Admin Tests (66 tests, 6%), API Contract Tests (205 tests, 18%), Dev Tooling Tests (19 tests, 2%), Infrastructure Tests (245 tests, 22%), Production & Configuration Guards (292 tests, 26%), pytest --collect-only Test Counting, Security Tests (103 tests, 9%) (+1 more)

### Community 186 - "Publish Attestations"
Cohesion: 0.22
Nodes (9): publish, attestations, contents, id-token, packages, if, permissions, runs-on (+1 more)

### Community 187 - "Access Denied Event Tests"
Cohesion: 0.54
Nodes (5): _denials(), test_a_refusal_before_authentication_names_no_account(), test_a_user_refused_the_staff_docs_is_logged_by_public_id(), test_an_anonymous_csrf_failure_is_logged_without_an_account(), test_other_refusals_are_not_permission_denied_events()

### Community 188 - "Phone Login Tests"
Cohesion: 0.46
Nodes (6): _call(), test_a_user_has_no_phone(), test_adding_a_phone_is_refused_with_400(), test_anonymous_phone_management(), test_verification_without_a_pending_flow_is_409(), _token()

### Community 190 - "CSP Header Tests"
Cohesion: 0.46
Nodes (5): _policy(), test_admin_login_is_served_with_the_policy(), test_admin_pages_run_no_inline_script(), test_admin_styles_load_only_with_the_request_nonce(), test_swagger_init_script_is_a_static_file()

### Community 191 - "Dev Postgres Service"
Cohesion: 0.25
Nodes (8): DJANGO_SECRET_KEY, env_file, environment, image, ports, shm_size, volumes, postgres_db

### Community 192 - "CI Job Graph"
Cohesion: 0.25
Nodes (8): if, runs-on, timeout-minutes, jobs, api-contract, lint, runs-on, timeout-minutes

### Community 193 - "CI Postgres Env"
Cohesion: 0.32
Nodes (8): env, DJANGO_SETTINGS_MODULE, POSTGRES_DB, POSTGRES_HOST, POSTGRES_PASSWORD, POSTGRES_PORT, POSTGRES_USER, env

### Community 194 - "Markdownlint Config"
Cohesion: 0.25
Nodes (7): config, default, MD013, MD024, globs, ignores, siblings_only

### Community 195 - "Nginx Sample Check"
Cohesion: 0.39
Nodes (5): _block(), _directives(), _lines(), problems(), _sample()

### Community 198 - "Bruno Sign Up Folder"
Cohesion: 0.29
Nodes (6): info, name, seq, type, request, auth

### Community 199 - "Bruno Verify Email Folder"
Cohesion: 0.29
Nodes (6): info, name, seq, type, request, auth

### Community 200 - "Bruno Log In Folder"
Cohesion: 0.29
Nodes (6): info, name, seq, type, request, auth

### Community 201 - "Bruno Me Folder"
Cohesion: 0.29
Nodes (6): info, name, seq, type, request, auth

### Community 202 - "Bruno Users Folder"
Cohesion: 0.29
Nodes (6): info, name, seq, type, request, auth

### Community 203 - "Bruno Sessions Folder"
Cohesion: 0.29
Nodes (6): info, name, seq, type, request, auth

### Community 204 - "Bruno Change Password Folder"
Cohesion: 0.29
Nodes (6): info, name, seq, type, request, auth

### Community 205 - "Bruno Log Out Folder"
Cohesion: 0.29
Nodes (6): info, name, seq, type, request, auth

### Community 206 - "Bruno Reset Password Folder"
Cohesion: 0.29
Nodes (6): info, name, seq, type, request, auth

### Community 208 - "Dev Celery Beat"
Cohesion: 0.29
Nodes (7): command, env_file, image, init, profiles, volumes, celery_beat

### Community 209 - "Dev Django Service"
Cohesion: 0.29
Nodes (7): command, env_file, image, init, ports, volumes, django

### Community 210 - "Dev Healthcheck"
Cohesion: 0.48
Nodes (7): interval, retries, start_period, test, timeout, healthcheck, healthcheck

### Community 211 - "Prod Volume Binds"
Cohesion: 0.43
Nodes (7): create_host_path, volumes, volumes, bind, source, target, type

### Community 213 - "Pre-commit Hooks"
Cohesion: 0.29
Nodes (6): args, id, repos, hooks, repo, rev

### Community 215 - "Closed Request Bodies"
Cohesion: 0.53
Nodes (3): _open_objects(), _request_body_problems(), test_every_published_request_body_is_closed()

### Community 216 - "Celery Worker Fixtures"
Cohesion: 0.33
Nodes (3): broker_url(), lone_worker(), worker()

### Community 217 - "Sentry Nested Secrets Tests"
Cohesion: 0.33
Nodes (3): _events_with_a_secret(), _in_any_case(), _nest_event()

### Community 218 - "Dev Celery Worker"
Cohesion: 0.33
Nodes (6): command, env_file, image, init, volumes, celery_worker

### Community 220 - "CI Test Job"
Cohesion: 0.33
Nodes (6): VALKEY_URL, test, env, runs-on, steps, timeout-minutes

### Community 221 - "Check Script"
Cohesion: 0.60
Nodes (5): DJANGO_SETTINGS_MODULE, run_lint(), run_openapi(), run_test(), check.sh script

### Community 225 - "Bruno Local Environment"
Cohesion: 0.40
Nodes (4): name, variables, name, value

### Community 231 - "Zizmor Config"
Cohesion: 0.40
Nodes (4): policies, rules, unpinned-uses, config

### Community 239 - "Devcontainer Compose"
Cohesion: 0.50
Nodes (3): command, services, django

## Ambiguous Edges - Review These
- `account_already_exists_message.txt (Account Already Exists Email Body)` → `Password Reset by Emailed Code`  [AMBIGUOUS]
  templates/account/email/account_already_exists_message.txt · relation: conceptually_related_to

## Knowledge Gaps
- **30 isolated node(s):** `project`, `DJANGO_SETTINGS_MODULE`, `RFC 3339 (section 5.6 date-time)`, `RFC 9562 (UUID hyphenated form)`, `django.contrib.admin LogEntry` (+25 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 1464 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **61 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Typing` connect `Email Length HTTP Tests` to `Session ID & CSRF Tests`, `Email Delivery Tests`, `Valkey & Local Settings Guards`, `Environment Settings Loader`, `Production Settings Tests`, `Production Settings Guards`, `API Throttling Tests`, `User Anonymization Service`, `Celery Broker Settings`, `Logging & Request ID Filter`, `Negative Path HTTP Tests`, `Database Settings Tests`, `Users API Views`, `REST Conventions Tests`, `Celery Task Logging`, `Core Middleware`, `Background Task Enqueueing`, `API Auth & Error Format`, `Valkey Cache Backend Tests`, `Docker Compose Tests`, `Storable Text Validation`, `Repository Check Helpers`, `User Deactivation Service`, `Shared Test Fixtures`, `Validation Error Shape`, `Security Event Signals`, `Allauth Route Contract`, `Hard Delete & Anonymize Tests`, `Password Validation`, `Type Checker Scopes Check`, `Admin Search & CSP Tests`, `Conflict Responses & Schemas`, `Sentry Scrubbing Tests`, `Cookbook Recipes Index`, `Hard Delete Command & Managers`, `Session Lifetime Clock Tests`, `Sentry Event Scrubbing`, `Headless Auth Tests`, `Valkey Test Fixtures`, `Valkey Settings Tests`, `Pagination`, `JSON Request Parser`, `Valkey Integration Tests`, `Request ID Middleware`, `JSON Error View Tests`, `Session List Tests`, `Health Probe Tests`, `App Configs & On-Delete Check`, `Session End Race`, `Client IP Resolution`, `OpenAPI Conformance Properties`, `JSON Error Pages`, `Content Negotiation Routing`, `JSON Log Formatter`, `Healthcheck Script Tests`, `Headless Adapter`, `HSTS Production Guard`, `Session Store`, `Allauth Methods Tests`, `Session Keep-Alive Clock`, `Throttle State Tests`, `Admin Lockout Tests`, `Email Template Tests`, `Query Budget Tests`, `Production Imports Check`, `Validation Field Mapping`, `Allauth Method Middleware`, `Development Docs`, `Typing Docs`, `Layers Check`, `Design Decisions`, `Production Email Guard`, `Signup & Session Views`, `Celery Worker Tests`, `Negotiation Property Tests`, `Email Address Admin Tests`, `On-Commit Test Helpers`, `Operation Media Types`, `Debug Settings Filter`, `Public APIs Check`, `API Contract Middleware`, `Hung Socket Fixtures`, `Env Reference Check`, `Not Acceptable Tests`, `API Cookie Auth Typing`, `User Selectors`, `Primary Email Sync`, `CORS Tests`, `Gunicorn Config`, `Phone Login Tests`, `Access Denied Middleware`, `CSP Header Tests`, `Email Claim Squatting`, `JSON Parser HTTP Tests`, `Closed Request Bodies`, `List Index Check`, `Celery Worker Polling`, `Session Public IDs`?**
  _High betweenness centrality (0.240) - this node is a cross-community bridge._
- **Are the 137 inferred relationships involving `User` (e.g. with `Domain invariants (email unique case-insensitively, users never deleted, public_id as API identifier)` and `UserAdmin`) actually correct?**
  _`User` has 137 INFERRED edges - model-reasoned connections that need verification._
- **What connects `project`, `DJANGO_SETTINGS_MODULE`, `RFC 3339 (section 5.6 date-time)` to the rest of the system?**
  _30 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Email Length HTTP Tests` be split into smaller, more focused modules?**
  _Cohesion score 0.051935081148564294 - nodes in this community are weakly interconnected._
- **Why does `User` connect `Users API View Tests` to `Email Length HTTP Tests`, `Session ID & CSRF Tests`, `Email Delivery Tests`, `API Throttling Tests`, `User Anonymization Service`, `User Admin Permission Tests`, `Negative Path HTTP Tests`, `User & Email Admin`, `Users API Views`, `REST Conventions Tests`, `API Auth & Error Format`, `Valkey Cache Backend Tests`, `User Deactivation Service`, `Shared Test Fixtures`, `Account Journey Tests`, `Allauth Route Contract`, `Hard Delete & Anonymize Tests`, `Cookbook Recipes Index`, `Hard Delete Command & Managers`, `Headless Auth Tests`, `Pagination`, `Error Format Mapping Tests`, `Architecture & Layers Docs`, `Session List Tests`, `Security Event Log Tests`, `Secret Key Rotation Tests`, `User Admin Forms`, `OpenAPI Conformance Properties`, `Headless Adapter`, `User Manager Tests`, `Admin Lockout Tests`, `Query Budget Tests`, `Typing Docs`, `Error Rollback Tests`, `Design Decisions`, `User Manager`, `Primary Email Conflict Tests`, `Signup Race Tests`, `Agent Rules & Kickoff`, `API Cookie Auth Typing`, `Anonymize User Command`, `User Selectors`, `Primary Email Sync`, `Error Codes Through API`, `Access Denied Event Tests`, `CSP Header Tests`, `List Index Check`, `View-Only Staff Admin Tests`, `Debug 500 Error Tests`?**
  _High betweenness centrality (0.094) - this node is a cross-community bridge._
- **Are the 2 inferred relationships involving `verified_user()` (e.g. with `User` and `UserFactory`) actually correct?**
  _`verified_user()` has 2 INFERRED edges - model-reasoned connections that need verification._

### Low-confidence Hints
_AMBIGUOUS edges — the extractor was unsure. Verify before acting on these._

- **What is the exact relationship between `account_already_exists_message.txt (Account Already Exists Email Body)` and `Password Reset by Emailed Code`?**
  _Edge tagged AMBIGUOUS (relation: conceptually_related_to) - confidence is low._