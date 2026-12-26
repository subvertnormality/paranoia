from email.message import Message
import hashlib
import http.client
import io
import threading
import time
import urllib.error

import pytest

from paranoia_local import external_sources as es


def candidate(url="https://docs.example.com/page", kind="primary"):
    return es.CandidateSource(url, "Docs", "Example", kind, "Example defines it", "supports_claim")


def test_parallel_capture_failure_retains_completed_sibling():
    first = candidate("https://docs.example.com/first")
    second = candidate("https://docs.example.com/second")
    completed = threading.Event()

    def capture_one(item):
        if item is second:
            assert completed.wait(2)
            raise RuntimeError("second capture exploded")
        result = es.Capture(
            item, item.url, 200, "text/html", "a" * 64, "b" * 64, "captured text",
        )
        completed.set()
        return result

    with pytest.raises(es.CaptureGroupError) as caught:
        es.capture_all([first, second], capture_one=capture_one, workers=2)
    assert [item.candidate.url for item in caught.value.completed] == [first.url]
    assert caught.value.completed_indices == (0,)


def test_parallel_capture_failure_waits_for_running_sibling_record():
    first = candidate("https://docs.example.com/first")
    second = candidate("https://docs.example.com/second")
    sibling_started = threading.Event()
    failed = threading.Event()

    def capture_one(item):
        if item is first:
            assert sibling_started.wait(2)
            failed.set()
            raise RuntimeError("first capture exploded")
        sibling_started.set()
        assert failed.wait(2)
        time.sleep(0.05)
        return es.Capture(
            item, item.url, 200, "text/html", "a" * 64, "b" * 64, "captured text",
        )

    with pytest.raises(es.CaptureGroupError) as caught:
        es.capture_all([first, second], capture_one=capture_one, workers=2)
    assert [item.candidate.url for item in caught.value.completed] == [second.url]
    assert caught.value.completed_indices == (1,)


def test_known_ugc_is_mechanically_demoted():
    got = es.normalize_candidate(candidate("https://www.reddit.com/r/x", "primary"))
    assert got.source_kind == "ugc"
    assert not es.structurally_governing(got)


def test_redirect_to_ugc_cannot_make_a_bound_source_governing():
    original = candidate("https://official.example/redirect", "primary")
    capture = es.Capture(
        original, "https://www.reddit.com/r/example", 200, "text/html",
        "a" * 64, "b" * 64, "A matching passage.",
    )
    bound = es.BoundSource(original, capture, "post", "A matching passage.")
    assert not bound.governing


def test_exact_passage_matching_is_unicode_and_whitespace_conservative():
    assert es.passage_matches("Café supports  this", "Heading\nCafe\u0301 supports this.\n")
    assert not es.passage_matches("café refutes this", "Cafe\u0301 supports this.")


class Response:
    status = 200

    def __init__(self, body: bytes, content_type="text/html", *, url=None):
        self.body = body
        self.url = url or "https://docs.example.com/page"
        self.headers = Message()
        self.headers["Content-Type"] = content_type

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def geturl(self):
        return self.url

    def read(self, size):
        return self.body[:size]


def test_server_capture_uses_trafilatura_and_records_digests(monkeypatch):
    monkeypatch.setattr(es, "_validate_public_url", lambda _url: None)
    body = b"<html><body><main><h1>Rule</h1><p>The API retries twice.</p></main></body></html>"
    got = es.capture(candidate(), opener=lambda _request, _timeout: Response(body))
    assert got.usable
    assert "The API retries twice." in got.text
    assert got.content_sha256 and got.text_sha256


def test_default_urllib_opener_receives_timeout_as_keyword(monkeypatch):
    monkeypatch.setattr(es, "_validate_public_url", lambda _url: None)
    seen = {}

    class Opener:
        def open(self, request, *, timeout):
            seen["timeout"] = timeout
            return Response(b"Authoritative plain text", "text/plain")

    monkeypatch.setattr(es.urllib.request, "build_opener", lambda handler, *others: Opener())
    got = es.capture(candidate())
    assert got.usable
    assert 0 < seen["timeout"] <= es.CONNECT_TIMEOUT_SEC + es.READ_TIMEOUT_SEC


def test_oversized_response_is_visible_non_governing(monkeypatch):
    monkeypatch.setattr(es, "_validate_public_url", lambda _url: None)
    body = b"x" * (es.MAX_RESPONSE_BYTES + 1)
    got = es.capture(candidate(), opener=lambda _request, _timeout: Response(body, "text/plain"))
    assert not got.usable
    assert "exceeds" in got.error
    assert got.final_url == "https://docs.example.com/page"
    assert got.status == 200
    assert got.content_type == "text/plain"
    assert got.content_sha256 == hashlib.sha256(body).hexdigest()
    assert got.text_sha256 is None


