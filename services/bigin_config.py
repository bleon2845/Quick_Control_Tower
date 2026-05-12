from services.secrets_env import get_config_value, require_config

_DEFAULT_BIGIN_BASE_URL = "https://www.zohoapis.com/bigin/v2"

BIGIN_CLIENT_ID = require_config(
    "BIGIN_CLIENT_ID",
    toml_section_key=("bigin", "client_id"),
)
BIGIN_CLIENT_SECRET = require_config(
    "BIGIN_CLIENT_SECRET",
    toml_section_key=("bigin", "client_secret"),
)
BIGIN_REFRESH_TOKEN = require_config(
    "BIGIN_REFRESH_TOKEN",
    toml_section_key=("bigin", "refresh_token"),
)
BIGIN_BASE_URL = (
    get_config_value(
        "BIGIN_BASE_URL",
        default=_DEFAULT_BIGIN_BASE_URL,
        toml_section_key=("bigin", "base_url"),
    )
    or _DEFAULT_BIGIN_BASE_URL
)
