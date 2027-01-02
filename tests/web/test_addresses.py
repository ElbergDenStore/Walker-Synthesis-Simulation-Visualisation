"""From where a visitor comes."""

import pytest

from walkersim.web.addresses import AddressNames, network_of


@pytest.mark.parametrize(
    ("first", "second", "are_one"),
    [
        ("192.0.2.1", "192.0.2.1", True),
        ("192.0.2.1", "192.0.2.2", False),
        ("::ffff:192.0.2.1", "192.0.2.1", True),
        ("2001:db8:1:200::1", "2001:db8:1:2ff:abcd::9", True),
        ("2001:db8:1:200::1", "2001:db8:1:300::1", False),
        ("fe80::1%eth0", "fe80::2%eth0", True),
        ("", "testclient", False),
    ],
)
def test_one_household_is_one_network(first: str, second: str, are_one: bool) -> None:
    assert (network_of(first) == network_of(second)) == are_one


def test_a_name_does_not_tell_the_address_and_changes_with_the_server() -> None:
    names = AddressNames()
    name = names.name_of("192.0.2.1")
    assert name == names.name_of("192.0.2.1") != names.name_of("192.0.2.2")
    assert "192" not in name[:3] and name != AddressNames().name_of("192.0.2.1")
