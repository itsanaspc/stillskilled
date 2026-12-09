from urllib.parse import parse_qsl, unquote, urlsplit

from django.core.exceptions import ImproperlyConfigured


def required_environment(env, name):
    value = env.get(name, "")
    if not value.strip():
        raise ImproperlyConfigured(f"Set {name} in the production process environment.")
    return value


def resolve_database(env):
    url = env.get("DATABASE_URL", "")
    if url:
        try:
            parts = urlsplit(url)
            query = parse_qsl(parts.query, keep_blank_values=True, strict_parsing=True)
            options = dict(query)
            database = unquote(parts.path.removeprefix("/"))
            user, password = unquote(parts.username or ""), unquote(parts.password or "")
            host, port = parts.hostname, parts.port if parts.port is not None else 5432
            if (
                parts.scheme not in {"postgres", "postgresql"}
                or not all((host, port, database, user, password))
                or parts.fragment
                or len(query) != len(options)
                or set(options) - {"sslmode", "channel_binding"}
            ):
                raise ValueError()
        except (ValueError, UnicodeError):
            raise ImproperlyConfigured(
                "Set a valid PostgreSQL DATABASE_URL without unsupported parameters."
            ) from None
    else:
        database, user, password, host = (
            required_environment(env, name)
            for name in ("DB_NAME", "DB_USER", "DB_PASSWORD", "DB_HOST")
        )
        port = env.get("DB_PORT", "5432")
        options = {
            "sslmode": env.get("DB_SSLMODE", "verify-full"),
            "channel_binding": env.get("DB_CHANNEL_BINDING", "prefer"),
        }

    if (
        not str(port).isascii()
        or not str(port).isdecimal()
        or not 1 <= int(port) <= 65535
        or any(char.isspace() or char in ",/\\%" for char in host)
        or "/" in database
    ):
        raise ImproperlyConfigured("Use a single valid PostgreSQL host, database and TCP port.")
    if options.get("sslmode", "verify-full") not in {"require", "verify-ca", "verify-full"}:
        raise ImproperlyConfigured("Production PostgreSQL requires TLS.")
    binding = options.get("channel_binding", "prefer")
    if binding not in {"prefer", "require"}:
        raise ImproperlyConfigured("Set PostgreSQL channel binding to prefer or require.")
    # The production client always authenticates the server with the system CA store.
    connection_options = {
        "sslmode": "verify-full",
        "sslrootcert": "system",
        "channel_binding": binding,
        "connect_timeout": 8,
    }
    pooled = "-pooler." in host.lower()
    if pooled:
        connection_options["prepare_threshold"] = None
    return {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": database,
        "USER": user,
        "PASSWORD": password,
        "HOST": host,
        "PORT": int(port),
        "OPTIONS": connection_options,
        "CONN_MAX_AGE": 30,
        "CONN_HEALTH_CHECKS": True,
        "DISABLE_SERVER_SIDE_CURSORS": pooled,
    }
