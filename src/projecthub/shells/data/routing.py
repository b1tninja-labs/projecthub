"""Generator data for the routing shells: RPKI, RTR, ASN data, BGP path attributes, BMP, RPSL, BGP feeds, route validation and looking glasses.

Moved verbatim out of the generator (shells/generate.py), which keeps the logic. PROJECTS lists one dict per project in the
order generate.PROJECT_ORDER expects; OPEN_QUESTIONS feeds section 5 of each generated ROADMAP.md.
Editing a value here changes what the generator would write; run `projecthub shells generate --check` to see
which files that touches before anything is written.
"""

from __future__ import annotations

from typing import Any

PROJECTS: list[dict[str, Any]] = [
    {
        "name": "rpkit",
        "pkg": "rpkit",
        "title": "rpkit -- an RPKI relying party you can import",
        "desc": "RPKI relying party: RRDP and repository fetch, CMS signed objects, manifests, "
        "validation paths, ROA extraction and SLURM filtering",
        "kw": [
            "rpki",
            "rrdp",
            "signed-objects",
            "manifests",
            "rov",
            "bgp",
            "rfc9286",
            "rfc9981",
        ],
        "why": (
            "Python has no RPKI relying-party implementation at all. Validation, RRDP and "
            "repository handling live in Rust (Routinator, rcynic) and C (rpki-client), so any "
            "Python tool that wants origin validation today shells out to a daemon and parses "
            "its output. The specification is also moving: RFC 9981 (2026-05) and RFC 9829 "
            "(2025-07) both landed inside the last year and neither has a Python consumer. "
            "rpkit is the importable relying party: fetch, verify, validate, with the "
            "provenance of every assertion attached to the answer instead of assumed by the "
            "caller."
        ),
        "docs": [
            {
                "n": "6480",
                "status": "Informational",
                "date": "2012-02",
                "why": "the architecture: repositories, RAs, ROAs and relying-party duties",
            },
            {
                "n": "8182",
                "status": "Proposed Standard",
                "date": "2017-07",
                "why": "RRDP: notification, snapshot and delta files over HTTPS",
            },
            {
                "n": "9697",
                "status": "Proposed Standard",
                "date": "2024-12",
                "why": "detecting RRDP session desynchronisation",
            },
            {
                "n": "6488",
                "status": "Proposed Standard",
                "date": "2012-02",
                "why": "the SignedObject CMS wrapper every RPKI file wears",
            },
            {
                "n": "9286",
                "status": "Proposed Standard",
                "date": "2022-06",
                "why": "manifests: the anti-replay view of a publication point",
            },
            {
                "n": "9981",
                "status": "Proposed Standard",
                "date": "2026-05",
                "why": "manifest number behaviour at the 2**32 minus 1 boundary",
            },
            {
                "n": "6487",
                "status": "Proposed Standard",
                "date": "2012-02",
                "why": "resource certificate and CRL profile, relying-party path validation",
            },
            {
                "n": "7935",
                "status": "Proposed Standard",
                "date": "2016-08",
                "why": "the algorithms and key sizes a relying party must speak",
            },
            {
                "n": "9691",
                "status": "Proposed Standard",
                "date": "2024-12",
                "why": "trust anchor key (TAK) profile",
            },
            {
                "n": "8416",
                "status": "Proposed Standard",
                "date": "2018-08",
                "why": "SLURM: local filtering of validated assertions",
            },
            {
                "n": "9674",
                "status": "Proposed Standard",
                "date": "2024-12",
                "why": "same-origin policy for RRDP: delta and snapshot files isolated per repository server",
            },
            {
                "n": "9829",
                "status": "Proposed Standard",
                "date": "2025-07",
                "why": "how the RPKI handles CRL Number extensions, updating the RFC 6487 profile",
            },
        ],
        "errata": [
            "RFC 8182 carries 1 verified erratum and is updated by RFC 9674 and RFC 9697. Read all three before writing the RRDP client.",
            "RFC 6487 carries 4 verified errata (algorithm and CRL number details; see also RFC 9829, 2025-07).",
            "RFC 9286 carries 1 verified erratum. RFC 6486 is OBSOLETE and must never be cited as the manifest specification.",
        ],
        "prior": [
            {
                "name": "rov",
                "version": "0.6.0",
                "date": "2025-07-09",
                "note": "offline batch ROV over IRR and dump files; no validator library, no RRDP, no RTR",
            },
            {
                "name": "rpki",
                "version": "-",
                "date": "-",
                "note": "name does not exist on PyPI (checked 2026-11-05)",
            },
            {
                "name": "routinator, rpki-client, rcynic",
                "version": "-",
                "date": "-",
                "note": "Rust and C daemons; no embeddable Python API",
            },
        ],
        "gaps": [
            "RRDP client with notification, snapshot and delta files, and RFC 9697 desync recovery",
            "CMS signed-object decode and verification using the RFC 7935 algorithm profile",
            "manifest enforcement including the RFC 9981 number boundary nobody implements yet",
            "validation path walk with per-assertion reason codes: stale, revoked, suspended, filtered",
            "SLURM filtering as a first-class testable step rather than a daemon option",
        ],
        "nongoals": [
            "issuing certificates: this is a relying party, not a CA",
            "talking to routers over RTR, which is rtrkit",
            "IRR database parsing",
            "being the fastest validator; correctness and provenance are the product",
        ],
        "mods": [
            (
                "anchors",
                "trust anchors and TAKs: load, pin, expire (RFC 9691, RFC 6480)",
            ),
            (
                "repository",
                "publication point model, cache layout, rsync and RRDP selection (RFC 6480)",
            ),
            (
                "rrdp",
                "notification, snapshot and delta fetch plus desync recovery (RFC 8182, RFC 9697)",
            ),
            (
                "signedobject",
                "CMS SignedObject envelope decode and verification (RFC 6488)",
            ),
            (
                "manifest",
                "manifest objects, file hashes and number handling (RFC 9286, RFC 9981)",
            ),
            ("roa", "route origin authorisation objects: prefix, ASN, max length"),
            ("validation", "certificate path and resource extension checks (RFC 6487)"),
            ("slurm", "local exception filtering (RFC 8416)"),
        ],
        "api": [
            (
                "anchors",
                "def",
                "load_trust_anchor",
                "path: pathlib.Path",
                "TrustAnchor",
                "RFC 9691",
                "M4",
            ),
            (
                "repository",
                "def",
                "open_cache",
                "root: pathlib.Path",
                "Repository",
                "RFC 6480",
                "M2",
            ),
            (
                "rrdp",
                "def",
                "fetch_notification",
                "uri: str",
                "Notification",
                "RFC 8182",
                "M2",
            ),
            (
                "rrdp",
                "def",
                "apply_delta",
                "state: SessionState, delta: DeltaFile",
                "Repository",
                "RFC 8182, RFC 9697",
                "M2",
            ),
            (
                "signedobject",
                "def",
                "decode_signed_object",
                "blob: bytes",
                "SignedObject",
                "RFC 6488",
                "M1",
            ),
            (
                "manifest",
                "def",
                "check_manifest",
                "manifest: SignedObject, files: dict",
                "list of str",
                "RFC 9286",
                "M3",
            ),
            (
                "manifest",
                "def",
                "next_manifest_number",
                "current: int",
                "int",
                "RFC 9981",
                "M3",
            ),
            (
                "validation",
                "def",
                "validate_roa",
                "roa: SignedObject, store: Repository",
                "ValidationResult",
                "RFC 6487",
                "M4",
            ),
            (
                "validation",
                "def",
                "validate_origin",
                "prefix: str, asn: int, roas: Iterable",
                "RovState",
                "RFC 6480",
                "M4",
            ),
            (
                "slurm",
                "def",
                "apply_slurm",
                "roas: Iterable, config: Slurm",
                "Iterable",
                "RFC 8416",
                "M5",
            ),
        ],
        "steps": [
            "M1 signed objects: RFC 6488 envelope plus RFC 7935 signature verification against live RIR data",
            "M2 repository: RRDP notification, snapshot and delta, with RFC 9697 desync recovery",
            "M3 manifests: hash verification, stale detection, RFC 9981 number boundary",
            "M4 validation: path walk, resource extensions, ROA extraction, ROV result with reason codes",
            "M5 SLURM filtering and the assertion stream rtrkit consumes",
            "M6 publication: 0.1.0 on PyPI with a reproducible repository fixture in the sdist",
        ],
        "extras": {"xml": [("defusedxml", "0.7")]},
        "cli": "rpkit validate 1.2.3.0/24 64512 -- state and every reason behind it",
    },
    {
        "name": "rtrkit",
        "pkg": "rtrkit",
        "title": "rtrkit -- RPKI-to-Router protocol, both ends",
        "desc": "RPKI-to-Router (RTR) version 0 and 1: cache server and router client, IPv4 and "
        "IPv6 prefix and router-key records, serial notify and reset query",
        "kw": [
            "rpki",
            "rtr",
            "rov",
            "bgp",
            "rfc8210",
            "rfc6810",
            "router-key",
            "cache-server",
        ],
        "why": (
            "RTR is the only protocol between an RPKI cache and a router, and Python cannot "
            "speak it. On PyPI there is nothing at all: rtr, rtrkit, rpki-rtr and rtr-client "
            "were all absent when checked on 2026-11-05. rtrkit is deliberately the small half "
            "of the problem. It validates nothing; it moves already validated assertions over a "
            "socket with the right serial discipline, which is exactly what makes it testable "
            "against a real router without needing a repository, and what lets rpkit stay a "
            "validator instead of growing a server."
        ),
        "docs": [
            {
                "n": "8210",
                "status": "Proposed Standard",
                "date": "2017-09",
                "why": "RTR version 1: PDU set, record types, error handling",
            },
            {
                "n": "6810",
                "status": "Proposed Standard",
                "date": "2013-01",
                "why": "version 0, still what most routers speak",
            },
            {
                "n": "6480",
                "status": "Informational",
                "date": "2012-02",
                "why": "where a cache server sits and what it must deliver",
            },
            {
                "n": "9324",
                "status": "Proposed Standard",
                "date": "2022-12",
                "why": "why fresh RPKI data must not trigger a BGP route refresh",
            },
        ],
        "errata": [
            "RFC 6810 is updated by RFC 8210. Implement 8210 and negotiate down to 0 rather than writing two stacks.",
            "RFC 8210 reports no errata as of 2026-10-29. Re-check before the M1 freeze.",
        ],
        "prior": [
            {
                "name": "rov",
                "version": "0.6.0",
                "date": "2025-07-09",
                "note": "batch validator, no RTR",
            },
            {
                "name": "FRR and BIRD RTR clients",
                "version": "-",
                "date": "-",
                "note": "C daemons, not importable code",
            },
            {
                "name": "rtr, rpki-rtr, rtr-client",
                "version": "-",
                "date": "-",
                "note": "absent from PyPI (2026-11-05)",
            },
        ],
        "gaps": [
            "cache server: serial discipline, reset query, cache notify, refresh and retry timers",
            "router client: IPv4 and IPv6 prefix records plus router-key records with the error PDU contract",
            "incremental and diff-only update modes that a validator like rpkit can drive directly",
            "a fault injector for truncated records, serial wrap and reset-query storms, the bugs routers actually ship with",
        ],
        "nongoals": [
            "repository access or validation, which is rpkit",
            "BGP itself, which is bgpspy",
            "MRT files",
        ],
        "mods": [
            ("pdu", "RTR PDU framing and every record type (RFC 8210)"),
            (
                "serialize",
                "endian-exact encode and decode, hostile input refusal (RFC 8210, RFC 6810)",
            ),
            (
                "session",
                "client and server state machine: version negotiation, serials, timers (RFC 8210)",
            ),
            ("inject", "fault injection helpers for conformance testing"),
        ],
        "api": [
            ("serialize", "def", "decode_pdu", "raw: bytes", "Pdu", "RFC 8210", "M1"),
            (
                "serialize",
                "def",
                "encode_reset_query",
                "session_id: int",
                "ResetQuery",
                "RFC 8210",
                "M1",
            ),
            (
                "serialize",
                "def",
                "encode_ipv4_prefix_record",
                "prefix: str, asn: int, max_len: int, flags: int",
                "PrefixRecord",
                "RFC 8210",
                "M1",
            ),
            (
                "serialize",
                "def",
                "encode_router_key_record",
                "asn: int, ski: bytes, spki: bytes",
                "RouterKeyRecord",
                "RFC 8210",
                "M1",
            ),
            (
                "session",
                "def",
                "serve",
                "store: AssertionStore, host: str, port: int",
                "None",
                "RFC 8210",
                "M3",
            ),
            (
                "session",
                "async def",
                "connect",
                "host: str, port: int",
                "RouterClient",
                "RFC 8210",
                "M2",
            ),
            (
                "inject",
                "def",
                "truncated_record",
                "payload: bytes, keep: int",
                "bytes",
                "design",
                "M4",
            ),
        ],
        "steps": [
            "M1 PDU codec, byte-exact, with fuzzed-input refusal",
            "M2 client session: reset query, serial notify, record application",
            "M3 server session: timers, cache notify, error PDUs, concurrent routers",
            "M4 fault injection suite and a loopback conformance test against itself",
            "M5 drive it from an rpkit assertion stream end to end",
            "M6 publication: 0.1.0 with the conformance trace in the docs",
        ],
        "extras": {},
        "cli": "rtrkit serve --listen 127.0.0.1:8323 -- source a store and watch routers attach",
    },
    {
        "name": "rpslkit",
        "pkg": "rpslkit",
        "title": "rpslkit -- RPSL parsing and IRR queries without a decade old dependency",
        "desc": "Routing Policy Specification Language objects, IRR database clients, and "
        "route-set and origin resolution that reports ambiguity instead of guessing",
        "kw": [
            "rpsl",
            "irr",
            "whois",
            "route-object",
            "origin",
            "rfc2622",
            "looking-glass",
        ],
        "why": (
            "IRR is still the origin authority most operators filter on, and Python's only "
            "serious tool, irrtree, last shipped 1.4.0 on 2021-06-24. Worse, the obvious "
            "package names are gone: rpsl is a Raspberry Pi sensor library and irr is a numpy "
            "joke. RFC 2622 defines the language, carries 3 verified errata and is updated by "
            "RFC 4012 and RFC 7909, and the databases disagree with each other in ways a "
            "library should surface rather than hide. rpslkit parses RPSL, queries the IRRs "
            "concurrently, resolves route sets, and reports conflicts between IRR, RPKI and "
            "observed routing as first class output.",
        ),
        "docs": [
            {
                "n": "2622",
                "status": "Proposed Standard",
                "date": "1999-06",
                "why": "RPSL: object definitions, the set expression grammar and the delete syntax",
            },
            {
                "n": "4012",
                "status": "Proposed Standard",
                "date": "2005-03",
                "why": "RPSLng: routing policy for the IPv6 and multicast address families",
            },
            {
                "n": "7909",
                "status": "Proposed Standard",
                "date": "2016-06",
                "why": "RPKI signatures on RPSL objects, updating RFC 2622 and RFC 4012",
            },
            {
                "label": "IRRd database query interface",
                "status": "operational practice",
                "date": "-",
                "why": "whois style queries, the newer HTTP and REST interfaces, and per database syntax quirks",
            },
        ],
        "errata": [
            "RFC 2622 carries 3 verified errata and is updated by RFC 4012 and RFC 7909; RFC 4012 adds the IPv6 and multicast policy extensions and RFC 7909 adds a signature attribute validated against the RPKI (rfclib, 2026-11-07). Verify both before M2.",
            "The four large IRRs differ in practice on comments, mangling and mirroring latency. Treat divergence as data and record which database answered.",
        ],
        "prior": [
            {
                "name": "irrtree",
                "version": "1.4.0",
                "date": "2021-06-24",
                "note": "the working solution, four years without a release, no asyncio",
            },
            {
                "name": "rpsl",
                "version": "0.1.dev1",
                "date": "2019-11-30",
                "note": "a Raspberry Pi sensor library squatting the acronym",
            },
            {
                "name": "irr",
                "version": "0.2",
                "date": "2021-09-28",
                "note": "a numpy joke",
            },
        ],
        "gaps": [
            "a RPSL parser that keeps source, references and comments so provenance survives",
            "concurrent queries to RIPE, RADB, NTTC, AltDB and the regional archives with per source policy",
            "route set and as set expansion with cycle detection and explicit ambiguity reporting",
            "conflict output comparing IRR assertions against RPKI assertions and observed routing",
            "prefix match semantics that say which object matched and why",
        ],
        "nongoals": [
            "generating router configuration from RPSL",
            "being an IRR server or handling maintainer authentication and object updates",
            "validating route authorisation policy, which is rpkit",
        ],
        "mods": [
            (
                "objects",
                "RPSL object classes, attributes and the reserved word set (RFC 2622)",
            ),
            (
                "parser",
                "lenient line parsing that preserves source and comments (RFC 2622)",
            ),
            (
                "sets",
                "route set and as set expansion with cycles and imports (RFC 2622)",
            ),
            ("client", "whois and HTTP queries with timeouts and per source budgets"),
            ("resolve", "origin resolution for a prefix with ambiguity preserved"),
            ("compare", "IRR against RPKI and against observed routing"),
            ("sources", "registry of IRR databases, endpoints and quirks"),
        ],
        "api": [
            (
                "parser",
                "def",
                "parse",
                "text: str, source: str",
                "list",
                "RFC 2622",
                "M1",
            ),
            (
                "objects",
                "def",
                "matches_prefix",
                "obj: RouteObject, prefix: str",
                "bool",
                "RFC 2622",
                "M4",
            ),
            (
                "sets",
                "def",
                "expand",
                "name: str, store: Store, depth: int",
                "Expansion",
                "RFC 2622 section 5",
                "M3",
            ),
            (
                "client",
                "async def",
                "query",
                "source: str, needle: str, budget: Budget",
                "list",
                "design",
                "M2",
            ),
            (
                "resolve",
                "async def",
                "origins",
                "prefix: str, sources: list",
                "list",
                "RFC 2622",
                "M4",
            ),
            (
                "compare",
                "def",
                "conflicts",
                "irr: list, roas: list, observed: list",
                "list",
                "design",
                "M5",
            ),
        ],
        "steps": [
            "M1 RPSL parser with round trip preserving comments and source",
            "M2 whois and HTTP clients for the four major databases",
            "M3 set expansion with cycle detection and ambiguity output",
            "M4 prefix origin resolution with provenance per answer",
            "M5 the IRR against RPKI against observed comparison",
            "M6 publication: 0.1.0",
        ],
        "extras": {},
        "cli": "rpslkit origins 1.2.3.0/24 --sources ripncc,radb,nttc --json",
    },
    {
        "name": "lgc",
        "pkg": "lgc",
        "title": "lgc -- looking glass client that returns objects, not terminal text",
        "desc": "Typed looking glass clients: the de-facto LGC and LGS wire protocol, HTTP and "
        "SSH backends, and vendor output parsers that produce bgpspy.codec objects",
        "kw": [
            "looking-glass",
            "lgc",
            "lgs",
            "bgp",
            "operations",
            "parsers",
            "frr",
            "bird",
        ],
        "why": (
            "The last mile of every looking glass is text: someone parses show ip bgp output "
            "with a regular expression written in a hurry. The de-facto LGC and LGS protocol has "
            "no Python client, the old looking-glass package died in 2019, and pybird only "
            "covers BIRD. lgc is a client library with one promise: every query returns typed "
            "objects from bgpspy, and where a device can only give text a named "
            "parser with tests owns the conversion. It is read only by construction, which is "
            "the property that lets you point it at production.",
        ),
        "docs": [
            {
                "label": "LGC and LGS protocol",
                "status": "de-facto practice",
                "date": "-",
                "why": "the request, response and progress framing used by open source looking glasses",
            },
            {
                "label": "FRR and BIRD command interfaces",
                "status": "implementation practice",
                "date": "-",
                "why": "vtysh, the FRR REST API and birdc JSON output",
            },
            {
                "n": "4271",
                "status": "Draft Standard",
                "date": "2006-01",
                "why": "the semantics every parser ultimately claims to render",
            },
        ],
        "errata": [
            "LGC, LGS, FRR and BIRD interfaces are not specifications with errata: pin versions in fixtures and treat output drift as a bug in the parser, not the device.",
            "Vendor text formats change between releases without notice, which is why every parser needs a captured fixture per version.",
        ],
        "prior": [
            {
                "name": "looking-glass",
                "version": "1.0.4",
                "date": "2019-03-26",
                "note": "a web visualisation tool, abandoned",
            },
            {
                "name": "pybird",
                "version": "1.2.0",
                "date": "2023-02-08",
                "note": "BIRD only, no typed BGP objects",
            },
            {
                "name": "lgc, birdc, frr, gobgp, quagga",
                "version": "-",
                "date": "-",
                "note": "all free on PyPI (2026-11-05)",
            },
        ],
        "gaps": [
            "an LGC and LGS client with capability discovery, timeouts and an allow list of query types",
            "parsers per device and version producing bgpspy.codec objects rather than strings",
            "RIB, RIB-in, RIB-out and per-prefix detail queries with one return type",
            "read only enforcement in the type system, so a caller cannot send a configuration command by accident",
            "concurrent multi site queries with per site latency and error accounting",
        ],
        "nongoals": [
            "a web front end or the RIB viewer itself; it returns objects you can render",
            "device configuration or any write path, ever",
            "generic network automation, which is scrapli, netmiko and napalm territory",
        ],
        "mods": [
            ("protocol", "LGC and LGS framing, request types and progress reporting"),
            ("transport", "HTTP, SSH and raw TCP backends with budgets and host keys"),
            ("parsers", "per vendor and version output conversion into typed objects"),
            (
                "query",
                "the typed query surface: rib, ribin, ribout, detail, traceroute",
            ),
            ("sites", "registry of looking glasses with capabilities and health"),
            ("guard", "read only enforcement and an explicit allow list"),
            ("federation", "concurrent queries across sites with per site accounting"),
        ],
        "api": [
            (
                "protocol",
                "def",
                "encode_request",
                "query: Query",
                "bytes",
                "design",
                "M2",
            ),
            (
                "protocol",
                "def",
                "decode_response",
                "raw: bytes",
                "Response",
                "design",
                "M2",
            ),
            (
                "transport",
                "async def",
                "call",
                "site: Site, query: Query, budget: Budget",
                "Response",
                "design",
                "M2",
            ),
            (
                "parsers",
                "def",
                "parse_rib",
                "text: str, flavour: str",
                "list",
                "RFC 4271",
                "M3",
            ),
            (
                "query",
                "async def",
                "rib",
                "site: Site, prefix: str",
                "list",
                "RFC 4271",
                "M1",
            ),
            (
                "query",
                "async def",
                "detail",
                "site: Site, prefix: str",
                "list",
                "RFC 4271",
                "M1",
            ),
            (
                "guard",
                "def",
                "assert_read_only",
                "query: Query",
                "None",
                "design",
                "M1",
            ),
            (
                "federation",
                "async def",
                "query_many",
                "sites: list, query: Query",
                "list",
                "design",
                "M5",
            ),
        ],
        "steps": [
            "M1 the query and result model plus read only enforcement",
            "M2 LGS and LGC transport with capability discovery",
            "M3 FRR and BIRD parsers with captured fixtures per version",
            "M4 SSH and HTTP backends with host key pinning",
            "M5 multi site federation with per site accounting",
            "M6 publication: 0.1.0 with a worked example composing rpkit state",
        ],
        "extras": {"codec": [("bgpspy", "0.0.1")]},
        "cli": "lgc query --site route-server-example --prefix 1.2.3.0/24 --detail --json",
    },
    {
        "name": "miblang",
        "pkg": "miblang",
        "title": "miblang -- SMIv2 module parsing that says which edition an answer came from",
        "desc": "Parses SMIv2 MIB modules into an OID-addressed object tree: the macro forms, the RFC 2579 textual conventions, RFC 2580 conformance statements, and the ITU-T formal-description catalogue as a digest-pinned module source",
        "kw": [
            "mib",
            "smi",
            "smiv2",
            "snmp",
            "oid",
            "network-management",
            "rfc2578",
            "rfc2579",
            "itu-t",
        ],
        "why": (
            "snmpy carries about 150 KB of hand-maintained management-information code and not one line of "
            "grammar: mib_view.py is 40,505 bytes of hand-written per-MIB views, mib.py is 25,969 bytes of "
            "hand-copied OID constants whose own header cites RFC 1156, a HISTORIC document obsoleted by the "
            "MIB-II of RFC 1213, and across all 70 of its python files there is exactly one stray "
            "NOTIFICATION-TYPE token and no MODULE-IDENTITY or OBJECT-TYPE anywhere. Every MIB it speaks was "
            "transcribed by hand, and a transcription is where an OID goes wrong in silence. The corpus a "
            "reader would consume is published and machine-shaped: the ITU-T formal-descriptions catalogue "
            "holds 977 normative artifacts in ASN.1, MIB, GDMO, ABNF, JSON, XML, TTCN-3 and seven other "
            "languages, each row keyed by Recommendation, approval date, language, module name and OID, and "
            "each artifact served unauthenticated at HTTP 200 from a stable per-module URL (measured "
            "2026-11-05). What is missing is a stdlib-only reader that turns those modules into an OID tree "
            "able to name the edition an answer came from. pysmi 2.0.0 does this job and is current, and it "
            "is declined as a dependency because lark, Jinja2 and requests arrive attached to it; that trade, "
            "and the creation of this shell against the no-new-shells rule, are recorded with their evidence "
            "in PORTFOLIO.md sections 5 and 7."
        ),
        "docs": [
            {
                "n": "2578",
                "status": "Internet Standard (STD 58)",
                "date": "1999-04",
                "why": "SMIv2 itself: the MODULE-IDENTITY, OBJECT-TYPE, OBJECT-IDENTITY and NOTIFICATION-TYPE macros and their ASN.1 mapping, which is the grammar this parses",
            },
            {
                "n": "2579",
                "status": "Internet Standard (STD 58)",
                "date": "1999-04",
                "why": "the TEXTUAL-CONVENTION macro that RFC 2578 section 7.1.5 defers to, and the initial convention set every deployed module imports",
            },
            {
                "n": "2580",
                "status": "Internet Standard (STD 58)",
                "date": "1999-04",
                "why": "MODULE-COMPLIANCE, AGENT-CAPABILITY and the group forms: conformance as data rather than as prose",
            },
            {
                "n": "1213",
                "status": "Internet Standard (STD 17)",
                "date": "1991-03",
                "why": "MIB-II, the module a reader has to get right first and the one snmpy's constants are a hand copy of, updated by RFC 2011, RFC 2012 and RFC 2013",
            },
            {
                "n": "1902",
                "status": "Draft Standard (Obsolete)",
                "date": "1996-01",
                "why": "the SMI text older modules were written against, obsoleted by RFC 2578 yet still parsed in practice, so the reader must accept both and say which one it saw",
            },
            {
                "label": "ITU-T Recommendations formal descriptions catalogue",
                "status": "operational catalogue, page marked for deactivation",
                "date": "-",
                "why": "977 machine-readable normative artifacts keyed by Recommendation, approval date, language, module name and OID; measured 2026-11-05, and the module corpus this project reads once itulib mirrors it",
            },
        ],
        "errata": [
            "RFC 2579 carries 3 verified errata (rfclib, 2026-10-29): parse the corrected text, and record which one a fixture was taken from.",
            "RFC 2578 and RFC 2580 report no errata, but RFC 1213 is updated by RFC 2011, RFC 2012 and RFC 2013, so an interfaces or IP group answer has to name the updating document as well as the base one.",
            "The catalogue page announces its own deactivation in favour of MyWorkspace, and its language filter is an ASP.NET postback rather than a queryable endpoint: a GET with language=MIB still returns the unfiltered 977 rows (measured 2026-11-05), so enumeration must walk the per-recommendation listings and pin digests.",
        ],
        "prior": [
            {
                "name": "pysmi",
                "version": "2.0.0",
                "date": "2026-04-26",
                "note": "the incumbent, and current: a pure-Python SNMP/SMI MIB parsing and conversion library whose runtime deps are lark, Jinja2 and requests (lextudio/pysmi). Declined as a dependency rather than ignored: no project here can carry a grammar toolkit, a template engine and an HTTP client in order to read a text file.",
            },
            {
                "name": "pysnmp",
                "version": "7.1.16",
                "date": "-",
                "note": "what pysmi is developed against; the protocol itself is already spoken here by snmpy, which is why this project stops at what a name means",
            },
            {
                "name": "mibkit, smikit, mibble, pymib",
                "version": "-",
                "date": "2026-11-05",
                "note": "each free on both PyPI signals and each refused: one keystroke from 6, 5, 6 and 24 live names respectively against a snapshot of 931,439 canonical names (names.py --index). miblang has zero live neighbours.",
            },
        ],
        "gaps": [
            "a stdlib-only SMIv2 reader, because the incumbent brings three runtime dependencies along with the parser",
            "an OID answer that carries its edition: which module, which version of that module, and which publisher put it where",
            "a way to notice that a deployed table was transcribed from an obsolete document, which is what snmpy's mib.py header admits it is",
            "MIB modules read from a corpus with digests rather than from a directory of files of unknown vintage",
        ],
        "nongoals": [
            "the SNMP protocol: snmpy speaks it, and miblang only answers what a name means and where it sits in the tree",
            "agent or manager behaviour: no transport, no table storage, no set handling",
            "GDMO and the ITU-T management definitions that predate SMIv2, a different notation and a different grammar even though the catalogue lists them",
            "MIB to Python code generation for agent frameworks: what a generated view buys over a resolver is unproven here",
        ],
        "mods": [
            (
                "lexer",
                "the comment, quoting, OID-literal and continuation rules every macro form sits inside",
            ),
            (
                "grammar",
                "the RFC 2578 macro forms and the RFC 2579 TEXTUAL-CONVENTION form, kept as syntax rather than as a tree of dicts",
            ),
            (
                "resolve",
                "cross-module imports and the OID tree in both directions, with the module edition attached to every answer",
            ),
            (
                "conventions",
                "the RFC 2579 conventions and their SUB-TYPE ranges expressed as asn1core constraints, not as a second type system",
            ),
            (
                "conformance",
                "MODULE-COMPLIANCE and AGENT-CAPABILITY reduced to an obligation set a test can check",
            ),
            (
                "catalogue",
                "the ITU-T formal-description artifacts itulib mirrors: Recommendation, edition, language, module, OID and digest",
            ),
        ],
        "api": [
            ("lexer", "def", "lex", "text: str", "list[Token]", "RFC 2578", "M1"),
            (
                "grammar",
                "def",
                "module_identity",
                "tokens: Sequence[Token]",
                "ModuleHeader",
                "RFC 2578",
                "M1",
            ),
            (
                "grammar",
                "def",
                "object_type",
                "tokens: Sequence[Token]",
                "Object",
                "RFC 2578",
                "M1",
            ),
            (
                "resolve",
                "def",
                "load",
                "path: Path, *, imports: Imports | None",
                "Module",
                "RFC 2578",
                "M2",
            ),
            ("resolve", "def", "resolve", "name: str", "Object", "RFC 2578", "M2"),
            ("resolve", "def", "index", "oid: str", "Object | None", "RFC 2578", "M2"),
            (
                "conventions",
                "def",
                "textual_convention",
                "name: str",
                "Constraint",
                "RFC 2579",
                "M3",
            ),
            (
                "conformance",
                "def",
                "compliance",
                "module: str",
                "ComplianceSet",
                "RFC 2580",
                "M4",
            ),
            (
                "catalogue",
                "def",
                "modules_of",
                "rec: str, *, edition: str",
                "list[Artifact]",
                "ITU-T",
                "M5",
            ),
            ("resolve", "def", "provenance", "oid: str", "Provenance", "design", "M5"),
        ],
        "steps": [
            "M1 tokenizer plus the MODULE-IDENTITY, OBJECT-TYPE and TEXTUAL-CONVENTION forms, proven against published modules byte for byte",
            "M2 cross-module imports and the resolver, answering name to OID and OID to name with the edition attached",
            "M3 the RFC 2579 conventions and their SUB-TYPE ranges as asn1core constraints rather than a parallel type system",
            "M4 RFC 2580 conformance statements reduced to an obligation set",
            "M5 the ITU-T formal-description catalogue through primarysource's itu collection, with digest verification and edition pinning: blocked until that collection mirrors artifacts as well as prose",
            "M6 publication: 0.1.0 with a measured claim, how many published modules parse and how many fail and why",
        ],
        "extras": {
            "catalogue": [("primarysource", "0.1")],
            "conventions": [("asn1core", "0.1")],
        },
        "cli": "miblang resolve IF-MIB::ifPhysAddress --prove",
    },
]

OPEN_QUESTIONS: dict[str, list[str]] = {
    "rpkit": [
        "rsync or RRDP first: rsync is universal, RRDP is the future and the easier test target",
        "repository cache format, and whether it is shared with rtrkit on disk",
    ],
    "rtrkit": [
        "does the server hold a full assertion set or stream from rpkit incrementally",
        "M5 (drive it from an rpkit assertion stream) has no row: add one once the question above is settled, or drop the rung",
    ],
    "lgc": [
        "M4 (SSH and HTTP backends with host key pinning) has no row; transport.call sits on M2: add a pinning row on M4, or fold M4 into M2",
    ],
    "miblang": [
        "M5 depends on itulib mirroring artifacts and not only prose: its registry is 16 editions of the ASN.1 series today, so the catalogue work is a prerequisite rather than a rung, and no M5 row can be closed before it",
        "whether snmpy's hand-written mib_view.py is regenerated from miblang output, retired module by module in favour of the resolver, or left alone: the 40,505 bytes exist and one of the three has to be said out loud",
    ],
}
