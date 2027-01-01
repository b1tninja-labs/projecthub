"""The portfolio as data: every project, its kind, tier, wave and state, the waves' exit tests, and the open
decisions. Read from the files that already say so; nothing here is a second copy of a fact.

Sources, in order of authority:

- PORTFOLIO.md section 4 (tiers), section 7 (waves and their exit tests) and section 9 (decisions that need a
  human). Waves and decisions are parsed from the prose, so the board quotes the plan rather than
  paraphrasing it.
- projecthub.shells.data.position.POSITION for the generated shells' tier, wave and dependency arrows (itself
  a transcription of PORTFOLIO.md sections 4 and 6, checked by the shell generator's own tests).
- the disk, through deps.py, for whether a project is absent, a plan, a shell or code, and its obligation
  table (ROADMAP.md, or PLAN.md where a project plans there) for how many rows are done.
- each checkout's git remote for its GitHub repository, so a renamed repository (pyrwhois -> registrata) is
  read, not remembered.

The few projects outside POSITION are listed in EXTRA with the PORTFOLIO.md section they come from. Every one
of them is also a row of that document - sections 3 and 4 - which `mentioned_in` checks, because an entry
whose source nobody wrote down is a project the plan does not know about.
"""

from __future__ import annotations

from projecthub.data import POSITION

import pathlib
import re
import subprocess
from dataclasses import dataclass, field

KINDS = ("Library", "Service", "Plan", "Reference", "Tooling")


def directories() -> dict[str, str]:
    """Project name -> checkout folder, for the projects whose folder carries another name. The map lives in
    the roadmap grammar (`db.parser.DIRECTORIES`), which evidence, mutation and project_dir already read, so
    there is one copy of it."""
    from projecthub.db import parser

    return dict(parser.DIRECTORIES)


