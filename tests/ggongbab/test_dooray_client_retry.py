# -*- coding: utf-8 -*-
"""A dropped Dooray connection is retried a bounded number of times; an answer is never retried."""
from __future__ import annotations

import http.client
import io
import json
import urllib.error

import pytest

from ggongbab.collectors import dooray
from ggongbab.collectors.base import CollectorError
from ggongbab.collectors.dooray import DoorayClient

OK = {"header": {"isSuccessful": True}, "result": [{"id": "1"}]}


class Reply:
    """What urlopen returns: a context manager with read()."""

    def __init__(self, body):
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self):
        return self.body


def scripted(monkeypatch, steps):
    """Make urlopen walk through `steps`: an exception is raised, anything else is returned."""
    calls = []

    def fake(req, timeout=None, context=None):
        calls.append(req.full_url)
        step = steps[min(len(calls), len(steps)) - 1]
        if isinstance(step, BaseException):
            raise step
        return step

    monkeypatch.setattr(dooray.urllib.request, "urlopen", fake)
    return calls


@pytest.fixture
def client():
    c = DoorayClient("https://api.gov-dooray.com", "token")
    c.waits = []
    c._sleep = c.waits.append
    return c


def reply(payload=OK):
    return Reply(json.dumps(payload).encode("utf-8"))


def test_a_closed_connection_is_retried_and_then_succeeds(monkeypatch, client):
    gone = http.client.RemoteDisconnected("Remote end closed connection without response")
    calls = scripted(monkeypatch, [gone, gone, reply()])
    assert client.get_json("/x") == OK
    assert len(calls) == 3
    assert client.waits == [2.0, 5.0]


def test_gives_up_after_two_retries_with_a_clean_collector_error(monkeypatch, client):
    gone = http.client.RemoteDisconnected("Remote end closed connection without response")
    calls = scripted(monkeypatch, [gone])
    with pytest.raises(CollectorError) as caught:
        client.get_json("/project/v1/projects/p/posts")
    assert len(calls) == 3
    assert str(caught.value) == "dooray /project/v1/projects/p/posts: RemoteDisconnected"
    assert client.waits == [2.0, 5.0]


@pytest.mark.parametrize("error", [
    ConnectionResetError(),
    TimeoutError(),
    urllib.error.URLError("temporary failure"),
    http.client.IncompleteRead(b""),
])
def test_other_dropped_connections_are_retried_too(monkeypatch, client, error):
    calls = scripted(monkeypatch, [error, reply()])
    assert client.get_json("/x") == OK
    assert len(calls) == 2


def test_an_http_status_is_never_retried(monkeypatch, client):
    status = urllib.error.HTTPError("https://x", 401, "no", {}, io.BytesIO(b""))
    calls = scripted(monkeypatch, [status])
    with pytest.raises(CollectorError, match="HTTP 401"):
        client.get_json("/x")
    assert len(calls) == 1
    assert client.waits == []


def test_malformed_json_is_never_retried(monkeypatch, client):
    calls = scripted(monkeypatch, [Reply(b"<html>")])
    with pytest.raises(CollectorError, match="JSONDecodeError"):
        client.get_json("/x")
    assert len(calls) == 1


def test_an_unsuccessful_header_is_still_reported(monkeypatch, client):
    scripted(monkeypatch, [reply({"header": {"isSuccessful": False, "resultMessage": "denied"}})])
    with pytest.raises(CollectorError, match="denied"):
        client.get_json("/x")


def test_the_default_waits_are_short():
    assert DoorayClient.retry_waits == (2.0, 5.0)
    assert sum(DoorayClient.retry_waits) <= 10
