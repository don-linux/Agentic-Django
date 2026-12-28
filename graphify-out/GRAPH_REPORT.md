# Graph Report - Agentic-Django  (2026-12-28)

## Corpus Check
- 335 files · ~132,312 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 13 file(s) not represented in the graph (top: (none) 8, .example 3, .toml 1)

## Summary
- 4359 nodes · 9959 edges · 236 communities (186 shown, 50 thin omitted)
- Extraction: 93% EXTRACTED · 7% INFERRED · 0% AMBIGUOUS · INFERRED: 710 edges (avg confidence: 0.9)
- Token cost: 515,386 input · 0 output

## Graph Freshness
- Built from commit: `7d2a6f08`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- http
- log_in
- test_mail.py
- Valkey & Local Settings Guards
- Environment Settings Loader
- Production Settings Tests
- Production Settings Guards
- API Throttling Tests
- test_user_anonymize.py
- User Admin Permission Tests
- Celery Broker Settings
- Logging & Request ID Filter
- Users API View Tests
- Negative Path HTTP Tests
- Database Settings Tests
- User & Email Admin
- Users API Views
- test_rest_conventions.py
- Celery Task Logging
- HttpRequest
- Background Task Enqueueing
- django_http
- Valkey Cache Backend Tests
- Docker Compose Tests
- api/views.py
- Repository Check Helpers
- User Deactivation Service
- Shared Test Fixtures
- Validation Error Shape
- Security Event Signals
- verified_user
- Allauth Route Contract
- Hard Delete & Anonymize Tests
- Password Validation
- type_checker_scopes.py
- django_urls
- test_emails.py
- Sentry Scrubbing Tests
- NEXT-STEPS.md (post-copy checklist)
- Cookbook Recipes Index
- CI Docker Build Steps
- Account Email Templates
- test_storable_text.py
- Session Lifetime Clock Tests
- API Exception Handlers
- Sentry Event Scrubbing
- Development
- Audit Workflow
- Valkey Cache Backend
- test_headless_auth.py
- Valkey Test Fixtures
- Valkey Settings Tests
- Pagination
- JSON Request Parser
- Valkey Integration Tests
- Request ID Middleware
- JSON Error View Tests
- Error Format Mapping Tests
- Dependabot Config
- AGENTS.md (agent rules)
- Session List Tests
- Health Probe Tests
- Publish Workflow Build
- re
- Prod Compose Dependencies
- env_reference.py
- re
- Secret Key Rotation Tests
- API Conventions Docs
- base.py
- User Admin Forms
- Session End Race
- adapters.py
- test_production_valkey_guard.py
- Users OpenAPI Tests
- Client IP Resolution
- OpenAPI Conformance Properties
- JSON Error Pages
- Content Negotiation Routing
- JSON Log Formatter
- Schema Tests
- test_csrf_and_credentials.py
- Setup Python CI Action
- test_http_error_codes.py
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
- http/test_csp.py
- test_celery_worker.py
- HttpResponse
- User
- Admin Lockout Tests
- test_production_argon2_guard.py
- Query Budget Tests
- production_imports.py
- Validation Field Mapping
- ApplicationError Tests
- Allauth Method Middleware
- Sentry Tracing Tests
- Prod Postgres Service
- test_error_rollback.py
- test_access_denied_events.py
- CI Job Steps
- test_session_admin.py
- Typing
- Bruno Collection Config
- _RefusingThrottle
- CI Service Containers
- test_modules.py
- DECISIONS.md
- ContextWordsValidator
- workflow_permissions.py
- _staff_with_view_user
- test_uploads_settings.py
- Prod Valkey Service
- users/views.py
- urls.py
- Bruno Update Me
- Bruno Update User
- Bruno End Session
- test_email_claims.py
- Negotiation Property Tests
- Sentry Task Failure Tests
- UserFactory
- ClientResponse
- PasswordResetView
- Prod Celery Worker Service
- Prod Django Service
- Bruno & Auth Flow Docs
- _cached
- logging
- Operation Media Types
- Debug Settings Filter
- Dev Compose Services
- Prod Compose Build
- Public APIs Check
- test_no_value_under_a_secret_name_reaches_sentry
- Bruno Resend Code
- Bruno Current Session
- Bruno Get Me
- Bruno List Users
- Bruno Get User
- Bruno List Sessions
- Bruno Log Out
- API Contract Middleware
- _log_context
- _Capture
- audit_log_record
- Dev Compose Build
- Request Types Recipe
- CI Workflow Triggers
- ApiCommonMiddleware
- Not Acceptable Tests
- Env Example Tests
- Prod Compose Volumes
- Prod Compose Environment
- Prod Compose Logging
- Publish Workflow Triggers
- Publish Signing Steps
- API Cookie Auth Typing
- user_visible
- Negotiation Method Handling
- CORS Tests
- Dev Compose Dependencies
- Dev Compose Environment
- Prod Healthchecks
- Tests by Area Chart
- Publish Attestations
- Phone Login Tests
- Access Denied Middleware
- Dev Postgres Service
- CI Job Graph
- CI Postgres Env
- Markdownlint Config
- checks/__init__.py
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
- Sentry Nested Secrets Tests
- Dev Celery Worker
- CI Test Job
- Check Script
- Bruno Local Environment
- OpenAPI Response Types
- HealthCheckMiddleware
- Trusted Proxy Fixtures
- Zizmor Config
- Rate Limit Tests
- Signup Timing Tests
- Error View Stubs
- Devcontainer Compose
- Migrate Script
- Start Script
- Worker Start Script
- pyproject Project

## God Nodes (most connected - your core abstractions)
1. `User` - 256 edges
2. `Typing` - 172 edges
3. `verified_user()` - 135 edges
4. `UserFactory` - 101 edges
5. `log_in()` - 80 edges
6. `load_production_settings()` - 70 edges
7. `SettingsRefusedError` - 59 edges
8. `load_settings()` - 54 edges
9. `AGENTS.md (agent rules)` - 54 edges
10. `add-model-endpoint skill` - 49 edges

## Surprising Connections (you probably didn't know these)
- `Secret codes are emailed inside the request, not via Celery` --references--> `AccountAdapter`  [INFERRED]
  docs/cookbook/email-through-celery.md → apps/users/adapters.py
- `Squatted address claims` --references--> `_on_email_confirmed()`  [INFERRED]
  docs/auth/threat-model.md → apps/users/email_claims.py
- `Domain invariants (email unique case-insensitively, users never deleted, public_id as API identifier)` --conceptually_related_to--> `User`  [INFERRED]
  AGENTS.md → apps/users/models.py
- `User.name free-text field` --references--> `User`  [EXTRACTED]
  docs/data.md → apps/users/models.py
- `report_run_list selector` --conceptually_related_to--> `user_list()`  [EXTRACTED]
  docs/cookbook/background-report.md → apps/users/selectors.py

## Import Cycles
- None detected.