# Projects the generator does not position: (kind, tier, wave, directory, what it is, source), plus an
# optional seventh member, the names it depends on (PORTFOLIO.md section 6, "an arrow means cannot deliver
# behaviour without"), which `entries()` carries into `Entry.depends`, so `projecthub graph` and a generated
# docs/plan.md both see it. Tier and wave 0 mean untiered and unsequenced, which is not the same as Wave 0
# (hygiene). The "what" is PORTFOLIO.md's own wording where it has some.
EXTRA: dict[
    str,
    tuple[str, int, int, str, str, str]
    | tuple[str, int, int, str, str, str, tuple[str, ...]],
] = {
    "asn1core": (
        "Library",
        1,
        1,
        "asn1core",
        "DER and X.509 codec that keeps the bytes it parsed",
        "PORTFOLIO.md s4 Tier 1, s7 wave 1",
    ),
    "certledger": (
        "Service",
        1,
        1,
        "certledger",
        "independent CT acquisition and publication",
        "PORTFOLIO.md s4 Tier 1, s7 wave 1",
        # pkix for cl.dane-topmost-signed-by (RFC 7671 s5.2.3 para 10); asn1core for I3; ctspy is a runtime
        # dependency in its pyproject (round 12)
        ("asn1core", "pkix", "ctspy"),
    ),
    "namespy": (
        "Library",
        1,
        4,
        "namespy",
        "DNS with an iterative resolver, DNSSEC, DoT and DoH",
        "PORTFOLIO.md s4 Tier 1, s7 wave 4",
    ),
    "keyproof": (
        "Plan",
        1,
        3,
        "keyproof",
        "a public register of demonstrated key compromise",
        "PORTFOLIO.md s4 Tier 1: 'merit says Tier 1; cost says wave 3'",
    ),
    "localns": (
        "Plan",
        5,
        4,
        "localns",
        "link-local naming: mDNS, LLMNR, NBNS",
        "PORTFOLIO.md s4 Tier 5, s7 wave 4",
    ),
    "trustatlas": (
        # Reclassified Plan -> Tooling by the owner on 2026-11-14: stdlib-only fetchers under tools/ with a test
        # suite and a pyproject, so its rows can be leased. The web app stays unbuilt (PLAN.md's gating rule).
        "Tooling",
        0,
        0,
        "trustatlas",
        "the trust-anchor supply chain, mapped",
        "owner 2026-11-14: Tooling (fetchers and joins); PORTFOLIO.md s5 still holds the site unbuilt",
        # asn1core, called by path (check_spki_artifact.py, host_reach.py), never imported: an edge all the same,
        # and the one the evidence sandbox needs to extract beside trustatlas.
        ("asn1core",),
    ),
    "winhive": (
        "Plan",
        0,
        0,
        "winhive",
        "Windows registry hive files, read offline; Microsoft has published no specification of the file",
        "PORTFOLIO.md s4, 2026-11-17; name free, no live one-keystroke neighbour (snapshot 936266)",
    ),
    "authroots": (
        "Plan",
        0,
        0,
        "authroots",
        "certificate stores shipped in an official Windows image or cumulative update",
        "PORTFOLIO.md s4, 2026-11-17; name free, no live one-keystroke neighbour (snapshot 936266)",
        ("iso9660", "udfvol", "wimwire", "cabread", "pkix", "winhive"),
    ),
    "itrust": (
        "Plan",
        0,
        0,
        "itrust",
        "certificate stores shipped in an official macOS or iOS restore image",
        "PORTFOLIO.md s5, 2026-11-16; requested name, one keystroke from live trust and vtrust",
        ("archivekit", "plistwire", "aeawire", "udifwire", "apfswire", "img4wire"),
    ),
    # Scaffolded 2026-12-12 to hold the primitives tlskit, sshkit and rdpkit need. No arrow until the owner decides
    # that tlskit depends on it (cryptokit/ROADMAP.md, D1 and D2).
    "cryptokit": (
        "Library",
        0,
        0,
        "cryptokit",
        "cryptographic primitives in Rust, to be moved out of tlskit so that each consumer takes only its pieces: hashes, ciphers, public key and post-quantum; no third-party dependency; nothing implemented; publish = false",
        "PORTFOLIO.md s3 and s10 (registered 2026-12-12; https://github.com/b1tninja-labs/cryptokit, public); name picked by the owner, free on crates.io that day, taken on PyPI and npm, shared with Apple CryptoKit, trademarks unchecked",
        (),
    ),
    # Scaffolded 2026-12-13. rdpkit's Windows host tool is the intended consumer; no arrow until it depends on it.
    "sspikit": (
        "Library",
        0,
        0,
        "sspikit",
        "a safe Rust API over Windows SSPI, client and server, for Negotiate, Kerberos and NTLM with the current user's credentials; no third-party dependency; Kerberos not yet run; publish = false",
        "PORTFOLIO.md s3 and s10 (registered 2026-12-13; local only, no remote); free on crates.io, PyPI and npm that day, NuGet and trademarks unchecked",
        (),
    ),
    # The RDP, CTAP and WebAuthn kits were registered as plan directories (2026-12-02); rdpkit became a Rust
    # crate the same day (RUST_OWNED), ctapkit and webauthnkit stay plans: each is built from the published
    # specifications, read through primarysource, and none is sequenced, so all three are untiered (0, 0) and
    # carry no dependency arrow. An arrow means "cannot deliver behaviour without"; whether webauthnkit
    # needs ctapkit, or either needs asn1core, is an open decision in each ROADMAP.md, not an arrow yet.
    "rdpkit": (
        "Library",
        0,
        0,
        "rdpkit",
        "an offline Remote Desktop Protocol codec in Rust, built from the Microsoft Open Specifications and the ITU recommendations under them: TPKT and X.224 connection request and confirm today, with MCS, capabilities, input, channels and the WebAuthn and USB redirection PDUs planned; no I/O in the core, no third-party RDP library wrapped, publish = false",
        "PORTFOLIO.md s3 (registered as a plan directory 2026-12-02, a Rust crate the same day; https://github.com/b1tninja-labs/rdpkit); requested name, one keystroke from live cdpkit, dpkit, rdkit, repkit and rtpkit",
        (),
    ),
    # tpmkit: registered 2026-12-14 as a Rust workspace at the owner's request, beside cardkit (a TPM 2.0 speaks
    # its own command structures, not APDUs, so it is not a cardkit crate). Untiered and unsequenced; no
    # dependency arrow: a shared signing interface with piv-card, ctapkit and webauthnkit is a later decision.
    "tpmkit": (
        "Library",
        0,
        0,
        "tpmkit",
        "a TPM 2.0 protocol library in Rust: command and response marshalling, handles, sessions and authorization, with a Transport trait and no I/O in the core crate; TIS/CRB, tpmrm0, Windows TBS and simulator transports are separate crates; blocked on a TCG specification source (none is served by primarysource), publish = false",
        "PORTFOLIO.md s3 (registered 2026-12-14; local repository, no GitHub remote yet); requested name, crates.io name free on 2026-12-14",
        (),
    ),
    # yubikeykit and vtpmkit: registered 2026-12-20 as Rust workspaces at the owner's request, for the passkey,
    # smart-card, virtual TPM, CCID and YubiKey work. Untiered and unsequenced; no dependency arrow: whether
    # yubikeykit takes a path dependency on cardkit and vtpmkit on tpmkit is decision D3 in each ROADMAP.md.
    "yubikeykit": (
        "Library",
        0,
        0,
        "yubikeykit",
        "the Yubico-specific parts of a YubiKey as typed, I/O-free Rust: the management and one-time-password interfaces, the OATH applet and Yubico's additions to PIV; CCID, APDU and standard PIV stay in cardkit, FIDO in ctapkit; blocked on a Yubico source (none is served by primarysource), publish = false",
        "PORTFOLIO.md s3 (registered 2026-12-20; local repository, no GitHub remote yet); requested name, crates.io name free on 2026-12-20",
        (),
    ),
    "vtpmkit": (
        "Library",
        0,
        0,
        "vtpmkit",
        "a software TPM 2.0 device in Rust: the end of tpmkit's wire that receives a command buffer and returns a response buffer, for tests, a TPM-backed signing seam and lab use; never presented as hardware, memory only unless decided otherwise, publish = false",
        "PORTFOLIO.md s3 (registered 2026-12-20; local repository, no GitHub remote yet); requested name, crates.io name free on 2026-12-20",
        (),
    ),
    # gpgkit: registered 2026-12-23 at the owner's request. Untiered and unsequenced; no dependency arrow yet (the
    # owner said it may use cryptokit).
    "gpgkit": (
        "Library",
        0,
        0,
        "gpgkit",
        "GnuPG and OpenPGP card protocols as typed, I/O-free Rust; CCID and APDU stay in cardkit, Yubico's additions in ybkit, OpenPGP packets in pgpenv; blocked on the OpenPGP card specification (not served by primarysource), publish = false",
        "PORTFOLIO.md s3 (registered 2026-12-23; local repository, no GitHub remote yet); requested name, crates.io name free on 2026-12-23",
        (),
    ),
    # stunkit: registered 2026-12-27 at the owner's request, a Rust crate. Untiered and
    # unsequenced; no dependency arrow: its one dependency, cryptokit, exists. turnkit (Python) is not one.
    "stunkit": (
        "Library",
        0,
        0,
        "stunkit",
        "STUN, TURN and ICE in Rust: a sans-I/O codec and state machines plus the stunrelay relay server; STUN, TURN, the ICE agent and the stunrelay relay built, publish = false",
        "PORTFOLIO.md s3 (registered 2026-12-27; local repository, no GitHub remote yet); requested name, crates.io name free on 2026-12-27",
        (),
    ),
    # sdpkit: registered 2026-12-27 at the owner's request, a Rust crate with the first milestone built. Untiered
    # and unsequenced; no dependency arrow: it has none.
    "sdpkit": (
        "Library",
        0,
        0,
        "sdpkit",
        "SDP in Rust: a sans-I/O, no_std parser and writer with typed ICE, DTLS, SCTP and RTP media attributes, BUNDLE resolution and trickle ICE fragments, usable by any protocol; offer/answer is not built, publish = false",
        "PORTFOLIO.md s3 (registered 2026-12-27; local repository, no GitHub remote yet); requested name, crates.io name free on 2026-12-27",
        (),
    ),
    # sctpkit: registered 2026-12-27 at the owner's request, a Rust crate with the first milestone built. Untiered
    # and unsequenced; no dependency arrow: its one dependency, cryptokit, exists.
    "sctpkit": (
        "Library",
        0,
        0,
        "sctpkit",
        "SCTP in Rust: a sans-I/O association over a packet transport such as DTLS; the codec and establishment are built, user data and data channels are not, publish = false",
        "PORTFOLIO.md s3 (registered 2026-12-27; local repository, no GitHub remote yet); requested name, crates.io name free on 2026-12-27",
        (),
    ),
    # srtpkit: registered 2026-12-27 at the owner's request, a Rust crate that took the name from the Python
    # project (now srtpy). Untiered and unsequenced; no dependency arrow: its one dependency, cryptokit, exists.
    "srtpkit": (
        "Library",
        0,
        0,
        "srtpkit",
        "SRTP and SRTCP in Rust: a sans-I/O, no_std sender and receiver for the DTLS-SRTP profiles that refuses nonce reuse; MKI, header extension encryption and Cryptex are not built, publish = false",
        "PORTFOLIO.md s3 (registered 2026-12-27; local repository, no GitHub remote yet); the name was the Python project's until it was renamed srtpy",
        (),
    ),
    # Host, protocol, client and a preview1 proof (2026-12-06), public since 2026-12-12. rdpkit consumes it and does not need it to deliver, so no
    # arrow in either direction.
    "wasihost": (
        "Library",
        0,
        0,
        "wasihost",
        "a loopback host that grants named, versioned capabilities to a WebAssembly app in the browser over one WebSocket, with the client the app links in; publish = false",
        "PORTFOLIO.md s3 and s10 (registered 2026-12-06; b1tninja-labs/wasihost public since 2026-12-12); name chosen by the owner, free on crates.io, npm and PyPI that day, trademarks unchecked",
        (),
    ),
    # imgkit (2026-12-16): the qemu-img role in Rust. Created because a raw Debian GNU/Hurd image had to boot under
    # Hyper-V and nothing here could write a VHD. vhdkit is read-only by its own invariant, so conversion and creation
    # live here; imgkit is meant to read through vhdkit. Untiered, unsequenced, imports nothing. Private GitHub repository
    # https://github.com/b1tninja-labs/imgkit created 2026-12-16. The crates.io name is already taken (found 2026-12-16), so publish = false stays until the owner chooses.
    "imgkit": (
        "Library",
        0,
        0,
        "imgkit",
        "disk image conversion and inspection in Rust, the qemu-img role: raw to fixed VHD first, then VHD and VHDX writers and qcow2; publish = false",
        "PORTFOLIO.md s3 (created 2026-12-16 at the owner's instruction after the Hurd image needed a VHD; crates.io name `imgkit` already taken; https://github.com/b1tninja-labs/imgkit, private)",
        (),
    ),
    # hvworker (2026-12-17): a user-mode virtual machine monitor on the Windows Hypervisor Platform, the host side of a
    # VM in Rust, so integration channels can be offered from our own process (Microsoft's worker is the only party
    # seen offering them). Created at the owner's instruction after hyperward's analysis of vmiccore, vmicvdev and
    # vmbuspiper. Untiered, unsequenced, imports nothing; a plan with a placeholder crate. No GitHub repository.
    # Working name (D1), free on crates.io and PyPI on 2026-12-17; publish = false.
    "hvworker": (
        "Library",
        0,
        0,
        "hvworker",
        "a user-mode VM monitor on the Windows Hypervisor Platform: guest partitions, virtio first, VMBus and the integration services if the platform allows; plan and placeholder crate only; publish = false",
        "PORTFOLIO.md s3 and s10 (registered 2026-12-17 at the owner's instruction; local only, no remote); name is a working choice, free on crates.io and PyPI that day, trademarks unchecked",
        (),
    ),
    "ctapkit": (
        "Plan",
        0,
        0,
        "ctapkit",
        "a FIDO CTAP2 client and a virtual authenticator, built from the FIDO Alliance specifications",
        "PORTFOLIO.md s5, 2026-12-02; requested name, one keystroke from live capkit, chapkit, crapkit and tapkit",
    ),
    "webauthnkit": (
        "Plan",
        0,
        0,
        "webauthnkit",
        "relying-party verification of Web Authentication ceremonies, built from the W3C specification",
        "PORTFOLIO.md s5, 2026-12-02; name free, no live one-keystroke neighbour",
    ),
    "pkikit": (
        "Plan",
        0,
        0,
        "pkikit",
        "a private PKI: a certificate authority core, a registration authority and enrollment server (EST, then ACME, then CMP) and an optional web interface; the enrollment client stays enrollkit",
        "PORTFOLIO.md s5, 2026-12-14; requested working name, one keystroke from live kikit, pikit, pkgkit, pki-kit, psikit and puikit",
        ("asn1core", "pkix", "sigwire", "signeddata", "enrollkit"),
    ),
    "iso9660": (
        "Library",
        0,
        0,
        "iso9660",
        "ISO/IEC 9660 volume and file structure, from ECMA-119 5th edition",
        "reader landed 2026-11-17 against the imported ECMA-119 5th edition; name free (snapshot 936266)",
    ),
    "plistwire": (
        "Plan",
        0,
        0,
        "plistwire",
        "Apple property lists, XML from the published DTD and binary from Apple's encoder",
        "PORTFOLIO.md s4, 2026-11-17; name free, no live one-keystroke neighbour (snapshot 936266)",
    ),
    "img4wire": (
        "Plan",
        0,
        0,
        "img4wire",
        "IMG4, IM4P, and IM4M as DER values, with no Apple field specification found",
        "PORTFOLIO.md s4, 2026-11-17; name free, no live one-keystroke neighbour (snapshot 936266)",
        ("asn1core", "lzfsewire"),
    ),
    "lzfsewire": (
        "Library",
        0,
        0,
        "lzfsewire",
        "LZFSE and LZVN block streams; raw and LZVN decode in Python and Rust",
        "PORTFOLIO.md s4, 2026-11-17; name free, no live one-keystroke neighbour (snapshot 936266)",
    ),
    "apfswire": (
        "Plan",
        0,
        0,
        "apfswire",
        "read-only Apple File System containers from Apple's reference",
        "PORTFOLIO.md s4, 2026-11-17; name free, no live one-keystroke neighbour (snapshot 936266)",
    ),
    "udifwire": (
        "Plan",
        0,
        0,
        "udifwire",
        "UDIF disk images; no Apple specification of the trailer was found",
        "PORTFOLIO.md s4, 2026-11-17; name free, no live one-keystroke neighbour (snapshot 936266)",
        ("plistwire", "archivekit", "lzfsewire"),
    ),
    "aeawire": (
        "Plan",
        0,
        0,
        "aeawire",
        "Apple Encrypted Archive; no container layout was found",
        "PORTFOLIO.md s4, 2026-11-17; name free, no live one-keystroke neighbour (snapshot 936266)",
        ("lzfsewire",),
    ),
    "wimwire": (
        "Library",
        0,
        0,
        "wimwire",
        "uncompressed Windows Imaging files, from Microsoft's format paper",
        "PORTFOLIO.md s4, 2026-11-17; name free, no live one-keystroke neighbour (snapshot 936266)",
    ),
    "cabread": (
        "Library",
        0,
        0,
        "cabread",
        "one cabinet, including MSZIP and LZX, and a member continued into the next cabinet",
        "moved from pkix.cab on 2026-11-17; name free, no live one-keystroke neighbour (snapshot 936266)",
    ),
    "regfwire": (
        "Plan",
        0,
        0,
        "regfwire",
        "not a second hive reader; the hive file is winhive",
        "PORTFOLIO.md s4, 2026-11-17; name free, and the reader was placed under winhive",
    ),
    "udfvol": (
        "Library",
        0,
        0,
        "udfvol",
        "ECMA-167 3rd edition volumes; the UDF revisions in ECMA TR/112 are not read yet",
        "reader landed 2026-11-17 against the imported ECMA-167 3rd edition; name free (snapshot 936266)",
    ),
    # Hand-written like namespy. Scaffolded 2026-12-13; on 2026-12-14 pathattr, asnkit, bgpfeed, bmpkit, routevalid
    # and then rpslkit became its modules (bgpspy/docs/merge-plan.md) and left the registry, so their old
    # names are not projects. Their repositories and directories were deleted the same day.
    # Tier and wave are those of routevalid, the earliest of the merged projects,
    # pending the owner.
    "bgpspy": (
        "Library",
        2,
        2,
        "bgpspy",
        "BGP in pure Python: the message codec, a receive-only speaker, MRT archives, public route feeds, BMP, route validation and IRR data (RPSL)",
        "PORTFOLIO.md s3 and s4; merged 2026-12-14 (bgpspy/docs/merge-plan.md); https://github.com/b1tninja-labs/bgpspy",
        ("rpkit", "rtrkit"),
    ),
    # Hand-written. Created 2026-12-14 at the owner's request: IP address enrichment from open data, on bgpspy.
    "ipcontext": (
        "Library",
        0,
        0,
        "ipcontext",
        "what is known about an IP address: registry, origin AS, RPKI state, geofeed and DB-IP location, reverse DNS and RDAP, from open data kept on disk",
        "PORTFOLIO.md s3; created 2026-12-14; https://github.com/b1tninja-labs/ipcontext",
        # bgpspy is the runtime dependency; namespy and registrata are the rdns and rdap extras
        ("bgpspy", "namespy", "registrata"),
    ),
    "registrata": (
        "Library",
        0,
        0,
        "pyrwhois",
        "registration data: an RFC 2167 RWhois client and server, plus experimental WHOIS and RDAP behind one lookup model",
        "PORTFOLIO.md s3 (implemented, not yet sequenced into a tier)",
        # idnawire for hosts.registrable-idna2008 (its only runtime dependency)
        ("idnawire",),
    ),
    # Support libraries, created 2026-11-13 under PORTFOLIO.md s9 item 14 and s2's self-sufficiency principle:
    # untiered, unsequenced, outside the two-project rule. `sigprim` merged into `sigwire[verify]` (item 15).
    "archivekit": (
        "Library",
        0,
        0,
        "archivekit",
        "bounded, streaming, byte-faithful readers for tar, cpio, ar, zip and the compression formats under them",
        "PORTFOLIO.md s4 support libraries; s9 item 14",
    ),
    "sigwire": (
        "Library",
        0,
        0,
        "sigwire",
        "lightweight signature formats, with strict verification (`sigwire[verify]`) over `cryptography`",
        "PORTFOLIO.md s4 support libraries; s9 item 15 (sigprim merged in)",
        # No sibling. It carried ("pgpenv",) until round 12: sigwire's armor.py only names pgpenv as the package
        # that owns OpenPGP parsing, it imports nothing from it, and pgpenv declares sigwire[verify], so the edge
        # was stale and pointed the wrong way (a cycle with pgpenv's own).
        (),
    ),
    "gitobj": (
        "Library",
        0,
        0,
        "gitobj",
        "git loose and pack objects, tree ids, SWHIDs and smart HTTP, reading only",
        "PORTFOLIO.md s4 support libraries; s9 items 14 and 15",
        ("archivekit",),
    ),
    "pkgformats": (
        "Library",
        0,
        0,
        "pkgformats",
        "package formats in strict layers: deb, rpm, pacman, apk, xbps, ipk, nix, Gentoo, with PKGBUILD reading",
        "PORTFOLIO.md s4 support libraries; s9 item 15 (owner of the PKGBUILD reader)",
        # sigwire is kept as the planned consumer of signature facts (row pf.sig.swap, "M4 adapter swap"), not an
        # import. pgpenv was dropped in round 12: pf.rpm.issuer says the OpenPGP packet fields belong to sigwire,
        # and pacmandb.py only mentions pgpenv in a docstring.
        ("archivekit", "sigwire"),
    ),
    "pkgtrust": (
        "Tooling",
        0,
        0,
        "pkgtrust",
        "distribution supply-chain measurement: how distributions fetch, verify and patch upstream source",
        "PORTFOLIO.md s3 and s4 measurement tooling",
        # archivekit and pgpenv are planned consumers (ROADMAP rows MV6 and MV8), not imports yet. kconfigpy was
        # dropped in round 12: nothing in pkgtrust names it, and row R165 reads Kconfig itself.
        (
            "archivekit",
            "sigwire",
            "gitobj",
            "pkgformats",
            "pgpenv",
            "attestkit",
            "advisoryformats",
        ),
    ),
    # Support libraries scaffolded in round 4 (2026-11-13), laid out by hand like pkgformats: the shell generator
    # positions only the generated protocol shells, so these, like every support library, live here alone.
    "attestkit": (
        "Library",
        0,
        0,
        "attestkit",
        "SBOM and attestation documents: a neutral BOM model, CycloneDX 1.7 and SPDX 3.0.1 readers and writers, SPDX 2.3, in-toto Statements, SLSA provenance",
        "PORTFOLIO.md s9 item 15 (SBOMs and attestations); support library",
        # pkgformats.vocab for purl; sigwire's DSSE parse layer, and sigwire[verify] for the verify extra; the
        # `sigstore` extra adds asn1core, pkix, signeddata and ctspy. It does not declare tufverify yet: add that
        # edge when its pyproject does.
        ("pkgformats", "sigwire", "asn1core", "pkix", "signeddata", "ctspy"),
    ),
    "advisoryformats": (
        "Library",
        0,
        0,
        "advisoryformats",
        "vulnerability advisory formats (OSV, CVE record, Alpine secdb, Arch tracker, GLSA, CSAF, OpenVEX) with primary and secondary evidence labels",
        "PORTFOLIO.md s4 support libraries; s9 item 15",
        # pkgformats.vocab for purl and versions; devicespy.xmlsafe for GLSA; attestkit declared in round 12
        ("pkgformats", "devicespy", "attestkit"),
    ),
    # Support libraries scaffolded in round 8 (2026-11-13) and registered in round 9, laid out by hand like attestkit.
    "idnawire": (
        "Library",
        0,
        0,
        "idnawire",
        "IDNA 2008 (RFC 5890 to 5893, Punycode RFC 3492): U-label and A-label conversion, the RFC 5892 derived property from unicodedata, contextual and bidi rules, hostile-input limits",
        "PORTFOLIO.md s4 support libraries (idnawire); s9 item 15",
        # standard library only; pkix (names.idn_email) and registrata (hosts.registrable-idna2008) import it, and
        # carry the edge
        (),
    ),
    "tufverify": (
        "Library",
        0,
        0,
        "tufverify",
        "a sans-IO TUF client (specification 1.0.37): root chain, timestamp, snapshot and targets verification with thresholds, rotation and delegations; no network, clock or file code",
        "PORTFOLIO.md s4 support libraries (tufverify); s9 item 15",
        # sigwire[verify] for ed25519, RSASSA-PSS and ECDSA P-256; attestkit will consume it for the Sigstore trusted root
        ("sigwire",),
    ),
    "tlswire": (
        "Library",
        0,
        0,
        "tlswire",
        "a sans-IO TLS 1.3 client handshake engine for QUIC (RFC 9846, which replaced RFC 8446): handshake messages in and out with no record layer, key schedule, exporter; AES-GCM and ChaCha20-Poly1305, x25519 and secp256r1 through `cryptography` primitives only; trust is decided by the caller's authenticator, never the engine",
        "PORTFOLIO.md s4 support libraries (tlswire); s9 item 15",
        # optional, through tlswire.authenticators (the `verify` extra): pkix, sigwire[verify], asn1core, idnawire
        ("pkix", "sigwire", "asn1core", "idnawire"),
    ),
    "quicmux": (
        "Library",
        0,
        0,
        "quicmux",
        "sans-IO QUIC building blocks, client first: variable-length integers, the RFC 9000 packet and frame codecs, RFC 9001 packet and header protection (versions 1 and 2), the Retry integrity tag and version negotiation",
        "PORTFOLIO.md s9 item 15 (QUIC); tlswire's planned consumer; no s4 row yet",
        # imports no sibling; tlswire is integration-tested only, skipped if absent
        (),
    ),
    "proxylens": (
        "Tooling",
        0,
        0,
        "proxylens",
        "a debugging proxy in the manner of Fiddler and Charles: TLS ClientHello server-name reading (RFC 6066), HTTP/1.1 and CONNECT, interception on the portfolio's own PKI, capture",
        "PORTFOLIO.md s3 and s4 debugging proxy; registered 2026-11-15",
        # asn1core, pkix and idnawire are planned imports (wave 2: leaf minting, upstream validation); certforge is
        # planned only and has no directory, so it is not listed until it does. Wave 0 imports nothing.
        ("asn1core", "pkix", "idnawire"),
    ),
    "distbuild": (
        "Tooling",
        0,
        0,
        "distbuild",
        "distribution build reproduction, registered untiered 2026-11-13",
        "PORTFOLIO.md s9 item 15 (registration)",
        ("pkgformats",),
    ),
    # Rust crates registered 2026-11-13 (PORTFOLIO.md s3, s4): untiered, unsequenced, outside the two-project rule.
    # They are Cargo workspaces, not generated shells, so they are laid out by hand here like the support libraries.
    "berkit": (
        "Library",
        0,
        0,
        "berkit",
        "ASN.1 BER and DER in Rust (no_std, no allocation) built from ITU-T X.690 and X.680, with a language-neutral conformance corpus",
        "PORTFOLIO.md s3 and s4 Rust crates (registered 2026-11-13; public on GitHub since 2026-11-14, https://github.com/b1tninja-labs/berkit; not on crates.io)",
        (),
    ),
    "asn1wire": (
        "Library",
        0,
        0,
        "asn1wire",
        "DER and one X.509 certificate in TypeScript, no runtime dependency, no signature check and no trust decision",
        "PORTFOLIO.md s3 and s4 TypeScript library (registered 2026-11-17; not published to npm)",
        (),
    ),
    "vcxtoolkit": (
        "Library",
        0,
        0,
        "vcxtoolkit",
        "VCX serial frames for a VXDIAG dongle: one frame, its checksum and its DD escape",
        "PORTFOLIO.md s3 and s4 Rust crates (registered 2026-11-20; https://github.com/b1tninja-labs/vcxtoolkit; not on crates.io)",
        (),
    ),
    "cardkit": (
        "Library",
        0,
        0,
        "cardkit",
        "six no_std crates under a USB smart-card reader: USB descriptors, CCID, APDU framing and exchange, the PIV model (USB CCID 1.1, NIST SP 800-73-5, ISO/IEC 7816)",
        "PORTFOLIO.md s3 and s4 Rust crates (registered 2026-11-13; public on GitHub since 2026-11-14, https://github.com/b1tninja-labs/cardkit; not on crates.io)",
        (),
    ),
    "piv-card": (
        "Tooling",
        0,
        0,
        "piv-card",
        "PC/SC and PIV card access with a read-only piv-inventory CLI",
        "PORTFOLIO.md s3 and s4 Rust crates (registered 2026-11-13; public on GitHub since 2026-11-14, https://github.com/b1tninja-labs/piv-card; not on crates.io)",
        # path dependencies: cardkit's apdu-core, apdu-exchange and piv-model, and berkit
        ("cardkit", "berkit"),
    ),
    "primarysource": (
        "Reference",
        0,
        0,
        "primarysource",
        "one package: a core plus collections (rfc, itu, nist, usb, zim, cve, ...) behind extras",
        "reference library: PORTFOLIO.md s3 and s4, s9 items 13 and 15 (rfclib, itulib, nistlib, usblib and zimlore moved in and were archived 2026-11-13; cvelib moved in as `cve` and was never registered)",
    ),
    # sdk-forge until 2026-11-12, when it was retired into this repository (PORTFOLIO.md s9 item 12).
    "projecthub": (
        "Tooling",
        0,
        0,
        "projecthub",
        "the planning system, the shell generator, its gates and the git hook",
        "PORTFOLIO.md s3 'Tooling', s9 item 12",
    ),
    # Decided 2026-11-12: a tool for the router firmware build, not a library the portfolio depends on.
    "kconfigpy": (
        "Tooling",
        3,
        0,
        "kconfigpy",
        "explainable Kconfig analysis: a minimal kernel config from hardware, with a reason for every option",
        "decided 2026-11-12: tier 3, unsequenced, not active",
    ),
    # Vehicle tools, registered 2026-11-21. Untiered. spskit was ported Python -> Rust on 2026-11-21
    # and moved to RUST_OWNED (synced, not Python-gated); it reproduces techlinekit's one VIN rule
    # rather than importing it. The Bluetooth MX path is not that import: obdhub path-depends on
    # gattmirror and fakeobd, and voltkit's lab and bench commands start fakeobd and obd-bridge.
    # obd-bridge keeps its own WinRT client and does not depend on gattmirror. PORTFOLIO.md
    # section 6 still draws none of these edges.
    "voltkit": (
        "Tooling",
        0,
        0,
        "voltkit",
        "ELM327 read client for the Voltage Wi-Fi session and a Windows COM port",
        "PORTFOLIO.md s3 (registered 2026-11-21; https://github.com/b1tninja-labs/voltkit; publish = false); voltkit/ROADMAP.md lab and bench commands",
        ("fakeobd", "obd-bridge"),
    ),
    "techlinekit": (
        "Library",
        0,
        0,
        "techlinekit",
        "ACDelco TDS and Techline Connect client: sign-in, licensed downloads, SPS Info, and the launcher handoff; it does not program a vehicle",
        "PORTFOLIO.md s3 (registered 2026-11-21; https://github.com/b1tninja-labs/techlinekit; tdskit refused)",
        (),
    ),
    "spskit": (
        "Library",
        0,
        0,
        "spskit",
        "the GM SPS2 programming request as a Rust crate: the VIT1 getProgrammingData body and the GM J2534 wrapper connect string, built from a saved module read, plus the offline spskit-vit1 CLI; it does not program a vehicle, post to TDS, or open a port",
        "PORTFOLIO.md s3 (registered 2026-11-19; ported to Rust 2026-11-21; https://github.com/b1tninja-labs/spskit)",
        (),
    ),
    # Vehicle format and diagnostics readers, registered 2026-11-21 (PORTFOLIO.md s3). All are offline,
    # open no bus and program no vehicle; none imports another, so each depends on nothing. spswire is a
    # standard-library-only Python reader (HAND_OWNED, Python-gated). The four diagnostics crates -
    # udskit (renamed from udsdiag), isotpkit, mode06kit and gmdtcdb - were ported Python -> Rust on
    # 2026-11-21 (isotpkit's PR merged last) and are in RUST_OWNED (synced, not Python-gated).
    "spswire": (
        "Library",
        0,
        0,
        "spswire",
        "read-only readers for GMG3 SPS update-container formats: the 0x4d uImage LZ77 codec, the U-Boot legacy header, the i.MX6 IVT, the GM .smd PEM bundle and the .mnf release XML; it does not flash, sign or open a device",
        "PORTFOLIO.md s3 (registered 2026-11-21; https://github.com/b1tninja-labs/spswire)",
        (),
    ),
    "isotpkit": (
        "Library",
        0,
        0,
        "isotpkit",
        "an offline ISO 15765-2:2016 (ISO-TP, DoCAN) transport/network-layer codec: it segments a UDS/GMLAN PDU into the four N_PDU types on classic-CAN frames and reassembles them; the transport layer under udskit, importing nothing from it, and it runs no bus",
        "PORTFOLIO.md s3 (registered 2026-11-21; ported to Rust 2026-11-21; https://github.com/b1tninja-labs/isotpkit)",
        (),
    ),
    "udskit": (
        "Library",
        0,
        0,
        "udskit",
        "an offline model of UDS (ISO 14229-1:2013) and GM GMLAN diagnostic services: the SID and NRC catalogs, a request/response PDU codec, and reference catalogs for DIDs, DTCs, RoutineControl, IOControl and SecurityAccess; it opens no bus and writes nothing to a vehicle",
        "PORTFOLIO.md s3 (registered 2026-11-21 as udsdiag; renamed udskit and ported to Rust 2026-11-21; https://github.com/b1tninja-labs/udskit)",
        (),
    ),
    "mode06kit": (
        "Library",
        0,
        0,
        "mode06kit",
        "a parser for GM's published Mode $06 / SAE J1979 (ISO 15031-5) OBD documents into a typed OBD Monitor ID / Test ID / unit-and-scaling model, read through the primarysource gm_* tools; it vendors no PDF",
        "PORTFOLIO.md s3 (registered 2026-11-21; ported to Rust 2026-11-21; https://github.com/b1tninja-labs/mode06kit)",
        (),
    ),
    "gmdtcdb": (
        "Library",
        0,
        0,
        "gmdtcdb",
        "the full 841-code GM Diagnostic Trouble Code database for the Volt, joined to GM's 17OBDG01 Hybrid Diagnostics fault-code set, with a query CLI; the complete-dataset counterpart to the subset in udskit",
        "PORTFOLIO.md s3 (registered 2026-11-21; ported to Rust 2026-11-21; https://github.com/b1tninja-labs/gmdtcdb)",
        (),
    ),
    # The live driver on top of the four diagnostics crates: the first of this family that reads and
    # writes a vehicle (the others are offline). Rust binary crate; path-depends on udskit, isotpkit,
    # gmdtcdb and mode06kit.
    "gmdiag": (
        "Tooling",
        0,
        0,
        "gmdiag",
        "a live read/write GM Techline/GDS2 diagnostic driver: a Transport trait with ELM327-over-TCP, a UDS/GMLAN session core over udskit/isotpkit/gmdtcdb/mode06kit, and a read-first CLI with gated writes (fakeobd-first)",
        "PORTFOLIO.md s3 (registered 2026-11-21; https://github.com/b1tninja-labs/gmdiag)",
        # vcikit added 2026-11-22: gmdiag's VciTransport path-depends on vcikit's RawBackend (gmdiag
        # PR #7), native-VCX first with a J2534 fallback. The arrow is to the vcikit PROJECT only;
        # gmdiag's Cargo.toml also path-deps the vcikit-j2534 member crate, but member crates of the
        # vcikit workspace are not separate registered projects, so they are not arrows (an arrow to an
        # unregistered name dangles). This mirrors piv-card -> cardkit, where piv-card path-deps
        # cardkit's member crates but the arrow is piv-card -> cardkit.
        ("udskit", "isotpkit", "gmdtcdb", "mode06kit", "vcikit"),
    ),
    # vcikit is the one vehicle crate the owner sequenced into the tiered flow (2026-11-22): tier 4
    # (hold - narrow audience, a vehicle-diagnostics seam), wave 5 (the rest, one at a time), mirroring
    # miblang (4, 5). Its siblings above stay untiered (0, 0) by the owner's decision; this is the
    # deliberate exception, not a new default. No hard dependency arrow: the built SAE J2534 backend
    # delivers behaviour standalone (registry discovery + the J2534-1 ISO 15765 API). The native-VCX
    # backend is exposed but unimplemented, blocked on vcxtoolkit's raw-mode channel bring-up - an
    # internal future backend, not a delivery blocker, so it is not an arrow.
    "vcikit": (
        "Library",
        4,
        5,
        "vcikit",
        "a transport-agnostic VCI raw-mode layer: the 4-byte CAN-id-prefixed PDU convention (ISO 22900-2 s9.2.6.3.6), the link config, and a RawBackend seam with a built SAE J2534 pass-through backend (registry discovery under PassThruSupport.04.04 + the J2534-1 ISO 15765 API) and a planned native-VCX backend; the seam gmdiag drives, owning no UDS or dongle-frame logic",
        "PORTFOLIO.md s3 and s4 (registered and shelled 2026-11-22; J2534 backend built; sequenced tier 4 / wave 5 at the owner's instruction 2026-11-22; https://github.com/b1tninja-labs/vcikit)",
        (),
    ),
    "gattmirror": (
        "Library",
        0,
        0,
        "gattmirror",
        "mirrors a Bluetooth LE peripheral into the Android emulator over the netsimd HCI socket",
        "PORTFOLIO.md s3 (registered 2026-11-14; https://github.com/b1tninja-labs/gattmirror; publish = false)",
        (),
    ),
    "fakeobd": (
        "Tooling",
        0,
        0,
        "fakeobd",
        "ELM327 and ISO-TP simulator that serves a lab profile",
        "PORTFOLIO.md s3 (registered 2026-11-21; https://github.com/b1tninja-labs/fakeobd; publish = false)",
        (),
    ),
    "obd-bridge": (
        "Tooling",
        0,
        0,
        "obd-bridge",
        "republishes a BLE ELM327 adapter as ELM327 over TCP",
        "PORTFOLIO.md s3 (registered 2026-11-21; https://github.com/b1tninja/obd-bridge); obligation matrix is obd-bridge/ROADMAP.md, read because the name is in RUST_OWNED",
        (),
    ),
    "obdhub": (
        "Tooling",
        0,
        0,
        "obdhub",
        "composes the emulator BLE frontend onto fakeobd through gattmirror",
        "not a PORTFOLIO.md section 3 row; obdhub/crates/obdhub/Cargo.toml path-depends on gattmirror and fakeobd (Bluetooth MX map, 2026-11-21)",
        ("gattmirror", "fakeobd"),
    ),
    "fakegatt": (
        "Library",
        0,
        0,
        "fakegatt",
        "GATT scenarios over gattmirror and fakeobd; optional behind obdhub's fakegatt feature",
        "not a PORTFOLIO.md section 3 row; fakegatt/docs/gattmirror-coupling.md (Bluetooth MX map, 2026-11-21). Kept out of RUST_OWNED while its roadmap still says the Core Specification is absent",
        ("gattmirror", "fakeobd"),
    ),
    # agentkit: registered 2026-12-27 at the owner's request, a Rust crate. Untiered and unsequenced; no
    # dependency arrow: cryptokit and the sshkit-proto agent messages it needs exist.
    "agentkit": (
        "Library",
        0,
        0,
        "agentkit",
        "a per-user key agent in Rust: the SSH agent protocol (RFC 9987) over a Unix socket with Ed25519, ECDSA and RSA keys held in memory; the Windows pipe, lifetime, confirm prompting, locking, destination constraints and token keys are not built, publish = false",
        "PORTFOLIO.md s3 (registered 2026-12-27; local repository, no GitHub remote yet); requested name, availability not checked",
        (),
    ),
    # xmlcore: registered 2026-12-27 at the owner's request, a Rust crate moved out of samlkit that day.
    # Untiered and unsequenced; it depends on nothing. samlkit, its one user, is not registered, so no arrow.
    "xmlcore": (
        "Library",
        0,
        0,
        "xmlcore",
        "a strict reader for a bounded subset of XML 1.0 with namespaces and a writer that escapes by construction, in Rust with no dependencies and no I/O; not a conforming XML processor on purpose, the W3C conformance suite has not been run against it, publish = false",
        "PORTFOLIO.md s3 (registered 2026-12-27; https://github.com/b1tninja-labs/xmlcore, private); name free on crates.io that day, PyPI not checked, not reserved",
        (),
    ),
    # h264kit: registered as codeckit 2026-12-31, renamed 2027-01-01, at the owner's request for a project dedicated to H.264, a Rust crate with
    # no features but the optional ITU conformance tests. Untiered and unsequenced; no dependency arrow. rdpkit is the intended consumer.
    "h264kit": (
        "Library",
        0,
        0,
        "h264kit",
        "sans-I/O, no_std H.264 codec in Rust; bitstream layer and parameter sets parsed, no picture decoded; ITU conformance tests are an optional feature; publish = false",
        "PORTFOLIO.md s3 (registered 2026-12-31 as codeckit, renamed 2027-01-01; local repository, no GitHub remote)",
        (),
    ),
    "obdlink-re": (
        "Reference",
        0,
        0,
        "obdlink-re",
        "recovered OBDLink commands and the BLE serial service identifiers; no obligation matrix",
        "not a PORTFOLIO.md section 3 row; obd-bridge and fakeobd cite it (Bluetooth MX map, 2026-11-21)",
        (),
    ),
    # Registered 2026-12-30. An application, not a protocol library; local only until the owner publishes it.
    "p25scribe": (
        "Service",
        0,
        0,
        "p25scribe",
        "transcription and review of recorded P25 radio calls",
        "PORTFOLIO.md s3 (registered 2026-12-30)",
    ),
}


