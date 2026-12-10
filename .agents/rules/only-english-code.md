# Only English code

Everything in the repository is English: identifiers, routes, database objects, comments, docstrings, log and error messages, migration names, commit messages, config files, `README.md`, `AGENTS.md`, `docs/`, `bruno/` and `.agents/`. No i18n: no `gettext_lazy`, translation files or `LocaleMiddleware`.

The conversation with the user and planning notes may use any language.

When the user names a domain concept in another language, translate it yourself into an English identifier, without asking and without a glossary. Follow existing models: short PascalCase types, snake_case fields, no `Model` or `Data` filler. "documentos casa" becomes `HouseDocument`. If several fit, pick one, use it consistently, and mention it in the report.
