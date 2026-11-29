"""UTM link builder.

Builds a tracked URL from a base URL plus source / medium / campaign and
optional term / content, with validation and a campaign-name normaliser
(lowercase, hyphens, no spaces or special characters).
"""

import re
from urllib.parse import urlparse, parse_qsl, urlencode, urlunparse


def normalise_campaign_name(name):
    """Lowercase, spaces to hyphens, drop anything that is not a letter,
    digit or hyphen, collapse repeated hyphens."""
    text = re.sub(r"[^a-z0-9]+", "-", str(name).strip().lower()).strip("-")
    return re.sub(r"-+", "-", text)


def build_utm_url(base_url, source, medium, campaign, term=None, content=None):
    """Build a tracked URL. Raises ValueError on a bad base URL or a
    missing required field. Existing query parameters are preserved."""
    if not base_url or not str(base_url).strip():
        raise ValueError("base URL is required")
    parsed = urlparse(str(base_url).strip())
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError(
            "base URL must start with http:// or https://, got %r" % base_url
        )
    for label, value in (("source", source), ("medium", medium), ("campaign", campaign)):
        if not value or not str(value).strip():
            raise ValueError("utm %s is required" % label)
    params = dict(parse_qsl(parsed.query, keep_blank_values=True))
    params["utm_source"] = str(source).strip()
    params["utm_medium"] = str(medium).strip()
    params["utm_campaign"] = normalise_campaign_name(campaign)
    if term:
        params["utm_term"] = str(term).strip()
    if content:
        params["utm_content"] = str(content).strip()
    return urlunparse(parsed._replace(query=urlencode(params)))
