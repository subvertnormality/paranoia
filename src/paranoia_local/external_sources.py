"""Shared source policy and server-controlled web capture.

Provider search discovers URLs.  Only bytes downloaded and extracted here may become
governing evidence; provider summaries and WebFetch output never do.
"""

from __future__ import annotations

import hashlib
import http.client
import ipaddress
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import time
import unicodedata
import urllib.error
import urllib.request
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Callable, Collection, Iterable
from urllib.parse import urljoin, urlparse

from . import __version__

SOURCE_KINDS = frozenset({"primary", "authoritative", "secondary", "ugc"})
AUTHORITATIVE_KINDS = frozenset({"primary", "authoritative"})
RELATIONS = frozenset({"supports_claim", "refutes_claim", "supports_replacement", "context"})
UGC_HOSTS = (
    "reddit.com", "quora.com", "stackoverflow.com", "stackexchange.com",
    "medium.com", "substack.com", "x.com", "twitter.com", "facebook.com",
    "instagram.com", "tiktok.com", "youtube.com", "wikipedia.org",
)

MAX_RESPONSE_BYTES = 5_000_000
MAX_EXTRACTED_CHARS = 1_000_000
RESEARCH_MAX_RESPONSE_BYTES = 25_000_000
RESEARCH_MAX_EXTRACTED_CHARS = 5_000_000
CONNECT_TIMEOUT_SEC = 20
READ_TIMEOUT_SEC = 40
MAX_REDIRECTS = 5
READ_CHUNK_BYTES = 64 * 1024
BASE_REQUEST_HEADERS = {
    "User-Agent": f"paranoia-local/{__version__} evidence-capture",
    "Accept": "text/html,application/xhtml+xml,text/plain;q=0.9,*/*;q=0.1",
    "Accept-Language": "en-US,en;q=0.8",
    "Accept-Encoding": "identity",
}
BROWSER_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/127.0.0.0 Safari/537.36"
)
SEC_USER_AGENT_ENV = "PARANOIA_SEC_USER_AGENT"
SEC_USER_AGENT_ERROR = (
    "invalid PARANOIA_SEC_USER_AGENT: expected at most 512 printable ASCII "
    "characters containing a contact email token; see SEC request identity policy"
)
_CONTACT_EMAIL = re.compile(
    r"(?:^|[ ()<>])[A-Za-z0-9_%+-]+(?:\.[A-Za-z0-9_%+-]+)*@"
    r"(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+"
    r"[A-Za-z]{2,63}(?=$|[ ()<>])"
)
MAX_CAPTURE_ERROR_CHARS = 1200
BINDING_BUDGET_ERROR = (
    "capture excluded from binding input because its serialized captured text exceeds "
    "the available binding budget"
)


class SourceError(ValueError):
    pass


class RedirectRejected(SourceError):
    """A redirect response whose computed target cannot be followed safely."""

    def __init__(
        self, target: str, status: int, content_type: str | None, reason: str,
    ) -> None:
        super().__init__(f"rejected final URL: {reason}")
        self.target = target
        self.status = status
        self.content_type = content_type


class CaptureGroupError(RuntimeError):
    """A capture task failed unexpectedly after zero or more siblings completed."""

    def __init__(self, message: str, completed: tuple["Capture", ...], *,
                 completed_indices: tuple[int, ...] | None = None):
        super().__init__(message)
        self.completed = completed
        self.completed_indices = completed_indices


@dataclass(frozen=True)
class CandidateSource:
    url: str
    title: str
    publisher: str
    source_kind: str
    authority_basis: str
    relation: str


@dataclass(frozen=True)
class Capture:
    candidate: CandidateSource
    final_url: str | None
    status: int | None
    content_type: str | None
    content_sha256: str | None
    text_sha256: str | None
    text: str | None
    error: str | None = None
    fallback_attempted: bool = False
    extraction_metadata: dict | None = None

    @property
    def usable(self) -> bool:
        return self.error is None and bool(self.text)


@dataclass(frozen=True)
class BoundSource:
    candidate: CandidateSource
    capture: Capture
    location: str
    passage: str

    @property
    def governing(self) -> bool:
        effective = replace(
            self.candidate, url=self.capture.final_url or self.candidate.url,
        )
        return structurally_governing(effective) and self.capture.usable


def is_ugc_host(host: str) -> bool:
    host = host.lower().rstrip(".")
    return any(host == suffix or host.endswith("." + suffix) for suffix in UGC_HOSTS)


