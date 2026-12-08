"""Render (never execute) tc/nft command plans. Commands are ILLUSTRATIVE until verified on the
target kernel (docs/04_DATAPLANE.md, tin-mapping unit test)."""
from __future__ import annotations

import re

_IF = re.compile(r"^[A-Za-z0-9_.-]{1,15}$")


def _check(iface: str, rate_mbit: float) -> None:
    if not _IF.match(iface):
        raise ValueError(f"invalid interface name {iface!r}")
    if not (rate_mbit > 0):
        raise ValueError("rate must be > 0")


def egress(wan: str, ul_mbit: float, netns: str | None = None) -> list[str]:
    _check(wan, ul_mbit)
    pre = f"ip netns exec {netns} " if netns else ""
    return [
        (
            f"{pre}tc qdisc replace dev {wan} root cake bandwidth {ul_mbit:g}mbit diffserv4 "
            "dual-srchost nat fwmark 0xff wash"
        )
    ]


def ingress(wan: str, ifb: str, dl_mbit: float, zone: int | None = None,
            netns: str | None = None) -> list[str]:
    _check(wan, dl_mbit)
    _check(ifb, dl_mbit)
    pre = f"ip netns exec {netns} " if netns else ""
    ct = f"action ct zone {zone} pipe " if zone is not None else ""
    return [
        "modprobe ifb",
        f"{pre}ip link add {ifb} type ifb",
        f"{pre}ip link set dev {ifb} up",
        f"{pre}tc qdisc replace dev {wan} clsact",
        (
            f"{pre}tc filter replace dev {wan} ingress protocol ip pref 10 matchall "
            f"{ct}action ctinfo cpmark 0x000000ff pipe action mirred egress redirect dev {ifb}"
        ),
        (
            f"{pre}tc filter replace dev {wan} ingress protocol ipv6 pref 11 matchall "
            f"{ct}action ctinfo cpmark 0x000000ff pipe action mirred egress redirect dev {ifb}"
        ),
        (
            f"{pre}tc qdisc replace dev {ifb} root cake bandwidth {dl_mbit:g}mbit diffserv4 "
            "dual-dsthost nat ingress fwmark 0xff wash"
        ),
    ]


def rate_only(dev: str, mbit: float, netns: str | None = None) -> str:
    """Rate-only update: `change`, not `replace`, to keep queue state (verify on kernel)."""
    _check(dev, mbit)
    pre = f"ip netns exec {netns} " if netns else ""
    return f"{pre}tc qdisc change dev {dev} root cake bandwidth {mbit:g}mbit"
