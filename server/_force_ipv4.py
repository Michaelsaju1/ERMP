"""Force IPv4 for outgoing sockets.

This user's IPv6 path to HuggingFace is broken (~40% TLS resets), but IPv4 is
clean. Python's socket library has no env-var knob for AF_INET preference, so
we monkey-patch getaddrinfo to filter out v6 results.

Import this BEFORE huggingface_hub / requests / httpx to be safe.
"""
import socket as _s

_orig_getaddrinfo = _s.getaddrinfo


def _v4_only(*args, **kwargs):
    res = _orig_getaddrinfo(*args, **kwargs)
    v4 = [r for r in res if r[0] == _s.AF_INET]
    return v4 or res


_s.getaddrinfo = _v4_only