## Hyperedges (group relationships)
- **Append-only four-layer defense (ORM queryset, model, admin, DB trigger)** — docs_cookbook_append_only_appendonlyqueryset, docs_cookbook_append_only_appendonlymodel, docs_cookbook_append_only_appendonlyadmin, docs_cookbook_append_only_append_only_trigger [EXTRACTED 1.00]
- **Background report flow: request, enqueue on commit, build, fail, poll** — docs_cookbook_background_report_reports_create, docs_cookbook_background_report_report_request, docs_cookbook_background_report_report_generate, docs_cookbook_background_report_report_build, docs_cookbook_background_report_report_fail, docs_cookbook_background_report_reports_get [EXTRACTED 1.00]
- **Required CI checks gating main** — docs_ci_required_checks, docs_ci_secrets_job, docs_development_check_sh, docs_api_breaking_changes, docs_ci_docker_smoke, docs_ci_audit [EXTRACTED 1.00]
- **Test suite partitioned into seven protection areas (1,125 tests)** — docs_assets_tests_by_area_production_configuration_guards, docs_assets_tests_by_area_infrastructure, docs_assets_tests_by_area_api_contract, docs_assets_tests_by_area_accounts_sessions, docs_assets_tests_by_area_security, docs_assets_tests_by_area_admin, docs_assets_tests_by_area_dev_tooling [EXTRACTED 1.00]
- **Template kickoff workflow after copying** — docs_next_steps_after_copy_checklist, _agents_skills_personalize_django_template_skill, security, contributing, bruno_readme, agents_domain_invariants [EXTRACTED 1.00]
- **Security notification emails built on base_notification** — templates_account_email_base_notification, templates_account_email_email_added_message, templates_account_email_email_changed_message, templates_account_email_email_deleted_message, templates_account_email_password_changed_message, templates_account_email_password_reset_message, templates_account_email_base_notification_security_change_notification [EXTRACTED 1.00]
- **Three type checkers, each for what only it checks** — docs_decisions_three_type_checkers, docs_decisions_ty, docs_decisions_mypy_django_stubs, docs_decisions_pyrefly [EXTRACTED 1.00]
- **Transactional outbox: record in transaction, fast-path deliver, periodic sweep** — docs_cookbook_outbox_order_pay, docs_cookbook_outbox_outbox_add, docs_cookbook_outbox_outboxmessage, docs_cookbook_outbox_outbox_deliver_task, docs_cookbook_outbox_outbox_deliver, docs_cookbook_outbox_outbox_sweep_task, docs_cookbook_outbox_outbox_sweep, docs_cookbook_outbox_celery_beat_schedule [EXTRACTED 1.00]
- **API contract enforcement (committed OpenAPI, drift check, oasdiff, conformance test)** — docs_decisions_one_api_v1, agents_openapi_regeneration, docs_decisions_oasdiff, _github_oasdiff_levels_request_property_removed, _agents_skills_add_model_endpoint_skill_openapi_conformance_test [INFERRED 0.85]
- **Session token protection controls** — docs_auth_threat_model_session_tokens, docs_auth_threat_model_session_fixation, docs_security_session_lifetime, docs_security_session_list, docs_security_reauthentication, docs_auth_threat_model_concurrent_sessions [INFERRED 0.85]
- **Enumeration-safe account state emails (unknown account / account already exists)** — templates_account_email_unknown_account_message, templates_account_email_unknown_account_subject, templates_account_email_account_already_exists_message, templates_account_email_account_already_exists_subject, templates_account_email_unknown_account_message_account_enumeration_prevention [INFERRED 0.85]
- **In-app one-time code flows (email verification and password reset)** — templates_account_email_email_confirmation_message, templates_account_email_email_confirmation_signup_message, templates_account_email_email_confirmation_subject, templates_account_email_password_reset_code_message, templates_account_email_password_reset_code_subject, templates_account_email_email_confirmation_message_in_app_verification_code, templates_account_email_password_reset_code_message_password_reset_by_code [INFERRED 0.85]
- **Side effects deferred to transaction.on_commit** — docs_tasks_writing_a_task, docs_files_generated_upload_names, docs_user_deletion_hard_delete, core_tasks_enqueue_on_commit [INFERRED 0.85]

## Communities (236 total, 50 thin omitted)

### Community 0 - "http"
Cohesion: 0.05
Nodes (17): _address(), test_adding_an_address_longer_than_smtp_delivers_is_refused(), test_signup_keeps_the_longest_address_whole(), test_signup_refuses_an_address_longer_than_smtp_delivers(), _hashes_for_signup(), test_a_signup_with_a_taken_address_hashes_a_password_like_a_new_signup(), _run(), test_a_wrong_confirmation_changes_nothing() (+9 more)

### Community 1 - "log_in"
Cohesion: 0.10
Nodes (25): test_an_address_another_account_verified_stays_with_that_account(), _client(), _delete(), _error(), test_a_bad_selection_is_a_400_with_allauths_shape(), test_a_delete_with_no_body_is_the_same_400_as_an_empty_selection(), test_a_session_keeps_its_id_when_another_one_is_added_or_ended(), test_an_anonymous_caller_gets_the_authentication_flows() (+17 more)

### Community 2 - "test_mail.py"
Cohesion: 0.06
Nodes (20): _refuse_every_address(), _signup_at_once(), test_a_second_signup_for_a_taken_address_answers_alike(), test_an_integrity_error_of_another_constraint_fails_the_signup_whole(), test_racing_signups_for_one_address_create_one_account_and_no_error(), test_a_request_checked_by_two_throttles_keeps_each_ones_state(), test_concurrent_threads_keep_their_own_state(), test_interleaved_async_checks_keep_their_own_state() (+12 more)

### Community 3 - "Valkey & Local Settings Guards"
Cohesion: 0.08
Nodes (34): assert_production_celery(), smtp_mailers(), SettingsRefusedError, test_a_broker_that_is_not_valkey_is_rejected(), test_a_tls_broker_that_skips_the_host_name_check_is_rejected(), test_a_tls_broker_without_certificate_verification_is_rejected(), test_a_valkey_broker_without_eager_mode_passes(), test_eager_mode_is_rejected() (+26 more)

### Community 4 - "Environment Settings Loader"
Cohesion: 0.07
Nodes (29): BaseEnv, empty_as_none(), EnvironmentVariables, LocalEnv, ProductionEnv, read_env(), required(), _secrets_dir() (+21 more)

### Community 5 - "Production Settings Tests"
Cohesion: 0.06
Nodes (47): hosts_in_value(), normalize_host(), load_production_settings(), load_settings_in_a_new_process(), test_production_accepts_an_explicit_tls_broker_that_verifies(), _request_handlers(), test_admins_from_env_get_error_emails(), test_no_error_emails_without_admins() (+39 more)

### Community 6 - "Production Settings Guards"
Cohesion: 0.08
Nodes (27): _admin_url_problems(), _allowed_host_problems(), assert_production_database_tls(), assert_production_email(), assert_production_hosts(), assert_production_secrets(), assert_production_valkey(), contains_placeholder() (+19 more)

### Community 7 - "API Throttling Tests"
Cohesion: 0.08
Nodes (25): assert_throttle_rates(), client_get(), make_api(), _explicit_rate_client(), _guard_accepts(), _ninja_parses_a_positive_rate(), _open_api(), _rates() (+17 more)

### Community 8 - "test_user_anonymize.py"
Cohesion: 0.13
Nodes (11): Command, Options, user_anonymize(), test_anonymize_erases_personal_data_and_keeps_the_row(), test_anonymize_removes_addresses_and_authenticators(), test_anonymize_rolls_back_when_full_clean_fails(), test_anonymize_scrubs_the_admin_history(), test_anonymize_scrubs_the_admin_history_of_the_authenticators() (+3 more)

### Community 9 - "User Admin Permission Tests"
Cohesion: 0.10
Nodes (8): _AdminWithReadOnlyLastLogin, _change_data(), _messages(), _staff_with_change_user(), TestAdminActiveFlag, TestStaffWithoutSuperuser, TestUserAdmin, TestUserDeactivationInAdmin

