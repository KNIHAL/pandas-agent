"""Saved data-source connections (Postgres, Stripe, Notion, ...).

`CONNECTION_TYPES` is the catalog of what can be connected and which fields each one
needs; the UI renders its forms from it, so adding a type is one entry here.
`ConnectionManager` validates a form, builds the connector, proves it can connect,
saves it and registers it, so the agent can query it like the CSV and Excel files.

CSV and Excel are not here: they come from the data folder (see data_files.py).
Only one connection per type is kept, because the dataset registry is keyed by the
connector name.
"""
from __future__ import annotations

import importlib
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from connectors.base import Connector
from connectors.registry import DatasetRegistry
from settings import ConnectionNotFoundError, SettingsRepository

logger = logging.getLogger("desktop_runtime")

#: Returned instead of a stored secret. Sending it back on edit means "keep the stored value".
MASK = "********"

FieldKind = Literal["text", "secret", "path", "select"]


class ConnectionSetupError(Exception):
    """A form that cannot be saved. `status_code` is what the API should answer with."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


@dataclass(frozen=True)
class Field:
    name: str  # also the connector's constructor argument
    label: str
    kind: FieldKind = "text"
    required: bool = True
    default: str | None = None
    help: str | None = None
    options: tuple[str, ...] | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "label": self.label,
            "kind": self.kind,
            "required": self.required,
            "default": self.default,
            "help": self.help,
            "options": list(self.options) if self.options else None,
        }


@dataclass(frozen=True)
class ConnectionType:
    id: str  # equals the connector's `name`
    label: str
    description: str
    module: str
    class_name: str
    fields: tuple[Field, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "label": self.label,
            "description": self.description,
            "fields": [f.to_dict() for f in self.fields],
        }

    def clean_params(self, raw: dict[str, Any], existing: dict[str, str]) -> dict[str, str]:
        """Validate a submitted form. Secrets sent back empty or as MASK keep their stored value."""
        cleaned: dict[str, str] = {}
        for f in self.fields:
            value = str(raw.get(f.name) or "").strip()
            if f.kind == "secret" and value in ("", MASK):
                value = existing.get(f.name, "")
            if not value and f.default:
                value = f.default
            if not value:
                if f.required:
                    raise ConnectionSetupError(f"'{f.label}' is required.")
                continue
            if f.kind == "select" and f.options and value not in f.options:
                raise ConnectionSetupError(f"'{f.label}' must be one of: {', '.join(f.options)}.")
            if f.kind == "path":
                path = Path(value).expanduser()
                if not path.is_file():
                    raise ConnectionSetupError(f"File not found for '{f.label}': {value}")
                value = str(path)
            cleaned[f.name] = value
        return cleaned

    def mask(self, params: dict[str, str]) -> dict[str, str]:
        secrets = {f.name for f in self.fields if f.kind == "secret"}
        return {k: (MASK if k in secrets and v else v) for k, v in params.items()}

    def secret_values(self, params: dict[str, str]) -> list[str]:
        return [v for f in self.fields if f.kind == "secret" and len(v := params.get(f.name, "")) >= 4]


def _fields(*specs: Field) -> tuple[Field, ...]:
    return specs


def _sa_file(label: str = "Service account JSON file") -> Field:
    return Field("service_account_json_path", label, "path", help="Path to the key file downloaded from Google Cloud.")


CONNECTION_TYPES: dict[str, ConnectionType] = {
    t.id: t
    for t in (
        ConnectionType(
            "postgres", "PostgreSQL", "Query tables in a Postgres database.",
            "connectors.postgres_connector", "PostgresConnector",
            _fields(
                Field("connection_string", "Connection string", "secret",
                      help="SQLAlchemy URL, e.g. postgresql+psycopg2://user:password@host:5432/dbname"),
                Field("schema", "Schema", required=False, default="public"),
            ),
        ),
        ConnectionType(
            "mysql", "MySQL", "Query tables in a MySQL database.",
            "connectors.mysql_connector", "MySQLConnector",
            _fields(
                Field("connection_string", "Connection string", "secret",
                      help="SQLAlchemy URL, e.g. mysql+pymysql://user:password@host:3306/dbname"),
            ),
        ),
        ConnectionType(
            "snowflake", "Snowflake", "Query tables in a Snowflake warehouse.",
            "connectors.snowflake_connector", "SnowflakeConnector",
            _fields(
                Field("account", "Account", help="e.g. xy12345.eu-west-1"),
                Field("user", "User"),
                Field("password", "Password", "secret"),
                Field("warehouse", "Warehouse"),
                Field("database", "Database"),
                Field("schema", "Schema", required=False, default="PUBLIC"),
                Field("role", "Role", required=False),
            ),
        ),
        ConnectionType(
            "bigquery", "BigQuery", "Read tables from a BigQuery dataset.",
            "connectors.bigquery_connector", "BigQueryConnector",
            _fields(_sa_file(), Field("project_id", "Project ID"), Field("dataset_id", "Dataset ID")),
        ),
        ConnectionType(
            "ga4", "Google Analytics 4", "Pull reports from a GA4 property.",
            "connectors.ga4_connector", "GA4Connector",
            _fields(_sa_file(), Field("property_id", "Property ID")),
        ),
        ConnectionType(
            "google_drive", "Google Drive", "Read files from a Drive folder.",
            "connectors.google_drive_connector", "GoogleDriveConnector",
            _fields(_sa_file(), Field("folder_id", "Folder ID")),
        ),
        ConnectionType(
            "hubspot", "HubSpot", "Contacts, companies and deals.",
            "connectors.hubspot_connector", "HubSpotConnector",
            _fields(Field("access_token", "Private app access token", "secret")),
        ),
        ConnectionType(
            "mixpanel", "Mixpanel", "Product analytics events.",
            "connectors.mixpanel_connector", "MixpanelConnector",
            _fields(
                Field("service_account_username", "Service account username"),
                Field("service_account_secret", "Service account secret", "secret"),
                Field("project_id", "Project ID"),
            ),
        ),
        ConnectionType(
            "notion", "Notion", "Read Notion databases.",
            "connectors.notion_connector", "NotionConnector",
            _fields(Field("api_token", "Integration token", "secret")),
        ),
        ConnectionType(
            "quickbooks", "QuickBooks", "Accounting data from QuickBooks Online.",
            "connectors.quickbooks_connector", "QuickBooksConnector",
            _fields(
                Field("access_token", "Access token", "secret"),
                Field("realm_id", "Company (realm) ID"),
                Field("environment", "Environment", "select", required=False, default="sandbox",
                      options=("sandbox", "production")),
            ),
        ),
        ConnectionType(
            "salesforce", "Salesforce", "Objects from a Salesforce org.",
            "connectors.salesforce_connector", "SalesforceConnector",
            _fields(
                Field("username", "Username"),
                Field("password", "Password", "secret"),
                Field("security_token", "Security token", "secret"),
                Field("client_id", "Client ID"),
                Field("client_secret", "Client secret", "secret"),
                Field("login_url", "Login URL", required=False, default="https://login.salesforce.com"),
            ),
        ),
        ConnectionType(
            "shopify", "Shopify", "Orders, products and customers.",
            "connectors.shopify_connector", "ShopifyConnector",
            _fields(
                Field("shop", "Shop name", help="The part before .myshopify.com"),
                Field("access_token", "Admin API access token", "secret"),
            ),
        ),
        ConnectionType(
            "slack", "Slack", "Channels and messages.",
            "connectors.slack_connector", "SlackConnector",
            _fields(Field("bot_token", "Bot token", "secret", help="Starts with xoxb-")),
        ),
        ConnectionType(
            "stripe", "Stripe", "Payments, customers and subscriptions.",
            "connectors.stripe_connector", "StripeConnector",
            _fields(Field("secret_key", "Secret key", "secret", help="Use a restricted, read-only key.")),
        ),
        ConnectionType(
            "teams", "Microsoft Teams", "Teams channels and messages.",
            "connectors.teams_connector", "TeamsConnector",
            _fields(
                Field("tenant_id", "Tenant ID"),
                Field("client_id", "Client ID"),
                Field("client_secret", "Client secret", "secret"),
            ),
        ),
        ConnectionType(
            "woocommerce", "WooCommerce", "Orders and products from a WooCommerce store.",
            "connectors.woocommerce_connector", "WooCommerceConnector",
            _fields(
                Field("site_url", "Site URL", help="e.g. https://shop.example.com"),
                Field("consumer_key", "Consumer key", "secret"),
                Field("consumer_secret", "Consumer secret", "secret"),
            ),
        ),
    )
}


class ConnectionManager:
    """Validates, tests, saves and registers connections."""

    def __init__(
        self,
        registry: DatasetRegistry,
        repo: SettingsRepository,
        types: dict[str, ConnectionType] | None = None,
    ) -> None:
        self._registry = registry
        self._repo = repo
        self._types = types if types is not None else CONNECTION_TYPES
        # type id -> (state, message); state is "connected" or "error". Saved connections
        # that were not checked yet read as "connecting".
        self._status: dict[str, tuple[str, str | None]] = {}

    # -- reading -----------------------------------------------------------------

    def types(self) -> list[dict[str, Any]]:
        return [t.to_dict() for t in self._types.values()]

    def list(self) -> list[dict[str, Any]]:
        entries = []
        for saved in self._repo.list_connections():
            if saved["type"] in self._types:
                entries.append(self._entry(self._types[saved["type"]], saved["params"]))
        return entries

    # -- changing ------------------------------------------------------------------

    def save(self, type_id: str, raw_params: dict[str, Any]) -> dict[str, Any]:
        """Check the form, prove it can connect, then save and register it."""
        ctype = self._type(type_id)
        params = ctype.clean_params(raw_params, self._saved_params(type_id))
        connector = self._connect(ctype, params)
        self._repo.save_connection(type_id, params)
        self._registry.register_connector(connector)
        self._status[type_id] = ("connected", None)
        return self._entry(ctype, params)

    def test(self, type_id: str) -> dict[str, Any]:
        """Re-check a saved connection (and re-register it when it works)."""
        ctype = self._type(type_id)
        try:
            saved = self._repo.get_connection(type_id)
        except ConnectionNotFoundError as exc:
            raise ConnectionSetupError(str(exc), 404) from exc
        try:
            connector = self._connect(ctype, saved["params"])
        except ConnectionSetupError as exc:
            self._status[type_id] = ("error", exc.message)
            return {"ok": False, "message": exc.message}
        self._registry.register_connector(connector)
        self._status[type_id] = ("connected", None)
        return {"ok": True, "message": None}

    def remove(self, type_id: str) -> None:
        ctype = self._type(type_id)
        try:
            self._repo.delete_connection(type_id)
        except ConnectionNotFoundError as exc:
            raise ConnectionSetupError(str(exc), 404) from exc
        self._registry.unregister_connector(ctype.id)
        self._status.pop(type_id, None)

    def load_saved(self) -> None:
        """Reconnect everything saved. Slow (network), so the runtime calls it in a background thread."""
        for saved in self._repo.list_connections():
            if saved["type"] not in self._types:
                continue
            try:
                self.test(saved["type"])
            except Exception:  # noqa: BLE001 - one bad connection must not stop the others
                logger.warning("Could not reconnect %s", saved["type"], exc_info=True)
                self._status[saved["type"]] = ("error", "Could not reconnect.")

    # -- internals -------------------------------------------------------------------

    def _type(self, type_id: str) -> ConnectionType:
        if type_id not in self._types:
            raise ConnectionSetupError(f"Unknown connection type '{type_id}'.", 404)
        return self._types[type_id]

    def _saved_params(self, type_id: str) -> dict[str, str]:
        try:
            return self._repo.get_connection(type_id)["params"]
        except ConnectionNotFoundError:
            return {}

    def _entry(self, ctype: ConnectionType, params: dict[str, str]) -> dict[str, Any]:
        state, message = self._status.get(ctype.id, ("connecting", None))
        return {
            "type": ctype.id,
            "label": ctype.label,
            "params": ctype.mask(params),
            "status": state,
            "message": message,
        }

    def _connect(self, ctype: ConnectionType, params: dict[str, str]) -> Connector:
        """Build the connector and prove it works. Error text never contains a secret."""

        def fail(prefix: str, exc: Exception) -> ConnectionSetupError:
            text = f"{prefix}: {exc}"
            for secret in ctype.secret_values(params):
                text = text.replace(secret, MASK)
            return ConnectionSetupError(text)

        try:
            connector_cls = getattr(importlib.import_module(ctype.module), ctype.class_name)
        except ImportError as exc:
            raise ConnectionSetupError(f"{ctype.label} is not available in this build ({exc}).", 501) from exc

        try:
            connector = connector_cls(**params)
        except Exception as exc:  # noqa: BLE001 - constructors raise anything (bad URL, bad key file, network)
            raise fail(f"Could not set up the {ctype.label} connection", exc) from None

        try:
            reachable = connector.test_connection()
        except Exception as exc:  # noqa: BLE001
            raise fail(f"Could not connect to {ctype.label}", exc) from None
        if not reachable:
            raise ConnectionSetupError(f"Could not connect to {ctype.label}. Check the details and try again.")
        return connector
