"""Generator data for the SSH protocol shell: aiossh.

Moved verbatim out of the generator (shells/generate.py), which keeps the logic. PROJECTS lists one dict per project in the
order generate.PROJECT_ORDER expects; OPEN_QUESTIONS feeds section 5 of each generated ROADMAP.md.
Editing a value here changes what the generator would write; run `projecthub shells generate --check` to see
which files that touches before anything is written.
"""

from __future__ import annotations

from typing import Any

PROJECTS: list[dict[str, Any]] = [
    {
        "name": "aiossh",
        "pkg": "aiossh",
        "title": "aiossh -- async SSH transport and channel multiplexing",
        "desc": "SSH protocol implementation on asyncio: binary packet protocol, key exchange, "
        "authentication methods, channel multiplexing and the transports that ride SSH",
        "kw": [
            "ssh",
            "asyncio",
            "transport",
            "rfc4253",
            "rfc4254",
            "rfc4251",
            "chacha20-poly1305",
        ],
        "why": (
            "SSH is the most deployed remote access protocol and Python still shells out to "
            "the OpenSSH binary for it. AsyncSSH 3.2.0 (2026-11-15) is the maintained asyncio "
            "answer and it is good, but it is one implementation with one design: a monolithic "
            "session that owns the transport, the authentication and the channels together. "
            "Other projects in this portfolio need an SSH transport - lgc for looking glass "
            "devices that only speak SSH, rdpkit for tunneling, certledger for fetching "
            "signed artifacts - and none of them wants a session object, they want a transport "
            "they can drive. aiossh is the sans-IO protocol layer: packet framing, key "
            "exchange, algorithms and channels as pure state machines, with the transport "
            "left to the caller so every timeout and retry is testable without networking.",
        ),
        "docs": [
            {
                "n": "4253",
                "status": "Proposed Standard",
                "date": "2005-12",
                "why": "the binary packet protocol: framing, encryption, compression",
            },
            {
                "n": "4254",
                "status": "Proposed Standard",
                "date": "2005-12",
                "why": "the connection protocol: channels, global requests, transport endpoints",
            },
            {
                "n": "4251",
                "status": "Proposed Standard",
                "date": "2005-12",
                "why": "the architecture: what a transport is and where it ends",
            },
            {
                "n": "4250",
                "status": "Proposed Standard",
                "date": "2005-12",
                "why": "the algorithm registry: key exchange, host key, encryption, MAC",
            },
            {
                "n": "4419",
                "status": "Proposed Standard",
                "date": "2006-03",
                "why": "chacha20-poly1305@openssh.com, the modern cipher suite",
            },
            {
                "n": "4432",
                "status": "Proposed Standard",
                "date": "2006-03",
                "why": "SHA-256 and SHA-512 data integrity algorithms",
            },
            {
                "n": "5647",
                "status": "Proposed Standard",
                "date": "2009-10",
                "why": "the curve25519-sha256 key exchange method",
            },
            {
                "n": "8308",
                "status": "Proposed Standard",
                "date": "2018-02",
                "why": "the rsa-sha2-256 and rsa-sha2-512 signature algorithms",
            },
        ],
        "errata": [
            "RFC 4253 carries 2 verified errata; RFC 4254 carries 5 verified errata; RFC 4250 carries 1 verified erratum. Read all three before writing the state machines.",
            "RFC 4419 and RFC 4432 report no errata as of 2026-10-29.",
            "OpenSSH 9.6 ships with the ssh-ed25519 and ssh-ed448 keys, and both are de-facto standard now. The RFC series does not define them: pin the implementation in tests and expect change without notice.",
        ],
        "prior": [
            {
                "name": "AsyncSSH",
                "version": "3.2.0",
                "date": "2026-11-15",
                "note": "the maintained asyncio answer; one implementation, monolithic session",
            },
            {
                "name": "paramiko",
                "version": "3.5.1",
                "date": "2026-08-02",
                "note": "the reference Python SSH library; sync-only, no asyncio",
            },
            {
                "name": "asyncssh, ssh, pyssh",
                "version": "-",
                "date": "-",
                "note": "ssh is an unrelated package (2019), pyssh is absent (2026-11-05)",
            },
        ],
        "gaps": [
            "sans-IO packet protocol: bytes in, frames and packets out, no socket and no clock",
            "key exchange state machine: curve25519-sha256 and diffie-hellman-group14-sha256",
            "host key verification as an injected interface: the caller's trust store decides",
            "channel multiplexing with flow control, window adjustment and the extended channel model",
            "transport endpoints as pure state, so a session can be tested without networking",
        ],
        "nongoals": [
            "a session object or a high-level API: this is the transport layer underneath",
            "agent forwarding, X11 forwarding or port forwarding: those are channels and belong to the caller",
            "PAM, keyboard-interactive or GSSAPI: authentication methods are a policy layer above this",
        ],
        "mods": [
            (
                "packet",
                "binary packet protocol: framing, encryption, MAC, compression (RFC 4253)",
            ),
            (
                "kex",
                "key exchange: curve25519, diffie-hellman groups, algorithm negotiation (RFC 4253, RFC 5647)",
            ),
            (
                "hostkey",
                "host key parsing, fingerprints and the verification interface (RFC 4251)",
            ),
            (
                "channels",
                "channel multiplexing: open, window adjust, data, extended, close (RFC 4254)",
            ),
            (
                "transport",
                "the transport state machine: version exchange, algorithm negotiation (RFC 4251)",
            ),
            (
                "algorithms",
                "the algorithm registry: what is offered, what is accepted (RFC 4250)",
            ),
            ("auth", "authentication methods: publickey, password, none (RFC 4254)"),
            ("sansio", "pure state machines for testing without a socket"),
        ],
        "api": [
            (
                "packet",
                "def",
                "decode",
                "raw: bytes, keys: Keys",
                "Packet",
                "RFC 4253 sec. 6",
                "M1",
            ),
            (
                "packet",
                "def",
                "encode",
                "packet: Packet, keys: Keys",
                "bytes",
                "RFC 4253 sec. 6",
                "M1",
            ),
            (
                "kex",
                "def",
                "init",
                "client_version: str, server_version: str, algorithms: list",
                "KexState",
                "RFC 4253 sec. 7",
                "M2",
            ),
            (
                "kex",
                "def",
                "step",
                "state: KexState, message: Packet",
                "list[Packet]",
                "RFC 4253 sec. 7",
                "M2",
            ),
            (
                "hostkey",
                "def",
                "parse",
                "blob: bytes",
                "HostKey",
                "RFC 4251",
                "M3",
            ),
            (
                "hostkey",
                "def",
                "fingerprint",
                "key: HostKey",
                "str",
                "RFC 4251",
                "M3",
            ),
            (
                "channels",
                "def",
                "open",
                "channel_type: str, window_size: int, packet_size: int",
                "OpenRequest",
                "RFC 4254 sec. 5",
                "M4",
            ),
            (
                "channels",
                "def",
                "adjust_window",
                "channel: int, additional_bytes: int",
                "AdjustWindow",
                "RFC 4254 sec. 5.2",
                "M4",
            ),
            (
                "transport",
                "def",
                "negotiate",
                "client_hello: bytes, server_hello: bytes",
                "TransportState",
                "RFC 4253 sec. 4",
                "M1",
            ),
            (
                "sansio",
                "def",
                "on_packet",
                "state: SessionState, packet: Packet, now: float",
                "list[Packet]",
                "design",
                "M5",
            ),
        ],
        "steps": [
            "M1 binary packet protocol: framing, encryption with chacha20-poly1305, MAC with HMAC-SHA256",
            "M2 key exchange: curve25519-sha256 and diffie-hellman-group14-sha256 with algorithm negotiation",
            "M3 host key parsing and fingerprints, with the verification interface",
            "M4 channel multiplexing: open, data, window adjust, extended channel, close",
            "M5 sans-IO session state machine, tested without networking",
            "M6 publication: 0.1.0 with an interoperability trace against OpenSSH and a captured session",
        ],
        "extras": {},
        "cli": "aiossh connect --host router.example --user admin --key ~/.ssh/id_ed25519",
    },
]

OPEN_QUESTIONS: dict[str, list[str]] = {
    "aiossh": [
        "which algorithms are negotiable by default once RFC 4419 and RFC 4432 are applied",
        "does the session state machine own rekeying or leave it to the caller's event loop",
        "M6 names interoperability against OpenSSH and a captured session, but no api row sits on it: add a row for it or drop the rung",
    ],
}