### Community 10 - "Celery Broker Settings"
Cohesion: 0.13
Nodes (16): build_broker_url(), check_task_time_limits(), _broker_url(), test_a_password_with_reserved_characters_survives_the_url(), test_a_time_limit_from_the_environment_is_checked_at_import(), test_a_username_with_reserved_characters_survives_the_url(), test_an_explicit_broker_url_replaces_the_built_one(), test_eager_mode_exists_only_in_the_test_settings() (+8 more)

### Community 11 - "Logging & Request ID Filter"
Cohesion: 0.11
Nodes (24): RequestIdFilter, _access_atoms(), _access_record(), _boom(), _Collect, _configure_gunicorn(), _gunicorn_conf(), _record() (+16 more)

### Community 12 - "Users API View Tests"
Cohesion: 0.13
Nodes (9): user_update(), test_a_nul_character_in_name_is_a_field_error(), test_a_patch_without_a_field_is_a_400_and_changes_nothing(), TestUsersAPI, tracked_user_update(), tracked_user_update(), test_user_update(), test_user_update_does_not_overwrite_unrelated_columns() (+1 more)

### Community 13 - "Negative Path HTTP Tests"
Cohesion: 0.06
Nodes (35): build_valkey_cache(), _hung_valkey(), _password_login(), test_a_broken_email_template_is_not_swallowed(), test_a_deactivated_account_answers_its_password_like_a_wrong_one(), test_a_deactivated_accounts_password_counts_as_a_failed_login(), test_a_session_cookie_with_a_nul_is_no_session(), test_a_token_django_could_not_have_made_is_401() (+27 more)

### Community 14 - "Database Settings Tests"
Cohesion: 0.06
Nodes (38): build_postgres_options(), assert_local_targets(), test_a_malformed_rate_in_the_environment_refuses_to_start(), _child_env(), _environment(), _fresh_settings_modules(), load_settings(), test_a_database_url_password_is_percent_decoded() (+30 more)

### Community 15 - "User & Email Admin"
Cohesion: 0.10
Nodes (6): AuthenticatorAdmin, EmailAddressAdmin, _is_superuser(), _UserAction, UserAdmin, UserSessionAdmin

### Community 16 - "Users API Views"
Cohesion: 0.17
Nodes (10): users_get(), users_list(), users_me_get(), users_me_update(), users_update(), UserUpdateIn, request_user(), test_an_anonymous_caller_is_a_404() (+2 more)

### Community 17 - "test_rest_conventions.py"
Cohesion: 0.26
Nodes (6): test_an_api_view_that_sets_its_own_cache_control_keeps_it(), test_api_path_without_trailing_slash_is_404_not_a_redirect(), test_api_responses_are_not_cacheable_by_default(), test_api_root_is_not_routed(), test_error_answers_of_the_api_and_allauth_are_not_cacheable(), test_no_store_is_only_for_the_api()

### Community 18 - "Celery Task Logging"
Cohesion: 0.07
Nodes (11): bind_log_context(), clear_log_context(), probe(), bind_task(), unbind_task(), _readiness_failure(), tag_error_reports(), _sentry_tags() (+3 more)

### Community 20 - "Background Task Enqueueing"
Cohesion: 0.10
Nodes (15): enqueue_on_commit(), ping(), PublishableTask, apply_async(), _enqueue_errors(), _fail(), real_broker(), _RollbackError (+7 more)

### Community 21 - "django_http"
Cohesion: 0.09
Nodes (6): XSessionTokenAuth, AnonThrottle, IdentMixin, PerRequestStateMixin, ScopedThrottle, UserThrottle

### Community 22 - "Valkey Cache Backend Tests"
Cohesion: 0.10
Nodes (12): OutageLog, closed_port_backend(), dead(), _silent_outage_log(), test_a_failed_server_does_not_stop_calls_to_another(), test_a_key_without_timeout_gets_max_ttl(), test_a_timeout_fails_open(), test_an_error_valkey_answered_with_still_raises() (+4 more)

### Community 23 - "Docker Compose Tests"
Cohesion: 0.13
Nodes (28): _command(), development(), _load(), production(), _run_valkey_command(), test_beat_is_optional(), test_devcontainer_copies_missing_env_files_and_keeps_existing_ones(), test_development_overrides_point_at_compose_services() (+20 more)

### Community 24 - "api/views.py"
Cohesion: 0.07
Nodes (17): UserOut, PublicIdConverter, _one_of(), response_docs(), BaseSchema, ErrorSchema, PatchSchema, ValidationErrorSchema (+9 more)

### Community 25 - "Repository Check Helpers"
Cohesion: 0.10
Nodes (19): test_the_image_build_env_passes_the_production_guards(), problems(), _unpinned(), _workflow_files(), _is_cache_clear(), problems(), _receiver_name(), read_text() (+11 more)

### Community 26 - "User Deactivation Service"
Cohesion: 0.17
Nodes (14): _delete_sessions(), sessions_end(), user_deactivate(), user_reactivate(), _session_for(), _signed_in(), test_deactivate_deletes_the_cached_session_so_reactivation_cannot_revive_it(), test_deactivate_keeps_other_users_sessions() (+6 more)

### Community 27 - "Shared Test Fixtures"
Cohesion: 0.09
Nodes (12): assert_constant_queries(), _clear_cache(), clear_caches(), _fresh_valkey_breakers(), _media_storage(), no_email_rate_limits(), on_commit_errors(), security_events() (+4 more)

### Community 28 - "Validation Error Shape"
Cohesion: 0.08
Nodes (23): InputSchema, _CodeIn, _Child, _Text, Address, _client(), _error(), _fields() (+15 more)

### Community 29 - "Security Event Signals"
Cohesion: 0.20
Nodes (20): connect_receivers(), credentials_user_id(), log_security_event(), _on_access_denied(), _on_admin_locked_out(), _on_authentication_step(), _on_email_added(), _on_email_changed() (+12 more)

### Community 30 - "verified_user"
Cohesion: 0.09
Nodes (38): test_a_logged_in_user_changes_the_password_and_logs_in_with_the_new_one(), test_a_password_change_ends_the_sessions_of_the_old_password(), test_a_user_adds_an_email_verifies_it_makes_it_primary_and_logs_in_with_it(), test_logging_out_ends_only_that_session(), test_sign_up_verify_log_in_edit_the_profile_and_log_out(), test_the_password_change_needs_the_current_password(), test_a_reset_ends_every_session_of_the_account(), _reset() (+30 more)

### Community 31 - "Allauth Route Contract"
Cohesion: 0.13
Nodes (12): test_allauth_path_with_a_trailing_slash_is_json_404_not_a_redirect(), test_login_lockout_is_400_too_many_login_attempts_without_retry_after(), test_no_allauth_route_answers_500_to_an_anonymous_request(), test_api_routes_do_not_capture_integer_pk(), test_allow_goes_on_the_405_and_options_only(), test_every_api_route_answers_its_own_json_405(), test_head_is_served_by_the_get_operation(), test_options_lists_the_methods_with_no_body_for_anyone() (+4 more)

### Community 32 - "Hard Delete & Anonymize Tests"
Cohesion: 0.19
Nodes (12): protected_email_addresses(), _run(), test_a_malformed_public_id_is_refused(), test_an_unknown_public_id_is_an_error(), test_interactive_confirmation(), test_noinput_with_the_email_deletes_the_user_and_its_cascade(), test_noinput_without_a_matching_email_deletes_nothing(), test_protected_rows_stop_the_delete() (+4 more)