@dataclass(frozen=True)
class Entry:
    name: str
    kind: str
    tier: int
    wave: int
    directory: str
    what: str
    source: str
    depends: tuple[str, ...] = ()


@dataclass(frozen=True)
class Wave:
    number: int
    title: str
    body: str
    exit: str


@dataclass(frozen=True)
class Decision:
    number: int
    title: str
    body: str
    decided: bool
    projects: tuple[str, ...] = ()


@dataclass(frozen=True)
class State:
    label: str  # "Implemented" | "Shell" | "Plan only" | "Absent"
    rows: int
    done: int
    matrix: str  # the file the counts came from, or ""
    repo: str  # "owner/name" on GitHub, or ""
    blurb: str = ""
    extra: dict[str, str] = field(default_factory=dict)


def entries() -> list[Entry]:
    # Imported by name at call time: the generator is large, untyped, and only its position table is read.
    position = POSITION
    out = [
        Entry(
            name,
            "Library",
            tier,
            wave,
            name,
            "",
            "shells POSITION (PORTFOLIO.md s4, s6)",
            tuple(deps),
        )
        for name, (tier, wave, deps) in position.items()
    ]
    for name, spec in EXTRA.items():
        out.append(
            Entry(name, *spec[:6], depends=tuple(spec[6]) if len(spec) > 6 else ())
        )
    return sorted(out, key=lambda e: (e.tier or 9, e.wave or 9, e.name))


