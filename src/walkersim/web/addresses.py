"""From where a visitor comes, as far as the queue needs to know it.

A cookie costs nothing: whoever deletes it is a new visitor. A network address is harder to change, so limits
and turns also count by address. An address is not kept, only a name for it that means nothing to anybody
else, and nothing to this server either once it has been started again.

Which address is the visitor's is decided in app.py: that of the connection or, if the connection comes from
the proxy that the settings name, the one that the proxy reports. A stranger can write any address into a
request, so nobody else is believed.
"""

import hashlib
import hmac
import ipaddress
import secrets

IPV6_NETWORK_BITS = 56
"""A home or an office is given this many bits or more, and can use every address behind them."""


def network_of(address: str) -> str:
    """Return the network that belongs to one household or office: an IPv4 address itself, the first
    `IPV6_NETWORK_BITS` of an IPv6 address."""
    try:
        parsed = ipaddress.ip_address(address)
    except ValueError:  # no address at all, for example from a test
        return address
    if isinstance(parsed, ipaddress.IPv6Address):
        if parsed.ipv4_mapped is None:
            return str(ipaddress.ip_network((int(parsed), IPV6_NETWORK_BITS), strict=False).network_address)
        parsed = parsed.ipv4_mapped
    return str(parsed)


class AddressNames:
    """Gives each network a name, the same one until the server stops."""

    def __init__(self) -> None:
        self._secret = secrets.token_bytes(32)

    def name_of(self, address: str) -> str:
        """Return the name of the network in which `address` is."""
        return hmac.new(self._secret, network_of(address).encode(), hashlib.sha256).hexdigest()[:16]