### Community 33 - "Password Validation"
Cohesion: 0.20
Nodes (7): MaximumLengthValidator, _password(), test_256_characters_are_accepted(), test_257_characters_are_refused(), test_a_password_change_refuses_a_password_close_to_the_user(), test_signup_refuses_a_common_or_numeric_password(), test_signup_refuses_a_too_long_password()

### Community 34 - "type_checker_scopes.py"
Cohesion: 0.12
Nodes (21): _normalize(), _production_closure(), _read_toml(), _root_package(), excluded_files(), _ignores(), _lint(), per_file_ignores() (+13 more)

### Community 35 - "django_urls"
Cohesion: 0.08
Nodes (15): test_a_search_finds_the_address(), test_an_address_already_verified_is_not_confirmed_again(), test_an_address_another_account_verified_stays_unverified(), test_staff_who_may_only_view_cannot_verify(), test_the_primary_address_is_not_changed_here(), test_verifying_an_address_releases_the_accounts_that_only_claimed_it(), _verify(), is_outside_admin() (+7 more)

### Community 36 - "test_emails.py"
Cohesion: 0.15
Nodes (11): _pending(), _signup(), smtp_down(), test_a_certificate_the_system_does_not_trust_does_not_fail_the_request(), test_an_smtp_failure_log_leaves_out_the_recipient(), test_password_reset_survives_an_smtp_failure(), test_production_account_emails_carry_the_operators_subject_prefix(), test_production_reads_the_mailer_timeout_from_env() (+3 more)

### Community 37 - "Sentry Scrubbing Tests"
Cohesion: 0.13
Nodes (26): _event(), _scrubbed(), _scrubbed_span(), _task_event(), _task_frame(), test_a_key_that_is_not_text_names_no_secret_and_keeps_its_value_scrubbed(), test_a_scrubbed_task_event_holds_no_secret_anywhere(), test_scrub_event_drops_cookies_and_tolerates_events_without_them() (+18 more)

### Community 38 - "NEXT-STEPS.md (post-copy checklist)"
Cohesion: 0.07
Nodes (16): Optional authentication features, Authentication threat model, Deploy, Gunicorn configuration, PgBouncer transaction pooling, Production Compose stack, Email, django-anymail HTTPS API fallback (+8 more)

### Community 39 - "Cookbook Recipes Index"
Cohesion: 0.08
Nodes (24): Append-only tables recipe, Admin audit log recipe, django.contrib.admin LogEntry, Recipe: a report built in the background, Recipe: the base for domain models, Sending email through Celery recipe, Encrypting sensitive fields recipe, AES-256-GCM field encryption (+16 more)

### Community 40 - "CI Docker Build Steps"
Cohesion: 0.07
Nodes (28): with, build-args, cache, cache-from, cache-to, context, exit-code, fetch-depth (+20 more)

### Community 41 - "Account Email Templates"
Cohesion: 0.10
Nodes (23): account_already_exists_message.txt (Account Already Exists Email Body), account_already_exists_subject.txt (Subject: Account already exists), base_message.txt (Base Email Message Layout), frontend_url (Frontend App Link in Emails), Email Signature Block (-- delimiter, email_signature_name, frontend_url), base_notification.txt (Base Security Notification Email), email_added_message.txt (Email Added Notification Body), email_added_subject.txt (Subject: An email address was added to your account) (+15 more)

### Community 42 - "test_storable_text.py"
Cohesion: 0.09
Nodes (15): _is_collection(), _is_mapping(), storable_text(), _client(), _errors(), _nest_dict(), _nest_list(), _post() (+7 more)

### Community 43 - "Session Lifetime Clock Tests"
Cohesion: 0.22
Nodes (15): test_hourly_cap_stops_reset_emails_to_one_address(), test_hourly_cap_stops_verification_emails_to_one_address(), Clock, clock(), _me(), _saved_expiry(), test_a_session_from_before_the_limits_counts_them_from_its_next_use(), test_a_staff_cookie_session_ends_after_the_idle_timeout() (+7 more)

### Community 45 - "Sentry Event Scrubbing"
Cohesion: 0.15
Nodes (14): _as_dict(), _as_items(), _as_pairs(), init_sentry(), _is_dict(), _is_sequence(), _names_a_secret(), _scrub_attributes() (+6 more)

### Community 46 - "Development"
Cohesion: 0.09
Nodes (14): CI, pip-audit dependency audit, ci.yml workflow jobs, Dependabot updates, gitleaks secrets job, Development, Docker development setup, Pre-commit hooks (+6 more)

### Community 47 - "Audit Workflow"
Cohesion: 0.07
Nodes (26): runs-on, steps, timeout-minutes, concurrency, cancel-in-progress, group, jobs, audit (+18 more)

### Community 48 - "Valkey Cache Backend"
Cohesion: 0.15
Nodes (11): ValkeyCache, test_an_outage_is_logged_once_per_interval(), test_counters_find_no_key(), test_deletes_raise_while_valkey_is_down(), test_ping_never_fails_open(), test_rate_limit_bookkeeping_deletes_fail_open(), test_reads_fail_open_as_on_an_empty_cache(), test_the_readiness_ping_does_not_wait_on_a_server_that_just_failed() (+3 more)

### Community 49 - "test_headless_auth.py"
Cohesion: 0.06
Nodes (26): UsersConfig, _has_pending_flow(), _pending_verify_email(), test_a_wrong_reset_code_answers_alike_for_a_known_and_an_unknown_address(), test_admin_preflight_has_no_cors(), test_allauth_preflight_allows_configured_origin(), test_allauth_preflight_rejects_unknown_origin(), test_duplicate_email_signup_prevents_enumeration_and_sends_reset_link() (+18 more)

### Community 50 - "Valkey Test Fixtures"
Cohesion: 0.13
Nodes (9): cache_config(), __new__(), run_prefix(), second_worker(), build(), _server_config(), server_url(), valkey() (+1 more)

### Community 51 - "Valkey Settings Tests"
Cohesion: 0.12
Nodes (19): positive_seconds(), valkey_url(), _cache(), _default_cache(), _key_prefix(), test_a_url_with_credentials_stops_the_settings_import(), test_an_empty_cache_key_prefix_falls_back_to_the_default(), test_build_valkey_cache_keeps_the_password_out_of_the_location() (+11 more)

### Community 52 - "Pagination"
Cohesion: 0.07
Nodes (12): build_api(), CompactJSONRenderer, ContractAPI, DocsOptions, PageNumberIn, PageNumberPagination, create_users(), EmailOut (+4 more)

### Community 53 - "JSON Request Parser"
Cohesion: 0.10
Nodes (11): _finite_float(), JSONParser, _reject_constant(), _parse(), test_a_multipart_body_is_415(), test_an_infinite_number_in_a_body_is_a_parse_error(), test_json_parser_lets_request_data_too_big_through(), test_the_parser_reads_every_finite_json_body_as_written() (+3 more)

### Community 54 - "Valkey Integration Tests"
Cohesion: 0.22
Nodes (13): _close_to(), test_a_write_without_timeout_reaches_the_server_with_a_ttl(), test_add_is_atomic_and_incr_keeps_the_ttl(), test_every_key_the_application_writes_has_a_ttl(), test_readiness_is_503_quickly_when_the_port_is_closed(), test_readiness_is_503_when_the_valkey_user_cannot_write(), test_readiness_is_503_when_valkey_refuses_the_credentials(), test_readiness_is_ok_with_valkey_up() (+5 more)

