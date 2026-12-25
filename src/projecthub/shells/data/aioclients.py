"""Generator data for the asyncio client shells: asyncio-http and asyncio-ftp.

PROJECTS lists one dict per project in the order generate.PROJECT_ORDER expects; OPEN_QUESTIONS feeds
section 5 of each generated ROADMAP.md. Editing a value here changes what the generator would write; run
`projecthub shells generate --check` to see which files that touches before anything is written.
Statuses and dates were read with rfc_info on 2026-12-20; versions of other libraries from the PyPI JSON API
the same day.
"""

from __future__ import annotations

from typing import Any

PROJECTS: list[dict[str, Any]] = [
    {
        "name": "asyncio-http",
        "pkg": "asyncio_http",
        "title": "asyncio-http -- HTTP/1.1 client on asyncio, standard library only",
        "desc": "HTTP/1.1 client on asyncio: request framing, content-length and chunked bodies, "
        "redirects and timeouts, with no third-party dependencies",
        "kw": ["http", "asyncio", "client", "rfc9110", "rfc9112"],
        "why": (
            "Python's standard library has an HTTP/1.1 client (http.client) that blocks, and every "
            "asyncio answer is a framework: aiohttp brings its own server, multidict and yarl, and "
            "httpx brings httpcore, h11 and anyio. A program that only needs to fetch a URL from "
            "inside a running event loop, or that is itself a protocol library and wants no "
            "transitive dependencies, has no small answer. asyncio-http is that answer: the "
            "message framing of RFC 9112 over asyncio streams, with the semantics of RFC 9110, "
            "and nothing else installed with it."
        ),
        "docs": [
            {
                "n": "9110",
                "status": "Internet Standard",
                "date": "2022-06",
                "why": "HTTP semantics: methods, status codes, redirects, field rules",
            },
            {
                "n": "9112",
                "status": "Internet Standard",
                "date": "2022-06",
                "why": "HTTP/1.1 message syntax, framing, connection management",
            },
            {
                "n": "9111",
                "status": "Internet Standard",
                "date": "2022-06",
                "why": "HTTP caching: which responses a client may reuse",
            },
            {
                "n": "3986",
                "status": "Internet Standard",
                "date": "2005-01",
                "why": "URI syntax and reference resolution, which redirects depend on",
            },
        ],
        "errata": [
            "RFC 9110 carries 6 verified errata and RFC 9112 carries 2 (rfc_info, 2026-12-20); read them before the framing rows.",
            "RFC 9112 is updated by RFC 9931 (rfc_info, 2026-12-20): read it before writing the parser rows.",
            "RFC 3986 carries 2 verified errata and is updated by RFC 7320 and RFC 8820.",
        ],
        "prior": [
            {
                "name": "httpx",
                "version": "0.29.0",
                "date": "2026-11-26",
                "note": "the full-featured client; sync and async, HTTP/2, depends on httpcore and h11",
            },
            {
                "name": "aiohttp",
                "version": "3.14.5",
                "date": "2026-10-11",
                "note": "client and server framework; C extensions and several dependencies",
            },
            {
                "name": "h11",
                "version": "0.16.0",
                "date": "2025-04-24",
                "note": "a sans-IO HTTP/1.1 parser, not a client: no sockets, redirects or timeouts",
            },
        ],
        "gaps": [
            "an asyncio HTTP/1.1 client with no third-party dependency",
            "strict framing: conflicting Content-Length and ambiguous Transfer-Encoding refused, not guessed",
            "one overall deadline per request, redirects included",
        ],
        "nongoals": [
            "a server, a router or a web framework",
            "HTTP/2 and HTTP/3: those are separate layers (h3tunnel, aioquic)",
            "a cookie jar, proxies or authentication schemes in the core; they are extras or later rows",
        ],
        "mods": [
            ("client", "request, redirects, deadline (RFC 9110)"),
            (
                "framing",
                "status line, header fields, content-length and chunked bodies (RFC 9112)",
            ),
        ],
        "api": [
            (
                "client",
                "def",
                "request",
                "method: str, url: str",
                "Response",
                "RFC 9110",
                "M1",
            ),
            (
                "framing",
                "def",
                "read_body",
                "reader, headers",
                "bytes",
                "RFC 9112",
                "M1",
            ),
        ],
        "steps": [
            "M1 request and response over one connection, content-length and chunked bodies, redirects, one deadline",
            "M2 keep-alive and connection reuse",
            "M3 streaming request and response bodies",
            "M4 publication: 0.1.0 with a hostile-response corpus",
        ],
        "extras": {},
        "cli": "asyncio-http get https://example.org/ -- print the status line, the fields and the body",
    },
    {
        "name": "asyncio-ftp",
        "pkg": "asyncio_ftp",
        "title": "asyncio-ftp -- FTP and FTPS client on asyncio",
        "desc": "FTP client on asyncio: control connection replies, passive-mode data connections, "
        "listings, restarts and TLS, with no third-party dependencies",
        "kw": ["ftp", "ftps", "asyncio", "client", "rfc959", "rfc4217"],
        "why": (
            "The standard library's ftplib blocks, and the asyncio answer, aioftp, is one "
            "implementation. FTP is still how many devices, mirrors and legacy systems hand over "
            "files, and the protocol has been extended several times since RFC 959 (feature "
            "negotiation, extended passive mode, machine-readable listings, TLS). asyncio-ftp is "
            "a client that reads the extensions as a set rather than a pile of server quirks."
        ),
        "docs": [
            {
                "n": "959",
                "status": "Internet Standard",
                "date": "1985-10",
                "why": "the base protocol: control connection, commands, replies, data transfer",
            },
            {
                "n": "2389",
                "status": "Proposed Standard",
                "date": "1998-08",
                "why": "FEAT and OPTS: how a client learns what a server supports",
            },
            {
                "n": "2428",
                "status": "Proposed Standard",
                "date": "1998-09",
                "why": "EPSV and EPRT: passive mode over IPv6 and through NATs",
            },
            {
                "n": "3659",
                "status": "Proposed Standard",
                "date": "2007-03",
                "why": "MLST, MLSD, SIZE, MDTM and REST in stream mode",
            },
            {
                "n": "4217",
                "status": "Proposed Standard",
                "date": "2005-10",
                "why": "AUTH TLS, PBSZ, PROT: securing the control and data connections",
            },
            {
                "n": "2577",
                "status": "Informational",
                "date": "1999-05",
                "why": "security considerations: bounce attacks, passwords, address checks",
            },
        ],
        "errata": [
            "RFC 959 carries 12 verified errata and is updated by RFC 2228, 2640, 2773, 3659, 5797 and 7151 (rfc_info, 2026-12-20); read them before the reply-parsing rows.",
            "RFC 4217 carries 2 verified errata and is updated by RFC 8996 (rfc_info, 2026-12-20): TLS 1.0 and 1.1 are not offered.",
            "RFC 3659 carries 3 verified errata.",
        ],
        "prior": [
            {
                "name": "aioftp",
                "version": "0.28.3",
                "date": "2026-09-19",
                "note": "the maintained asyncio client and server",
            },
            {
                "name": "pyftpdlib",
                "version": "2.2.0",
                "date": "2026-02-07",
                "note": "an asyncore-style server, not a client",
            },
            {
                "name": "ftplib",
                "version": "-",
                "date": "-",
                "note": "standard library, blocking",
            },
        ],
        "gaps": [
            "control-connection reply parsing, multi-line replies included, as its own tested layer",
            "passive data connections that ignore the address a server claims (RFC 2577 bounce guidance)",
            "FEAT-driven use of MLSD and REST rather than guessing from a banner",
        ],
        "nongoals": [
            "an FTP server",
            "active mode (PORT, EPRT) in the first release",
            "SFTP, which is a different protocol, and FTP over SSH",
        ],
        "mods": [
            ("reply", "the control reply grammar, single and multi-line (RFC 959)"),
            (
                "control",
                "the control connection and command sequencing (RFC 959, RFC 2389)",
            ),
            ("data", "passive data connections: PASV and EPSV (RFC 959, RFC 2428)"),
            ("listing", "MLST and MLSD facts (RFC 3659)"),
            ("tls", "AUTH TLS, PBSZ and PROT (RFC 4217)"),
        ],
        "api": [
            (
                "reply",
                "def",
                "parse_reply",
                "lines: list[bytes]",
                "Reply",
                "RFC 959",
                "M1",
            ),
            ("data", "def", "parse_epsv", "text: str", "int", "RFC 2428", "M2"),
            (
                "listing",
                "def",
                "parse_mlsd_line",
                "line: str",
                "Entry",
                "RFC 3659",
                "M3",
            ),
        ],
        "steps": [
            "M1 reply grammar and the control connection: login, PWD, CWD, QUIT",
            "M2 passive data connections: RETR, STOR and LIST with PASV and EPSV",
            "M3 FEAT, MLSD and REST",
            "M4 AUTH TLS with PBSZ and PROT",
            "M5 publication: 0.1.0 against a reference server",
        ],
        "extras": {},
        "cli": "asyncio-ftp ls ftp://ftp.example.org/pub/ -- list a directory with MLSD where offered",
    },
]

OPEN_QUESTIONS: dict[str, list[str]] = {
    "asyncio-http": [
        "does the core keep one connection per request, or own a pool from the first release",
        "is a cookie jar an extra of this package or a sibling",
    ],
    "asyncio-ftp": [
        "is active mode ever offered, given RFC 2577 on bounce attacks",
        "does a server that fails FEAT get MLSD attempted anyway",
    ],
}