def waves(text: str) -> list[Wave]:
    """`**Wave N - title.** prose ... *Exit:* test.` from PORTFOLIO.md section 7."""
    section = _section(text, "7")
    found = []
    pattern = re.compile(
        r"^\*\*Wave (\d+) - (.+?)\.\*\*(.*?)(?=^\*\*Wave \d|^\*\*Hard rule|\Z)",
        re.M | re.S,
    )
    for match in pattern.finditer(section):
        body = match.group(3).strip()
        first = body.split("\n\n")[0]
        exit_test = first.split("*Exit:*", 1)[1].strip() if "*Exit:*" in first else ""
        found.append(
            Wave(
                int(match.group(1)),
                match.group(2).strip(),
                body,
                " ".join(exit_test.split()),
            )
        )
    return found


def decisions(text: str, names: set[str]) -> list[Decision]:
    """The numbered items of PORTFOLIO.md section 9. Only `**Decided` (capitalised, bold) marks one closed:
    item 9 records one decided sub-choice in lower case while its other choices are still open."""
    section = _section(text, "9")
    found = []
    pattern = re.compile(r"^(\d+)\. \*\*(.+?)\*\*(.*?)(?=^\d+\. \*\*|\Z)", re.M | re.S)
    for match in pattern.finditer(section):
        title = match.group(2).strip().rstrip(".")
        body = (match.group(2) + match.group(3)).strip()
        mentioned = tuple(n for n in re.findall(r"`([\w-]+)`", title) if n in names)
        found.append(
            Decision(
                int(match.group(1)),
                title,
                " ".join(body.split()),
                "**Decided" in body,
                mentioned,
            )
        )
    return found