### Community 55 - "Request ID Middleware"
Cohesion: 0.18
Nodes (8): _run(), view(), test_an_event_sent_during_the_request_carries_its_id(), test_generates_an_id_when_missing(), test_keeps_a_valid_incoming_id(), test_replaces_an_invalid_incoming_id(), test_resets_the_context_after_the_request(), test_resets_the_context_when_the_view_raises()

### Community 56 - "JSON Error View Tests"
Cohesion: 0.15
Nodes (15): ApiJsonErrorMiddleware, _assert_json_error(), test_a_body_allauth_cannot_decode_is_the_json_bad_request(), test_debug_html_errors_on_the_api_become_json(), test_debug_json_errors_do_not_depend_on_the_urlconf_handlers(), test_debug_json_errors_keep_the_cors_and_frame_headers(), test_debug_middleware_leaves_a_json_error_alone(), test_debug_technical_404_outside_the_api_stays_html() (+7 more)

### Community 57 - "Error Format Mapping Tests"
Cohesion: 0.11
Nodes (13): _client(), test_an_application_error_defaults_to_409_and_includes_extra(), raises(), test_application_error_maps_to_its_status_and_code(), raises(), test_django_dict_validation_error_maps_to_400_json(), test_django_permission_denied_keeps_its_message(), test_django_permission_denied_maps_to_permission_denied() (+5 more)

### Community 58 - "Dependabot Config"
Cohesion: 0.08
Nodes (23): default-days, patterns, patterns, patterns, docker-compose, docker-python, github-actions, python (+15 more)

### Community 59 - "AGENTS.md (agent rules)"
Cohesion: 0.12
Nodes (9): Only English Code rule, add-model-endpoint skill, core.models.BaseModel (UUIDv7 public_id, database-clock timestamps), personalize-django-template skill, AGENTS.md (agent rules), scripts/check.sh (lint / test / openapi), Celery (worker, only task core.ping), Valkey (cache, cached_db sessions, throttle state, Celery broker) (+1 more)

### Community 60 - "Session List Tests"
Cohesion: 0.15
Nodes (12): Migration, Migration, user_sign_out(), _admin_client(), _recorded(), _staff(), test_a_cookie_session_is_recorded_for_its_own_user_not_a_token_sent_with_it(), test_a_recorded_cookie_session_costs_no_query_afterwards() (+4 more)

### Community 61 - "Health Probe Tests"
Cohesion: 0.17
Nodes (13): test_head_answers_each_probe_as_get_does_without_the_body(), test_health_cache_unavailable(), test_health_database_unavailable(), fail_cursor(), test_health_ignores_disallowed_host(), test_health_is_strict_while_the_cache_fails_open(), test_health_ok(), test_health_rejects_non_get_as_plain_text() (+5 more)

### Community 62 - "Publish Workflow Build"
Cohesion: 0.09
Nodes (23): with, build-args, cache, context, cosign-release, create-storage-record, exit-code, file (+15 more)

### Community 63 - "re"
Cohesion: 0.25
Nodes (12): _assert_notification(), _code(), _password_change_notice(), _reauthenticated_client(), test_a_password_change_is_announced(), test_a_password_reset_is_announced(), test_a_takeover_through_a_new_primary_address_reaches_the_old_one(), test_a_verified_new_address_is_announced_to_the_primary_address() (+4 more)

### Community 64 - "Prod Compose Dependencies"
Cohesion: 0.10
Nodes (22): cap_drop, command, depends_on, env_file, image, init, mem_limit, pids_limit (+14 more)

### Community 65 - "env_reference.py"
Cohesion: 0.05
Nodes (40): Argon2PasswordHasher, _cost(), test_a_hash_from_djangos_argon2_verifies_with_the_template_hasher(), test_a_new_password_is_hashed_with_the_template_hasher(), test_a_pbkdf2_hash_from_djangos_default_settings_still_verifies(), test_the_hasher_hashes_with_the_cost_from_settings(), append_only_trigger() migration helper, AppendOnlyAdmin (+32 more)

### Community 66 - "re"
Cohesion: 0.27
Nodes (6): test_the_code_is_refused_after_ten_minutes(), test_the_code_signs_the_account_in_until_ten_minutes(), _verify_after(), _documented_dump(), test_the_dump_leaves_out_the_rows_of_every_table_with_session_keys(), test_a_stopping_worker_finishes_its_tasks_before_docker_kills_it()

### Community 67 - "Secret Key Rotation Tests"
Cohesion: 0.16
Nodes (10): test_totp_and_recovery_code_routes_are_not_mounted(), test_a_staff_token_opens_the_docs_next_to_another_users_session(), test_a_superuser_without_staff_opens_the_docs(), test_the_published_name_example_is_accepted_and_stored(), session_token(), test_a_repeated_parameter_is_validated_by_its_last_value(), test_a_repeated_parameter_takes_its_last_value(), _me() (+2 more)

### Community 69 - "base.py"
Cohesion: 0.12
Nodes (7): build_headless_frontend_urls(), LoggerConfig, LoggingConfig, Mailer, MailerOptions, Storage, test_headless_frontend_urls_drop_a_trailing_slash()

### Community 70 - "User Admin Forms"
Cohesion: 0.19
Nodes (6): _clean_unique_email(), UserAdminCreationForm, Meta, _creation_form(), _email_error_codes(), TestUserAdminCreationForm

### Community 71 - "Session End Race"
Cohesion: 0.27
Nodes (6): _end_from_the_session_list(), _request_me(), test_a_copy_cached_after_the_commit_from_a_read_before_it_is_dropped(), test_a_request_before_the_commit_cannot_bring_an_ended_session_back(), race(), _two_sessions()

### Community 72 - "adapters.py"
Cohesion: 0.06
Nodes (10): AccountAdapter, HeadlessAdapter, HeadlessUser, _log_send_failure(), _regular_flags(), _superuser_flags(), UserManager, test_the_adapter_stores_and_finds_no_phone() (+2 more)

### Community 73 - "test_production_valkey_guard.py"
Cohesion: 0.12
Nodes (18): _assert_rejected(), test_a_plain_connection_outside_the_private_network_is_refused(), test_example_password_is_rejected(), test_missing_password_is_rejected(), test_password_that_would_break_valkey_conf_is_rejected(), test_production_does_not_start_without_valkey_settings(), test_production_module_calls_the_valkey_guard(), test_production_refuses_a_quote_in_the_valkey_password() (+10 more)

### Community 74 - "Users OpenAPI Tests"
Cohesion: 0.20
Nodes (17): _codes(), _schema(), test_cookie_auth_documents_both_cookie_names(), test_list_page_parameter_is_integer(), test_me_documents_401_but_not_404_or_400(), test_patch_body_is_published_with_additional_properties_false(), test_path_parameter_is_id_with_uuid_format(), test_request_bodies_are_json_except_file_uploads() (+9 more)

### Community 75 - "Client IP Resolution"
Cohesion: 0.15
Nodes (9): get_client_ip(), test_a_throttle_taken_straight_from_ninja_finds_the_same_client(), _forwarded_chains(), _request(), test_a_header_without_an_address_falls_back_to_remote_addr(), test_axes_uses_the_shared_client_ip_rule(), test_outside_production_a_forwarded_header_does_not_count(), test_what_the_client_writes_before_the_trusted_hops_does_not_count() (+1 more)

### Community 76 - "OpenAPI Conformance Properties"
Cohesion: 0.12
Nodes (3): api_schema(), caller_token(), test_every_operation_matches_the_contract()