def test_extraction_failure_retains_known_response_provenance(monkeypatch):
    monkeypatch.setattr(es, "_validate_public_url", lambda _url: None)
    body = b"   \n\t"
    got = es.capture(candidate(), opener=lambda _request, _timeout: Response(body))
    assert not got.usable
    assert got.final_url == "https://docs.example.com/page"
    assert got.status == 200
    assert got.content_type == "text/html"
    assert got.content_sha256 == hashlib.sha256(body).hexdigest()
    assert got.text_sha256 is None
    assert "no text" in got.error


def test_rejected_final_url_retains_actual_destination_and_headers(monkeypatch):
    original = candidate("https://official.example/redirect")
    rejected = "http://127.0.0.1/private"

    def validate(url):
        if url == original.url:
            return
        raise es.SourceError("non-public final address")

    monkeypatch.setattr(es, "_validate_public_url", validate)
    got = es.capture(
        original,
        opener=lambda _request, _timeout: Response(
            b"must not be read", "text/plain", url=rejected,
        ),
    )
    assert not got.usable
    assert got.final_url == rejected
    assert got.status == 200
    assert got.content_type == "text/plain"
    assert got.content_sha256 is None
    assert got.text_sha256 is None
    assert "non-public final address" in got.error


def test_default_redirect_handler_retains_rejected_target_and_response_metadata(
    monkeypatch,
):
    original = candidate("https://official.example/redirect")
    rejected = "http://127.0.0.1/private"
    redirect_headers = Message()
    redirect_headers["Content-Type"] = "text/plain; charset=utf-8"

    def validate(url):
        if url == original.url:
            return
        raise es.SourceError("source host resolves to non-public address 127.0.0.1")

    class Opener:
        def __init__(self, handler):
            self.handler = handler

        def open(self, request, timeout):
            return self.handler.redirect_request(
                request, None, 302, "Found", redirect_headers, rejected,
            )

    monkeypatch.setattr(es, "_validate_public_url", validate)
    monkeypatch.setattr(
        es.urllib.request, "build_opener", lambda handler, *others: Opener(handler),
    )
    got = es.capture(original)
    assert not got.usable
    assert got.final_url == rejected
    assert got.status == 302
    assert got.content_type == "text/plain"
    assert got.content_sha256 is None
    assert got.text_sha256 is None
    assert "non-public address 127.0.0.1" in got.error


def test_raw_response_reader_admits_exact_byte_boundary():
    body = b"x" * es.MAX_RESPONSE_BYTES
    got = es._read_body(Response(body), deadline=1.0, clock=lambda: 0.0)
    assert len(got) == es.MAX_RESPONSE_BYTES


def test_large_extracted_page_keeps_deep_evidence(monkeypatch):
    monkeypatch.setattr(es, "_validate_public_url", lambda _url: None)
    passage = "The governing behavior is stated near the end."
    body = (("x" * 70_000) + "\n" + passage).encode()
    got = es.capture(candidate(), opener=lambda _request, _timeout: Response(body, "text/plain"))
    assert got.usable
    assert len(got.text) > 40_000
    assert es.passage_matches(passage, got.text)


def test_extracted_character_cap_admits_boundary_and_rejects_next_character():
    assert len(es._extract(b"x" * es.MAX_EXTRACTED_CHARS, "text/plain")) == 1_000_000
    with pytest.raises(es.SourceError, match="extracted page has 1000001 characters"):
        es._extract(b"x" * (es.MAX_EXTRACTED_CHARS + 1), "text/plain")


def _http_error(url: str, code: int) -> urllib.error.HTTPError:
    headers = Message()
    headers["Content-Type"] = "text/html"
    return urllib.error.HTTPError(url, code, "Forbidden", headers, None)


def test_capture_sends_compatible_headers_and_retries_403_once(monkeypatch):
    monkeypatch.setattr(es, "_validate_public_url", lambda _url: None)
    requests = []

    def opener(request, _timeout):
        requests.append(request)
        if len(requests) == 1:
            raise _http_error("https://docs.example.com/blocked", 403)
        return Response(b"Authoritative text", "text/plain", url="https://docs.example.com/final")

    got = es.capture(candidate(), opener=opener)
    assert got.usable
    assert got.fallback_attempted
    assert got.final_url == "https://docs.example.com/final"
    assert len(requests) == 2
    assert requests[0].get_header("User-agent") == es.BASE_REQUEST_HEADERS["User-Agent"]
    assert requests[1].get_header("User-agent") == es.BROWSER_USER_AGENT
    for name in ("Accept", "Accept-language", "Accept-encoding"):
        assert requests[0].get_header(name) == requests[1].get_header(name)