def _section(text: str, number: str) -> str:
    match = re.search(rf"^## {number}\. .*?$(.*?)(?=^## \d+\. |\Z)", text, re.M | re.S)
    return match.group(1) if match else ""


def github_repo(root: pathlib.Path, directory: str) -> str:
    """`owner/name` from the checkout's own remote, or "" for a local-only project.

    A project directory nested in another repository (the workspace root) has no remote of its own and
    must not inherit the parent's, so the remote is read only when the directory is its own repository.
    """
    folder = root / directory
    remote = "origin"
    if not (folder / ".git").exists():
        return ""
    done = subprocess.run(  # noqa: S603, S607
        ["git", "-C", str(folder), "remote", "get-url", remote],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    found = re.search(
        r"github\.com[:/]([\w.-]+/[\w.-]+?)(?:\.git)?$", done.stdout.strip()
    )
    return found.group(1) if found else ""


def state(root: pathlib.Path, entry: Entry) -> State:
    from projecthub import deps
    from projecthub.github import rowdoc
    from projecthub.github.sync import STATUSES, rows_of

    folder = root / entry.directory
    matrix = next(
        (
            f
            for f in ("ROADMAP.md", "PLAN.md")
            if (folder / f).is_file()
            and rows_of((folder / f).read_text(encoding="utf-8"))
        ),
        "",
    )
    rows = rows_of((folder / matrix).read_text(encoding="utf-8")) if matrix else []
    done = sum(1 for r in rows if STATUSES.get(r["status"], ("", "open"))[1] == "close")
    disk = deps.dependency_state(root, entry.directory).state
    if not folder.is_dir():
        label = "Absent"
    elif disk == "code" and (done or not rows):
        label = "Implemented"
    elif disk == "shell":
        label = "Shell"
    else:
        label = "Plan only"
    if entry.kind == "Tooling" and folder.is_dir():
        label = "Implemented"
    return State(
        label,
        len(rows),
        done,
        matrix,
        github_repo(root, entry.directory),
        rowdoc.project_blurb(root, entry.directory) or _readme_blurb(folder),
    )


def _readme_blurb(folder: pathlib.Path) -> str:
    for name in ("README.md", "PLAN.md"):
        path = folder / name
        if path.is_file():
            for block in path.read_text(encoding="utf-8").split("\n\n"):
                block = block.strip()
                if block and not block.startswith(("#", "|", "```", "!", "[!", "<")):
                    return " ".join(block.split())
    return ""