### Community 77 - "JSON Error Pages"
Cohesion: 0.26
Nodes (8): staff_docs_required(), wrapped(), bad_request(), json_error(), page_not_found(), permission_denied(), server_error(), test_errors_built_outside_ninja_are_compact_utf8_json()

### Community 78 - "Content Negotiation Routing"
Cohesion: 0.17
Nodes (9): _covers(), _is_acceptable(), _is_zero_weight(), _openapi_schema(), _Operations, _operations_by_route(), _precedence(), _refuses_only_its_variant() (+1 more)

### Community 79 - "JSON Log Formatter"
Cohesion: 0.16
Nodes (9): AccessJsonFormatter, JsonFormatter, _unescape(), _record(), test_a_json_line_written_inside_a_task_names_the_task(), test_the_arguments_celery_attaches_to_its_lines_never_reach_the_log(), test_json_formatter_includes_the_process_and_the_stack(), test_json_formatter_includes_the_traceback() (+1 more)

### Community 80 - "Schema Tests"
Cohesion: 0.35
Nodes (7): test_the_docs_page_carries_the_csrf_token_of_the_staff_session(), test_the_docs_page_refuses_an_accept_it_cannot_produce(), test_the_route_allows_get_head_and_options_only(), test_the_route_is_staff_only_by_session(), test_the_route_is_staff_only_by_x_session_token(), test_the_schema_is_the_committed_contract_as_json(), test_the_schema_refuses_an_accept_it_cannot_produce()

### Community 81 - "test_csrf_and_credentials.py"
Cohesion: 0.26
Nodes (14): _assert_401(), _csrf_client(), _csrf_token(), test_a_bad_token_falls_back_to_the_session_cookie_and_its_csrf_token(), test_a_live_session_of_a_deactivated_staff_member_is_no_credential(), test_a_session_cookie_without_the_csrf_token_is_a_json_403(), test_a_session_cookie_writes_with_the_csrf_token(), test_a_session_of_a_user_who_is_not_staff_is_no_credential() (+6 more)

### Community 82 - "Setup Python CI Action"
Cohesion: 0.11
Nodes (18): description, inputs, install-dependencies, default, description, name, runs, steps (+10 more)

### Community 83 - "test_http_error_codes.py"
Cohesion: 0.27
Nodes (6): _answer(), _client(), test_a_401_http_error_asks_for_the_session_token(), test_a_status_without_one_registered_code_answers_error(), test_an_http_error_answers_the_code_of_its_status(), test_ninja_s_auth_errors_answer_their_own_code()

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
Cohesion: 0.18
Nodes (13): assert_production_hsts(), silenced_hsts_system_checks(), _check_deploy(), test_both_flags_on_silences_nothing(), test_check_deploy_passes_in_ci_like_env(), test_check_deploy_passes_with_default_hsts(), test_check_deploy_passes_with_one_year_and_flags_off(), test_defaults_silence_both_flag_checks() (+5 more)

### Community 90 - "Cache Circuit Breaker Tests"
Cohesion: 0.18
Nodes (8): Breaker, breaker_for(), _Server, test_a_retry_that_fails_waits_again(), test_after_a_failure_calls_fail_at_once_until_one_retries(), test_an_error_valkey_answered_with_is_not_an_outage(), test_once_valkey_answers_again_calls_run_side_by_side(), test_only_one_call_retries_while_the_others_fail_at_once()

### Community 91 - "Session Store"
Cohesion: 0.14
Nodes (10): _is_well_formed(), SessionStore, outage_session_token(), test_a_cached_session_opens_without_the_database(), test_a_key_as_long_as_the_session_column_still_opens_its_session(), test_a_logout_that_fails_during_an_outage_changes_nothing(), test_a_password_change_that_fails_during_an_outage_changes_nothing(), test_a_session_whose_cached_copy_cannot_be_deleted_keeps_its_row() (+2 more)

### Community 92 - "Allauth Methods Tests"
Cohesion: 0.17
Nodes (10): _function_view(), _login(), _session(), test_a_function_view_under_allauth_keeps_its_own_method_checks(), test_a_login_with_another_method_is_405_whatever_the_password(), test_a_login_with_another_method_is_no_failed_login(), test_a_phone_method_allauth_does_not_handle_is_405(), test_head_answers_as_the_get() (+2 more)

### Community 93 - "Outbox & Background Report Recipe"
Cohesion: 0.14
Nodes (14): report_build(), report_fail(), report_generate task (reports.generate), report_request(), ReportRun, TRANSIENT_ERRORS, send_rendered_email task (users.send_rendered_email), CELERY_BEAT_SCHEDULE orders-outbox-sweep (every 60s) (+6 more)

### Community 94 - "http/test_csp.py"
Cohesion: 0.33
Nodes (5): _policy(), test_admin_login_is_served_with_the_policy(), test_admin_pages_run_no_inline_script(), test_admin_styles_load_only_with_the_request_nonce(), test_swagger_init_script_is_a_static_file()

### Community 95 - "test_celery_worker.py"
Cohesion: 0.05
Nodes (24): keep_alive(), LifetimeSessionTokenStrategy, rekey_password_hash(), SessionLifetimeMiddleware, SessionRecordMiddleware, start_clock(), start_clock_on_login(), holds_for() (+16 more)

### Community 97 - "User"
Cohesion: 0.07
Nodes (15): _UserService, User, Meta, user_primary_email_sync(), _addresses(), test_a_user_without_addresses_gets_a_primary_verified_one(), test_an_existing_secondary_address_is_promoted_as_it_is(), test_another_primary_address_is_replaced() (+7 more)

### Community 98 - "Admin Lockout Tests"
Cohesion: 0.32
Nodes (12): _admin_login(), _fail_admin_logins(), _logged_in(), staff(), _staff(), test_a_lockout_holds_one_username_from_one_ip_only(), test_admin_lockout_does_not_block_headless_login(), test_admin_login_locks_after_failure_limit() (+4 more)

### Community 99 - "test_production_argon2_guard.py"
Cohesion: 0.33
Nodes (5): assert_production_argon2(), test_a_cost_below_every_minimum_is_refused(), test_each_owasp_minimum_is_accepted(), test_every_lane_needs_eight_kib_of_memory(), test_production_refuses_a_weak_argon2_cost_at_startup()

### Community 100 - "Query Budget Tests"
Cohesion: 0.23
Nodes (10): budget_user(), test_admin_change_view_query_count_does_not_grow_with_users(), test_admin_changelist_query_count_does_not_grow_with_users(), test_detail_budget(), test_list_budget(), test_list_query_count_does_not_grow_with_other_users(), test_login_budget(), test_me_budget() (+2 more)

### Community 101 - "production_imports.py"
Cohesion: 0.20
Nodes (8): _app_modules(), _dotted_path_imports(), _imports_by_path(), _load_time_imports(), _missing_from_production(), problems(), _production_settings(), _strings()

### Community 102 - "Validation Field Mapping"
Cohesion: 0.15
Nodes (13): _add(), _branch(), _code_and_detail(), _django_validation_fields(), _error_path(), _field_item(), FieldError, FieldTree (+5 more)

### Community 103 - "ApplicationError Tests"
Cohesion: 0.16
Nodes (12): application_error_body(), error_body(), ErrorBody, protected_error_body(), validation_error_body(), ValidationErrorBody, ApplicationError, test_a_business_rule_never_answers_400() (+4 more)

### Community 104 - "Allauth Method Middleware"
Cohesion: 0.20
Nodes (3): AllauthMethodMiddleware, allowed_methods(), _view_class()