def test_persistent_403_retains_status_url_and_retry_provenance(monkeypatch):
    monkeypatch.setattr(es, "_validate_public_url", lambda _url: None)
    calls = []

    def opener(request, _timeout):
        calls.append(request)
        raise _http_error("https://docs.example.com/forbidden", 403)

    got = es.capture(candidate(), opener=opener)
    assert not got.usable
    assert got.final_url == "https://docs.example.com/forbidden"
    assert got.status == 403
    assert got.fallback_attempted
    assert "browser-compatible retry attempted" in got.error
    assert len(calls) == 2


def test_non_403_http_error_is_not_retried(monkeypatch):
    monkeypatch.setattr(es, "_validate_public_url", lambda _url: None)
    calls = []

    def opener(request, _timeout):
        calls.append(request)
        raise _http_error("https://docs.example.com/missing", 404)

    got = es.capture(candidate(), opener=opener)
    assert got.status == 404
    assert not got.fallback_attempted
    assert len(calls) == 1


def test_403_retry_does_not_reset_or_outlive_deadline(monkeypatch):
    monkeypatch.setattr(es, "_validate_public_url", lambda _url: None)
    now = [0.0]
    calls = []

    def opener(request, _timeout):
        calls.append(request)
        now[0] = 5.0
        raise _http_error("https://docs.example.com/forbidden", 403)

    got = es.capture(candidate(), opener=opener, deadline=5.0, clock=lambda: now[0])
    assert got.status == 403
    assert not got.fallback_attempted
    assert "deadline expired" in got.error
    assert len(calls) == 1


def test_default_403_retry_uses_fresh_redirect_handler(monkeypatch):
    monkeypatch.setattr(es, "_validate_public_url", lambda _url: None)
    handlers = []

    class Opener:
        def __init__(self, handler):
            self.handler = handler

        def open(self, _request, *, timeout):
            assert timeout > 0
            if len(handlers) == 1:
                raise _http_error("https://docs.example.com/forbidden", 403)
            return Response(b"Authoritative text", "text/plain")

    def build_opener(handler, *others):
        handlers.append(handler)
        return Opener(handler)

    monkeypatch.setattr(es.urllib.request, "build_opener", build_opener)
    got = es.capture(candidate())
    assert got.usable
    assert got.fallback_attempted
    assert len(handlers) == 2
    assert handlers[0] is not handlers[1]


@pytest.mark.parametrize("flow", ["direct", "redirect", "403", "persistent-403", "http", "custom-port"])
def test_default_capture_connects_to_vetted_address_with_original_tls_host(monkeypatch, flow):
    scheme = "http" if flow == "http" else "https"
    port = {"http": 80, "custom-port": 8443}.get(flow, 443)
    authority = "docs.example.com:8443" if flow == "custom-port" else "docs.example.com"
    url = f"{scheme}://{authority}/page{'?' if flow == 'custom-port' else ''}#"
    target = "https://manual.example.com/entry"
    resolutions = []
    dials = []
    endpoints = {"docs.example.com": ("1.1.1.1", port), "manual.example.com": ("8.8.8.8", 443)}

    def resolve(host, port, *, type):
        assert (host, port) not in resolutions
        resolutions.append((host, port))
        return [(es.socket.AF_INET, type, 0, "", endpoints[host])]

    class Socket:
        def settimeout(self, timeout):
            assert 0 < timeout <= es.CONNECT_TIMEOUT_SEC + es.READ_TIMEOUT_SEC

        def connect(self, address):
            dials.append(address)

    def open_request(self, connection_factory, request):
        connection = connection_factory(request.host, timeout=request.timeout)
        expected = http.client.HTTPConnection if scheme == "http" else http.client.HTTPSConnection
        assert type(connection) is expected
        assert connection.host in endpoints and connection.port == endpoints[connection.host][1]
        assert isinstance(connection._create_connection((connection.host, connection.port)), Socket)
        code = 200
        headers = Message()
        headers["Content-Type"] = "text/plain"
        if len(dials) == 1 and flow == "redirect":
            code = 302
            headers["Location"] = target
        if flow == "persistent-403" or len(dials) == 1 and flow == "403":
            code = 403
        response = es.urllib.response.addinfourl(
            io.BytesIO(b"Public docs"), headers, request.full_url, code,
        )
        response.msg = str(code)
        return response

    monkeypatch.setenv("https_proxy", "http://proxy.example.invalid:9999")
    monkeypatch.setattr(es.socket, "getaddrinfo", resolve)
    monkeypatch.setattr(es.socket, "socket", lambda *args: Socket())
    monkeypatch.setattr(es._PublicHTTPHandler, "do_open", open_request)
    result = es.capture(candidate(url))
    if flow == "persistent-403":
        assert not result.usable and result.status == 403
        assert result.final_url == url.removesuffix("#")
    else:
        assert result.usable, result.error
    hosts = ["docs.example.com"] + (["manual.example.com"] if flow == "redirect" else [])
    assert resolutions == [(host, endpoints[host][1]) for host in hosts]
    assert dials == [endpoints[host] for host in (hosts * 2 if "403" in flow else hosts)]