def normalize_candidate(candidate: CandidateSource) -> CandidateSource:
    parsed = urlparse(candidate.url)
    host = (parsed.hostname or "").lower().rstrip(".")
    kind = candidate.source_kind
    relation = candidate.relation
    if kind not in SOURCE_KINDS:
        raise SourceError(f"unknown source kind: {kind!r}")
    if relation not in RELATIONS:
        raise SourceError(f"unknown source relation: {relation!r}")
    if parsed.scheme not in {"http", "https"} or not host:
        relation = "context"
    if is_ugc_host(host):
        kind = "ugc"
    return replace(candidate, source_kind=kind, relation=relation)


def structurally_governing(candidate: CandidateSource) -> bool:
    candidate = normalize_candidate(candidate)
    parsed = urlparse(candidate.url)
    return (
        parsed.scheme in {"http", "https"}
        and bool(parsed.hostname)
        and candidate.source_kind in AUTHORITATIVE_KINDS
        and candidate.relation in {"supports_claim", "refutes_claim", "supports_replacement"}
    )


def normalize_text(value: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", value).split())


def passage_matches(passage: str, captured_text: str) -> bool:
    needle = normalize_text(passage)
    return bool(needle) and needle in normalize_text(captured_text)


def numbered_lines(lines: Iterable[str]) -> str:
    return "\n".join(f"{index:05d}: {line}" for index, line in enumerate(lines, 1))


def numbered_text(text: str) -> str:
    return numbered_lines(text.splitlines())


_Endpoint = tuple[int, int, int, tuple]


def _validate_public_url(url: str) -> tuple[_Endpoint, ...]:
    parsed = urlparse(url)
    host = parsed.hostname
    if parsed.scheme not in {"http", "https"} or not host or parsed.username or parsed.password:
        raise SourceError("source URL must be public HTTP(S) without userinfo")
    try:
        port = parsed.port if parsed.port is not None else (443 if parsed.scheme == "https" else 80)
        records = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except OSError as exc:
        raise SourceError(f"cannot resolve source host: {exc}") from exc
    if not records:
        raise SourceError("source host resolved to no addresses")
    endpoints = []
    for family, kind, protocol, _, sockaddr in records:
        address = ipaddress.ip_address(sockaddr[0])
        if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped is not None:
            address = address.ipv4_mapped
        if (family not in {socket.AF_INET, socket.AF_INET6}
                or not address.is_global or address.is_multicast):
            raise SourceError(f"source host resolves to non-public address {address}")
        endpoints.append((family, kind, protocol, sockaddr))
    return tuple(endpoints)


def _connect_public(
    endpoints: tuple[_Endpoint, ...], deadline: float, clock: Callable[[], float],
) -> socket.socket:
    error: OSError | None = None
    for family, kind, protocol, sockaddr in endpoints:
        remaining = deadline - clock()
        if remaining <= 0:
            raise TimeoutError("source capture deadline expired before connection")
        try:
            connection = socket.socket(family, kind, protocol)
            try:
                connection.settimeout(remaining)
                connection.connect(sockaddr)
            except BaseException:
                connection.close()
                raise
            return connection
        except OSError as exc:
            error = exc
    raise error or SourceError("source request has no vetted address")


class _PublicHTTPHandler(urllib.request.HTTPHandler, urllib.request.HTTPSHandler):
    """Keep urllib's original host and TLS checks while dialing vetted addresses."""

    def __init__(
        self, vetted: dict[str, tuple[_Endpoint, ...]], deadline: float,
        clock: Callable[[], float],
    ) -> None:
        super().__init__()
        self.vetted = vetted
        self.deadline = deadline
        self.clock = clock

    def _open_public(self, request, connection_class):
        endpoints = self.vetted.get(request.full_url.partition("#")[0], ())

        def make_connection(host, **kwargs):
            connection = connection_class(host, **kwargs)
            # HTTPConnection and HTTPSConnection both use this socket factory.
            connection._create_connection = lambda *_, **_options: _connect_public(
                endpoints, self.deadline, self.clock,
            )
            return connection

        return self.do_open(make_connection, request)

    def http_open(self, request):
        return self._open_public(request, http.client.HTTPConnection)

    def https_open(self, request):
        return self._open_public(request, http.client.HTTPSConnection)


def _is_sec_host(url: str) -> bool:
    host = (urlparse(url).hostname or "").lower().removesuffix(".")
    return host == "sec.gov" or host.endswith(".sec.gov")


def _request_user_agent(url: str, *, browser_compatible: bool,
                        sec_user_agent: str | None) -> str:
    """One host/validation policy for initial requests and every redirect."""
    if sec_user_agent is not None and _is_sec_host(url):
        if (not 0 < len(sec_user_agent) <= 512
                or any(not 32 <= ord(c) <= 126 for c in sec_user_agent)
                or _CONTACT_EMAIL.search(sec_user_agent) is None):
            raise SourceError(SEC_USER_AGENT_ERROR)
        return sec_user_agent
    return BROWSER_USER_AGENT if browser_compatible else BASE_REQUEST_HEADERS["User-Agent"]


def _retry_description(url: str, sec_user_agent: str | None) -> str:
    return ("configured SEC identity" if sec_user_agent is not None and _is_sec_host(url)
            else "browser-compatible")


class _SafeRedirect(urllib.request.HTTPRedirectHandler):
    def __init__(self, *, browser_compatible: bool = False,
                 sec_user_agent: str | None = None,
                 validate: Callable[[str], object] | None = None) -> None:
        super().__init__()
        self.count = 0
        self.browser_compatible = browser_compatible
        self.sec_user_agent = sec_user_agent
        self.validate = validate or _validate_public_url

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # type: ignore[no-untyped-def]
        self.count += 1
        target = urljoin(req.full_url, newurl)
        content_type = headers.get_content_type().lower() if headers else None
        if self.count > MAX_REDIRECTS:
            raise RedirectRejected(target, int(code), content_type, "too many redirects")
        try:
            self.validate(target)
            user_agent = _request_user_agent(
                target, browser_compatible=self.browser_compatible,
                sec_user_agent=self.sec_user_agent,
            )
        except SourceError as exc:
            raise RedirectRejected(
                target, int(code), content_type, _bounded_error(exc),
            ) from exc
        redirected = super().redirect_request(req, fp, code, msg, headers, target)
        if redirected is not None:
            redirected.remove_header("User-agent")
            redirected.add_header("User-Agent", user_agent)
        return redirected


def _extract(body: bytes, content_type: str) -> str:
    """Pure extraction helper for deterministic callers; capture uses containment."""
    from .source_extraction import extract

    try:
        return extract(body, content_type, MAX_EXTRACTED_CHARS)[0]
    except ValueError as exc:
        raise SourceError(str(exc)) from exc


def _extract_bounded(
    body: bytes, content_type: str, *, deadline: float,
    clock: Callable[[], float], max_chars: int,
) -> tuple[str, dict | None]:
    output_limit = 12 * max_chars + 5000
    argv = [sys.executable, "-I", str(Path(__file__).with_name("source_extraction.py")),
            content_type, str(max_chars)]
    # Files avoid unbounded communicate() pipe buffers. The parent polls file
    # sizes and reads only the admitted protocol size, even on worker failure.
    with tempfile.TemporaryFile() as source, tempfile.TemporaryFile() as output, tempfile.TemporaryFile() as errors:
        source.write(body)
        source.seek(0)
        if clock() >= deadline:
            raise SourceError("source capture deadline expired before extraction")
        with subprocess.Popen(
            argv, stdin=source, stdout=output, stderr=errors,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        ) as proc:
            try:
                while proc.poll() is None:
                    remaining = deadline - clock()
                    if remaining <= 0:
                        raise SourceError("source capture deadline expired during extraction")
                    if output.tell() > output_limit or errors.tell() > 4800:
                        raise SourceError("source extraction worker output exceeds limit")
                    try:
                        proc.wait(timeout=min(0.05, remaining))
                    except subprocess.TimeoutExpired:
                        pass
            finally:
                if proc.poll() is None:
                    proc.kill()
                proc.wait()
            if clock() >= deadline:
                raise SourceError("source capture deadline expired during extraction")
            output.seek(0)
            raw = output.read(output_limit + 1)
            errors.seek(0)
            error = errors.read(4801)
            if len(raw) > output_limit or len(error) > 4800:
                raise SourceError("source extraction worker output exceeds limit")
            if proc.returncode:
                detail = error.decode("utf-8", "replace") or f"exit {proc.returncode}"
                raise SourceError(f"source extraction failed: {detail}")
    try:
        value = json.loads(raw)
        if (not isinstance(value, dict) or set(value) != {"text", "metadata"}
                or not isinstance(value["text"], str) or not value["text"].strip()
                or len(value["text"]) > max_chars
                or value["metadata"] is not None and not isinstance(value["metadata"], dict)):
            raise ValueError("invalid extraction fields")
        if clock() >= deadline:
            raise SourceError("source capture deadline expired after extraction")
        return value["text"], value["metadata"]
    except (UnicodeError, ValueError) as exc:
        raise SourceError(f"invalid source extraction reply: {exc}") from exc


def _read_body(response: object, *, deadline: float, clock: Callable[[], float],
               max_bytes: int = MAX_RESPONSE_BYTES) -> bytes:
    """Read a real urllib response in bounded chunks under one wall-clock deadline."""
    read1 = getattr(response, "read1", None)
    if not callable(read1):
        body = response.read(max_bytes + 1)  # type: ignore[attr-defined]
        if clock() > deadline:
            raise SourceError("source capture deadline expired while reading response")
        return body
    body = bytearray()
    while len(body) <= max_bytes:
        remaining = deadline - clock()
        if remaining <= 0:
            raise SourceError("source capture deadline expired while reading response")
        # HTTPResponse.read1 performs at most one buffered/raw read, so the deadline is
        # checked between chunks rather than being reset indefinitely by a trickle stream.
        chunk = read1(min(READ_CHUNK_BYTES, max_bytes + 1 - len(body)))
        if clock() > deadline:
            raise SourceError("source capture deadline expired while reading response")
        if not chunk:
            break
        body.extend(chunk)
    return bytes(body)


def _bounded_error(value: object) -> str:
    text = " ".join(str(value).split()) or type(value).__name__
    if len(text) <= MAX_CAPTURE_ERROR_CHARS:
        return text
    return text[: MAX_CAPTURE_ERROR_CHARS - 1] + "…"


def _http_error_capture(
    candidate: CandidateSource,
    error: urllib.error.HTTPError,
    *,
    fallback_attempted: bool,
    detail: str | None = None,
    retry_description: str = "browser-compatible",
    vetted: Collection[str] = (),
) -> Capture:
    final_url: str | None = None
    try:
        proposed = error.geturl()
        if proposed.partition("#")[0] not in vetted:
            _validate_public_url(proposed)
        final_url = proposed
    except (SourceError, OSError, ValueError) as exc:
        detail = f"HTTP {error.code}; rejected final URL: {_bounded_error(exc)}"
    content_type = None
    if error.headers is not None:
        content_type = error.headers.get_content_type().lower()
    message = detail or _bounded_error(error)
    if fallback_attempted and error.code == 403:
        message = f"{message}; {retry_description} retry attempted"
    return Capture(
        candidate, final_url, int(error.code), content_type, None, None, None,
        _bounded_error(message), fallback_attempted,
    )


def capture(
    candidate: CandidateSource,
    *,
    opener: Callable[[urllib.request.Request, float], object] | None = None,
    deadline: float | None = None,
    clock: Callable[[], float] = time.monotonic,
    research: bool = False,
) -> Capture:
    candidate = normalize_candidate(candidate)
    fallback_attempted = False
    final_url: str | None = None
    status: int | None = None
    content_type: str | None = None
    content_sha256: str | None = None
    text_sha256: str | None = None
    max_bytes = RESEARCH_MAX_RESPONSE_BYTES if research else MAX_RESPONSE_BYTES
    max_chars = RESEARCH_MAX_EXTRACTED_CHARS if research else MAX_EXTRACTED_CHARS
    sec_user_agent = os.environ.get(SEC_USER_AGENT_ENV)
    try:
        started = clock()
        capture_deadline = started + CONNECT_TIMEOUT_SEC + READ_TIMEOUT_SEC
        if deadline is not None:
            capture_deadline = min(capture_deadline, deadline)
        if capture_deadline <= started:
            raise SourceError("source capture deadline expired before request")
        vetted: dict[str, tuple[_Endpoint, ...]] = {}

        def vet(url: str) -> None:
            # Strip only the fragment. Parsing and reserializing can lose a
            # trailing empty query that urllib retains in the request URL.
            vetted[url.partition("#")[0]] = _validate_public_url(url)

        vet(candidate.url)
        remaining = capture_deadline - clock()
        if remaining <= 0:
            raise SourceError("source capture deadline expired before request")
        response = None
        first_403: urllib.error.HTTPError | None = None
        for browser_compatible in (False, True):
            remaining = capture_deadline - clock()
            if remaining <= 0:
                if browser_compatible and first_403 is not None:
                    return _http_error_capture(
                        candidate, first_403, fallback_attempted=False,
                        vetted=vetted if opener is None else (),
                        detail=(
                            f"HTTP 403; {_retry_description(first_403.geturl(), sec_user_agent)} "
                            "retry not attempted because the "
                            "source capture deadline expired"
                        ),
                    )
                raise SourceError("source capture deadline expired before request")
            headers = dict(BASE_REQUEST_HEADERS)
            headers["User-Agent"] = _request_user_agent(
                candidate.url, browser_compatible=browser_compatible,
                sec_user_agent=sec_user_agent,
            )
            if browser_compatible:
                fallback_attempted = True
            request = urllib.request.Request(candidate.url, headers=headers)
            if opener is None:
                handler = _SafeRedirect(
                    browser_compatible=browser_compatible, sec_user_agent=sec_user_agent,
                    validate=vet,
                )
                built_opener = urllib.request.build_opener(
                    handler, _PublicHTTPHandler(vetted, capture_deadline, clock),
                    urllib.request.ProxyHandler({}),
                )

                def open_call(req: urllib.request.Request, timeout: float):
                    return built_opener.open(req, timeout=timeout)
            else:
                open_call = opener
            try:
                response = open_call(
                    request, min(CONNECT_TIMEOUT_SEC + READ_TIMEOUT_SEC, remaining),
                )
                break
            except urllib.error.HTTPError as exc:
                if exc.code == 403 and not browser_compatible:
                    first_403 = exc
                    continue
                return _http_error_capture(
                    candidate, exc, fallback_attempted=fallback_attempted,
                    vetted=vetted if opener is None else (),
                    retry_description=_retry_description(exc.geturl(), sec_user_agent),
                )
        assert response is not None
        with response:  # type: ignore[attr-defined]
            final_url = response.geturl()
            status = int(getattr(response, "status", 200))
            content_type = response.headers.get_content_type().lower()
            if opener is not None or final_url.partition("#")[0] not in vetted:
                _validate_public_url(final_url)
            if content_type not in {"text/html", "application/xhtml+xml", "text/plain", "application/pdf"}:
                raise SourceError(f"unsupported content type {content_type!r}")
            body = _read_body(response, deadline=capture_deadline, clock=clock, max_bytes=max_bytes)
            content_sha256 = hashlib.sha256(body).hexdigest()
            if len(body) > max_bytes:
                raise SourceError(f"response exceeds {max_bytes} bytes")
        text, metadata = _extract_bounded(
            body, content_type, deadline=capture_deadline, clock=clock, max_chars=max_chars,
        )
        text_sha256 = hashlib.sha256(text.encode("utf-8")).hexdigest()
        return Capture(
            candidate=candidate,
            final_url=final_url,
            status=status,
            content_type=content_type,
            content_sha256=content_sha256,
            text_sha256=text_sha256,
            text=text,
            fallback_attempted=fallback_attempted,
            extraction_metadata=metadata,
        )
    except RedirectRejected as exc:
        return Capture(
            candidate=candidate,
            final_url=exc.target,
            status=exc.status,
            content_type=exc.content_type,
            content_sha256=content_sha256,
            text_sha256=text_sha256,
            text=None,
            error=_bounded_error(exc),
            fallback_attempted=fallback_attempted,
        )
    except (SourceError, urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as exc:
        return Capture(
            candidate=candidate,
            final_url=final_url,
            status=status,
            content_type=content_type,
            content_sha256=content_sha256,
            text_sha256=text_sha256,
            text=None,
            error=_bounded_error(exc),
            fallback_attempted=fallback_attempted,
        )


def capture_all(
    candidates: Iterable[CandidateSource],
    *,
    capture_one: Callable[[CandidateSource], Capture] = capture,
    workers: int = 4,
    deadline: float | None = None,
    clock: Callable[[], float] = time.monotonic,
    research: bool = False,
) -> list[Capture]:
    from concurrent.futures import CancelledError, ThreadPoolExecutor, as_completed

    rows = list(candidates)
    invoke = (
        (lambda candidate: capture(candidate, deadline=deadline, clock=clock, research=research))
        if capture_one is capture else capture_one
    )
    completed: dict[int, Capture] = {}
    failure: Exception | None = None
    with ThreadPoolExecutor(max_workers=min(4, workers, max(1, len(rows)))) as pool:
        futures = {pool.submit(invoke, row): index for index, row in enumerate(rows)}
        for future in as_completed(futures):
            index = futures[future]
            try:
                completed[index] = future.result()
            except CancelledError:
                continue
            except Exception as exc:  # unexpected capture implementation failure
                if failure is None:
                    failure = exc
                    for pending in futures:
                        pending.cancel()
    ordered = tuple(completed[index] for index in sorted(completed))
    if failure is not None:
        raise CaptureGroupError(
            f"{type(failure).__name__}: {failure}", ordered,
            completed_indices=tuple(sorted(completed)),
        ) from failure
    return list(ordered)


def packet_id(proposition: str, source: BoundSource) -> str:
    body = "\0".join(
        [
            normalize_text(proposition), source.capture.final_url or source.candidate.url,
            source.capture.text_sha256 or "", normalize_text(source.passage),
            source.candidate.publisher, source.candidate.relation,
        ]
    )
    return "src-" + hashlib.sha256(body.encode("utf-8")).hexdigest()[:16]
