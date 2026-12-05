"""Resolve a single client identity before request security and throttling."""

from ipaddress import IPv4Network, IPv6Address, ip_address, ip_network

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

MAX_FORWARD_HOPS = 8
_ALTERNATE_HEADERS = (
    "HTTP_FORWARDED",
    "HTTP_X_REAL_IP",
    "HTTP_X_FORWARDED_HOST",
    "HTTP_X_FORWARDED_PORT",
    "HTTP_X_FORWARDED_SSL",
    "HTTP_X_FORWARDED_PROTOCOL",
)


def canonical_address(value):
    if not value or "%" in value:
        raise ValueError("Invalid address")
    address = ip_address(value)
    if isinstance(address, IPv6Address) and address.ipv4_mapped is not None:
        return address.ipv4_mapped
    return address


def trusted_proxy_networks(values):
    networks = []
    for value in values:
        try:
            if "%" in value:
                raise ValueError
            network = ip_network(value)
            if isinstance(network.network_address, IPv6Address):
                mapped = network.network_address.ipv4_mapped
                if mapped is not None:
                    network = IPv4Network((mapped, network.prefixlen - 96))
            # Trust individual proxy addresses by default. Allow only small,
            # dedicated proxy ranges, never a shared private or public network.
            if network.num_addresses > 16:
                raise ValueError
        except ValueError:
            raise ImproperlyConfigured(
                "NOCTA_TRUSTED_PROXIES must contain IPs or CIDRs of at most 16 addresses"
            ) from None
        networks.append(network)
    return tuple(networks)


def resolve_client(peer, forwarded, networks):
    try:
        direct = canonical_address(peer)
    except ValueError:
        return "unknown", False
    if not any(direct in network for network in networks) or not forwarded:
        return str(direct), False
    if len(forwarded) > 512:
        return str(direct), False
    try:
        elements = forwarded.split(",")
        if len(elements) > MAX_FORWARD_HOPS:
            raise ValueError
        chain = [canonical_address(item.strip()) for item in elements]
        if len(set(chain)) != len(chain) or direct in chain:
            raise ValueError
        for address in reversed(chain):
            if not any(address in network for network in networks):
                return str(address), True
    except ValueError:
        pass
    return str(direct), False


class TrustedProxyMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        meta = request.META
        request.nocta_peer = meta.get("REMOTE_ADDR")
        forwarding = meta.pop("HTTP_X_FORWARDED_FOR", "")
        scheme = meta.pop("HTTP_X_FORWARDED_PROTO", "")
        conflicting = any(meta.get(header) for header in _ALTERNATE_HEADERS)
        for header in _ALTERNATE_HEADERS:
            meta.pop(header, None)
        source, accepted = resolve_client(
            request.nocta_peer, "" if conflicting else forwarding, settings.NOCTA_TRUSTED_PROXIES
        )
        # DRF sees only this canonical identity. The socket peer remains available
        # separately to server code. Neither value is sent to request logs.
        meta["REMOTE_ADDR"] = source
        if accepted and scheme in {"http", "https"}:
            meta["HTTP_X_FORWARDED_PROTO"] = scheme
        return self.get_response(request)