### Community 105 - "Sentry Tracing Tests"
Cohesion: 0.12
Nodes (13): _diff_paths(), test_production_schema_differs_only_by_allow_list(), run_python(), test_production_mounts_the_schema_but_no_swagger_page(), test_the_test_settings_mount_both(), test_a_beat_schedule_opens_no_sentry_cron_monitor(), test_a_failed_request_sends_sentry_neither_who_nor_where_the_client_is(), test_a_traced_cache_read_sends_sentry_no_cache_key() (+5 more)

### Community 106 - "Prod Postgres Service"
Cohesion: 0.12
Nodes (17): POSTGRES_DB, POSTGRES_PASSWORD, POSTGRES_USER, cap_drop, command, environment, image, mem_limit (+9 more)

### Community 107 - "test_error_rollback.py"
Cohesion: 0.31
Nodes (4): _client(), write_then_fail(), _post_inside_a_request_transaction(), test_a_handled_error_rolls_back_with_atomic_requests()

### Community 108 - "test_access_denied_events.py"
Cohesion: 0.54
Nodes (5): _denials(), test_a_refusal_before_authentication_names_no_account(), test_a_user_refused_the_staff_docs_is_logged_by_public_id(), test_an_anonymous_csrf_failure_is_logged_without_an_account(), test_other_refusals_are_not_permission_denied_events()

### Community 109 - "CI Job Steps"
Cohesion: 0.18
Nodes (17): steps, steps, GITLEAKS_SHA256, GITLEAKS_VERSION, OASDIFF_SHA256, OASDIFF_VERSION, SKIP, VALKEY_CONTAINER (+9 more)

### Community 110 - "test_session_admin.py"
Cohesion: 0.33
Nodes (7): _row(), _signed_in(), test_a_search_finds_the_sessions(), test_a_session_is_not_added_or_changed_in_the_admin(), test_deleting_a_session_ends_it(), test_deleting_selected_sessions_ends_them(), test_only_a_superuser_ends_a_session_here()

### Community 111 - "Typing"
Cohesion: 0.05
Nodes (21): UserAdminChangeForm, Meta, Command, Options, _rehearse(), _without_sessions(), UserQuerySet, user_scrub_admin_history() (+13 more)

### Community 112 - "Bruno Collection Config"
Cohesion: 0.12
Nodes (15): key, placement, type, value, ignore, presets, bundled, extensions (+7 more)

### Community 115 - "CI Service Containers"
Cohesion: 0.13
Nodes (16): runs-on, services, timeout-minutes, VALKEY_EXTRA_FLAGS, VALKEYCLI_AUTH, docker, image, options (+8 more)

### Community 116 - "test_modules.py"
Cohesion: 0.38
Nodes (3): _is_test_module(), problems(), _tests()

### Community 117 - "DECISIONS.md"
Cohesion: 0.09
Nodes (9): maintain-django-template skill, Dependabot (weekly update proposals), oasdiff-levels.txt (oasdiff severity overrides), mypy with the django-stubs plugin, oasdiff (OpenAPI breaking-change detector), pyrefly (strict on the API scope), ty (whole-repository type checker), GitHub Actions CI (secrets scan, lint, API contract, tests, image smoke test, audit) (+1 more)

### Community 118 - "ContextWordsValidator"
Cohesion: 0.23
Nodes (5): ContextWordsValidator, _fold(), test_a_password_with_a_context_word_is_refused(), test_the_words_come_from_the_setting_by_default(), test_words_shorter_than_four_characters_are_ignored()

### Community 119 - "workflow_permissions.py"
Cohesion: 0.48
Nodes (4): problems(), _problems(), _triggers(), _writes()

### Community 121 - "test_uploads_settings.py"
Cohesion: 0.12
Nodes (12): token_for(), verify_email(), _expected_codes(), _operations(), _query(), test_every_operation_declares_the_shared_error_responses(), test_statuses_seen_at_runtime_are_declared(), _form_with_files() (+4 more)

### Community 122 - "Prod Valkey Service"
Cohesion: 0.13
Nodes (15): VALKEY_MAXMEMORY, VALKEY_PASSWORD, valkey, cap_drop, command, environment, image, mem_limit (+7 more)

### Community 125 - "Bruno Update Me"
Cohesion: 0.14
Nodes (13): data, type, http, auth, body, method, url, info (+5 more)

### Community 126 - "Bruno Update User"
Cohesion: 0.14
Nodes (13): data, type, http, auth, body, method, url, info (+5 more)

### Community 127 - "Bruno End Session"
Cohesion: 0.14
Nodes (13): data, type, http, auth, body, method, url, info (+5 more)

### Community 128 - "test_email_claims.py"
Cohesion: 0.33
Nodes (6): email_release_unverified_claims(), _claimant(), test_an_account_in_use_keeps_its_claim(), test_an_account_that_claimed_another_address_is_left_alone(), test_an_account_with_a_verified_address_keeps_its_claim(), test_the_claim_is_matched_whatever_the_case()

### Community 129 - "Negotiation Property Tests"
Cohesion: 0.16
Nodes (5): _acceptable_to(), _member(), _takes_it_above_zero(), test_the_media_type_with_q_0_is_not_acceptable(), test_the_table_of_accept_headers()

### Community 130 - "Sentry Task Failure Tests"
Cohesion: 0.15
Nodes (9): failed_task_event(), failed_task_run(), _span(), test_a_failed_task_reports_the_request_id_of_its_caller(), test_a_failed_task_sends_no_secret_to_sentry(), test_an_error_log_line_is_its_own_scrubbed_event(), test_an_event_names_the_environment_and_release_production_sets(), test_log_records_reach_sentry_only_as_scrubbed_breadcrumbs() (+1 more)

### Community 131 - "UserFactory"
Cohesion: 0.11
Nodes (20): UserFactory, Meta, _assert_headless_body(), _signup(), _signup_and_verify(), _subject(), test_add_email_uses_distinct_copy_not_the_signup_wording(), test_already_exists_email_uses_the_project_copy() (+12 more)

### Community 132 - "ClientResponse"
Cohesion: 0.09
Nodes (14): anonymized_email(), _make_primary(), _owner_verifies(), _refuse_the_claimed_address(), _sign_up_without_verifying(), test_a_primary_address_an_account_in_use_signs_in_with_is_refused_whole(), test_an_integrity_error_of_another_constraint_is_not_answered_as_email_taken(), test_an_unused_account_that_claimed_the_address_is_anonymized() (+6 more)

### Community 134 - "Prod Celery Worker Service"
Cohesion: 0.15
Nodes (13): cap_drop, command, env_file, image, init, mem_limit, pids_limit, read_only (+5 more)

### Community 135 - "Prod Django Service"
Cohesion: 0.15
Nodes (13): cap_drop, env_file, image, init, mem_limit, pids_limit, ports, read_only (+5 more)

### Community 136 - "Bruno & Auth Flow Docs"
Cohesion: 0.08
Nodes (11): Template placeholders (project, Project, project-name, example.com, project_db, admin@example.com), Bruno collection (manual API requests), README.md: Agentic Django, django-allauth (headless mode), Django Ninja (OpenAPI 3.1 JSON API), HackSoft Django Styleguide, Mailpit (development email), Password change and password reset by code (+3 more)

### Community 138 - "logging"
Cohesion: 0.11
Nodes (7): _OnCommitErrors, unchecked_on_commit_errors(), _record(), test_json_log_lines_carry_the_release(), test_release_comes_from_the_environment(), on_starting(), SkipHealthAccessLog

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

