import idna
import tldextract

from .db import SOURCE

suffix = tldextract.TLDExtract(
    suffix_list_urls=(), cache_dir=None, include_psl_private_domains=True
)


def normalize(value, demo=(SOURCE=="demo_fixture")):
    try:
        host = (
            idna.encode(value.strip(), uts46=True, std3_rules=True)
            .decode()
            .lower()
            .removesuffix(".")
        )
    except (idna.IDNAError, UnicodeError):
        return None
    if "." not in host or len(host) > 253:
        return None
    if demo and host.endswith(".example"):
        return host
    parts = suffix(host)
    if not parts.suffix or not parts.domain or host.endswith(".home.arpa"):
        return None
    return host