@pytest.mark.parametrize("addresses", [("127.0.0.1",), ("1.1.1.1", "127.0.0.1")])
def test_non_public_resolver_results_are_rejected_before_connection(monkeypatch, addresses):
    def resolve(host, port, *, type):
        return [(es.socket.AF_INET, type, 0, "", (ip, port)) for ip in addresses]

    monkeypatch.setattr(es.socket, "getaddrinfo", resolve)
    monkeypatch.setattr(es, "_connect_public", lambda *args: pytest.fail("connection attempted"))
    result = es.capture(candidate())
    assert not result.usable and "non-public address" in result.error


def test_403_fallback_rejects_non_public_final_url(monkeypatch):
    def validate(url):
        if url == "http://127.0.0.1/private":
            raise es.SourceError("source host resolves to non-public address 127.0.0.1")

    monkeypatch.setattr(es, "_validate_public_url", validate)
    calls = []

    def opener(request, _timeout):
        calls.append(request)
        if len(calls) == 1:
            raise _http_error("https://docs.example.com/forbidden", 403)
        return Response(b"private", "text/plain", url="http://127.0.0.1/private")

    got = es.capture(candidate(), opener=opener)
    assert not got.usable
    assert got.fallback_attempted
    assert "non-public address" in got.error
    assert len(calls) == 2


def test_slow_stream_cannot_outlive_capture_deadline(monkeypatch):
    monkeypatch.setattr(es, "_validate_public_url", lambda _url: None)
    now = [0.0]

    class SlowResponse(Response):
        def read1(self, _size):
            now[0] += 3.0
            return b"x"

    got = es.capture(
        candidate(), opener=lambda _request, _timeout: SlowResponse(b"", "text/plain"),
        deadline=5.0, clock=lambda: now[0],
    )
    assert not got.usable
    assert "deadline expired" in got.error


def test_capture_with_spaces_in_url_records_error_instead_of_raising(monkeypatch):
    monkeypatch.setattr(es, "_validate_public_url", lambda _url: None)
    bad = candidate("https://www.example.com/Laws/Consolidated Law/1981/Order 1981")
    result = es.capture(bad)
    assert result.text is None
    assert result.error is not None
    assert "URL can't contain control characters" in result.error


def test_capture_all_records_unencodable_url_without_aborting_group(monkeypatch):
    monkeypatch.setattr(es, "_validate_public_url", lambda _url: None)
    bad = candidate("https://www.example.com/Laws/Consolidated Law/1981/Order 1981")
    got = es.capture_all([bad], workers=1)
    assert len(got) == 1
    assert got[0].text is None
    assert got[0].candidate.url == bad.url
    assert got[0].error is not None and "URL can't contain control characters" in got[0].error


@pytest.mark.parametrize("failure", [
    http.client.BadStatusLine("junk"),
    http.client.LineTooLong("header line"),
    http.client.IncompleteRead(b"partial", 5),
], ids=lambda failure: type(failure).__name__)
@pytest.mark.parametrize("stage", ["open", "read"])
def test_malformed_http_reply_fails_only_its_own_source(monkeypatch, failure, stage):
    monkeypatch.setattr(es, "_validate_public_url", lambda _url: None)
    bad = candidate("https://bad.example.com/page")
    good = candidate("https://good.example.com/page")

    class Reply:
        status = 200
        headers = Message()

        def __init__(self, url):
            self.url = url
            self.body = [b"Useful evidence."]

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return None

        def geturl(self):
            return self.url

        def read1(self, _size):
            if self.url == bad.url:
                raise failure
            return self.body.pop() if self.body else b""

    Reply.headers["Content-Type"] = "text/plain"

    def opener(request, _timeout):
        if stage == "open" and request.full_url == bad.url:
            raise failure
        return Reply(request.full_url)

    got = es.capture_all(
        [bad, good], capture_one=lambda row: es.capture(row, opener=opener), workers=1,
    )
    assert [row.candidate.url for row in got] == [bad.url, good.url]
    assert got[0].text is None
    assert got[0].error == es._bounded_error(failure)
    assert got[1].usable
    assert got[1].text == "Useful evidence."