### Community 158 - "audit_log_record"
Cohesion: 0.47
Nodes (5): Actor (dataclass), audit_actor(), audit_log_record(), AuditedAdmin, UserAdmin.deactivate_users (audited action)

### Community 159 - "Dev Compose Build"
Cohesion: 0.29
Nodes (11): HOST_GID, HOST_UID, args, context, dockerfile, build, build, build (+3 more)

### Community 160 - "Request Types Recipe"
Cohesion: 0.16
Nodes (14): 202 Accepted + Location polling, _report_url(), ReportRunIn, ReportRunOut, reports_create (POST /api/v1/reports/, 202), _as_utc(), DATE_TIME_PATTERN, _hyphenated_uuid() (+6 more)

### Community 161 - "CI Workflow Triggers"
Cohesion: 0.18
Nodes (10): concurrency, cancel-in-progress, group, name, on, pull_request, push, permissions (+2 more)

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

### Community 175 - "user_visible"
Cohesion: 0.14
Nodes (9): user_list(), user_public_id_by_email(), user_visible(), test_an_address_typed_differently_names_the_same_account(), test_another_users_id_does_not_exist_for_the_requester(), test_the_requester_sees_themselves(), User profile endpoints (GET/PATCH /api/v1/users/me/, user list, lookup by public id), _is_indexed() (+1 more)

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

### Community 188 - "Phone Login Tests"
Cohesion: 0.46
Nodes (6): _call(), test_a_user_has_no_phone(), test_adding_a_phone_is_refused_with_400(), test_anonymous_phone_management(), test_verification_without_a_pending_flow_is_409(), _token()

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

### Community 195 - "checks/__init__.py"
Cohesion: 0.18
Nodes (8): _function_violations(), _import_violations(), problems(), _block(), _directives(), _lines(), problems(), _sample()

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
Cohesion: 0.25
Nodes (7): exclude, args, id, repos, hooks, repo, rev

### Community 215 - "Closed Request Bodies"
Cohesion: 0.53
Nodes (3): _open_objects(), _request_body_problems(), test_every_published_request_body_is_closed()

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

### Community 228 - "HealthCheckMiddleware"
Cohesion: 0.17
Nodes (3): HealthCheckMiddleware, _plain_text(), test_health_skips_ssl_redirect()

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
- **30 isolated node(s):** `project`, `DJANGO_SETTINGS_MODULE`, `Docker development setup`, `Pre-commit hooks`, `Development without Docker` (+25 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 1458 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **50 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Typing` connect `Typing` to `http`, `log_in`, `test_mail.py`, `Valkey & Local Settings Guards`, `Environment Settings Loader`, `Production Settings Tests`, `Production Settings Guards`, `API Throttling Tests`, `Logging & Request ID Filter`, `Negative Path HTTP Tests`, `Database Settings Tests`, `test_rest_conventions.py`, `Celery Task Logging`, `Background Task Enqueueing`, `django_http`, `Valkey Cache Backend Tests`, `Docker Compose Tests`, `api/views.py`, `User Deactivation Service`, `Shared Test Fixtures`, `Validation Error Shape`, `Security Event Signals`, `Allauth Route Contract`, `Hard Delete & Anonymize Tests`, `Password Validation`, `type_checker_scopes.py`, `django_urls`, `test_emails.py`, `Sentry Scrubbing Tests`, `NEXT-STEPS.md (post-copy checklist)`, `Cookbook Recipes Index`, `test_storable_text.py`, `Session Lifetime Clock Tests`, `Sentry Event Scrubbing`, `Development`, `test_headless_auth.py`, `Valkey Test Fixtures`, `Valkey Settings Tests`, `Pagination`, `JSON Request Parser`, `Valkey Integration Tests`, `Request ID Middleware`, `JSON Error View Tests`, `AGENTS.md (agent rules)`, `Session List Tests`, `Health Probe Tests`, `re`, `env_reference.py`, `re`, `API Conventions Docs`, `base.py`, `Session End Race`, `adapters.py`, `test_production_valkey_guard.py`, `Client IP Resolution`, `OpenAPI Conformance Properties`, `Content Negotiation Routing`, `test_csrf_and_credentials.py`, `HSTS Production Guard`, `Allauth Methods Tests`, `http/test_csp.py`, `test_celery_worker.py`, `User`, `Admin Lockout Tests`, `Query Budget Tests`, `production_imports.py`, `Validation Field Mapping`, `ApplicationError Tests`, `Allauth Method Middleware`, `test_modules.py`, `DECISIONS.md`, `test_uploads_settings.py`, `users/views.py`, `test_email_claims.py`, `Negotiation Property Tests`, `UserFactory`, `ClientResponse`, `Bruno & Auth Flow Docs`, `logging`, `Operation Media Types`, `Debug Settings Filter`, `Public APIs Check`, `API Contract Middleware`, `Not Acceptable Tests`, `API Cookie Auth Typing`, `user_visible`, `CORS Tests`, `Phone Login Tests`, `Access Denied Middleware`, `Email Claim Squatting`, `JSON Parser HTTP Tests`, `Closed Request Bodies`?**
  _High betweenness centrality (0.251) - this node is a cross-community bridge._
- **Are the 137 inferred relationships involving `User` (e.g. with `Domain invariants (email unique case-insensitively, users never deleted, public_id as API identifier)` and `UserAdmin`) actually correct?**
  _`User` has 137 INFERRED edges - model-reasoned connections that need verification._
- **What connects `project`, `DJANGO_SETTINGS_MODULE`, `Docker development setup` to the rest of the system?**
  _30 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `http` be split into smaller, more focused modules?**
  _Cohesion score 0.053208137715179966 - nodes in this community are weakly interconnected._
- **Why does `User` connect `User` to `http`, `log_in`, `test_mail.py`, `API Throttling Tests`, `test_user_anonymize.py`, `User Admin Permission Tests`, `Users API View Tests`, `Negative Path HTTP Tests`, `User & Email Admin`, `Users API Views`, `test_rest_conventions.py`, `django_http`, `Valkey Cache Backend Tests`, `api/views.py`, `User Deactivation Service`, `Shared Test Fixtures`, `verified_user`, `Allauth Route Contract`, `Hard Delete & Anonymize Tests`, `test_emails.py`, `Cookbook Recipes Index`, `test_storable_text.py`, `test_headless_auth.py`, `Pagination`, `Error Format Mapping Tests`, `AGENTS.md (agent rules)`, `Session List Tests`, `Secret Key Rotation Tests`, `API Conventions Docs`, `User Admin Forms`, `adapters.py`, `OpenAPI Conformance Properties`, `test_csrf_and_credentials.py`, `Session Store`, `http/test_csp.py`, `Admin Lockout Tests`, `Query Budget Tests`, `test_error_rollback.py`, `test_access_denied_events.py`, `Typing`, `_staff_with_view_user`, `test_uploads_settings.py`, `test_email_claims.py`, `UserFactory`, `ClientResponse`, `API Cookie Auth Typing`, `user_visible`?**
  _High betweenness centrality (0.081) - this node is a cross-community bridge._
- **Are the 2 inferred relationships involving `verified_user()` (e.g. with `User` and `UserFactory`) actually correct?**
  _`verified_user()` has 2 INFERRED edges - model-reasoned connections that need verification._

### Low-confidence Hints
_AMBIGUOUS edges — the extractor was unsure. Verify before acting on these._

- **What is the exact relationship between `account_already_exists_message.txt (Account Already Exists Email Body)` and `Password Reset by Emailed Code`?**
  _Edge tagged AMBIGUOUS (relation: conceptually_related_to) - confidence is low._