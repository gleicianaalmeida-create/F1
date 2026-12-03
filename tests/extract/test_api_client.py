import httpx
import pytest
import respx

from f1.exceptions import ExtractionError
from f1.extract.api_client import OpenF1Client, build_query

BASE_URL = "https://api.test/v1"


class FakeTime:
    """Relógio e sleep falsos: registram as esperas sem esperar de verdade."""

    def __init__(self):
        self.now = 0.0
        self.sleeps: list[float] = []

    def clock(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


@pytest.fixture
def fake_time():
    return FakeTime()


@pytest.fixture
def client(fake_time):
    with OpenF1Client(
        BASE_URL,
        max_retries=2,
        request_interval=0,
        backoff_base=1,
        sleep=fake_time.sleep,
        clock=fake_time.clock,
    ) as api:
        yield api


def test_build_query_repeats_list_values_and_encodes_operators():
    query = build_query(
        {"session_key": 9161, "driver_number": [4, 81], "date__gte": "2023-01-01", "lap__lt": 5}
    )

    assert query == "session_key=9161&driver_number=4&driver_number=81&date%3E=2023-01-01&lap%3C5"


def test_build_query_formats_booleans_and_escapes_values():
    assert build_query({"is_pit_out_lap": True, "flag": "BLACK AND WHITE"}) == (
        "is_pit_out_lap=true&flag=BLACK%20AND%20WHITE"
    )


def test_build_query_rejects_unknown_operator():
    with pytest.raises(ValueError, match="Operador"):
        build_query({"date__between": "x"})


@respx.mock
def test_get_returns_records(client):
    route = respx.get(f"{BASE_URL}/laps").mock(
        return_value=httpx.Response(200, json=[{"lap_number": 1}])
    )

    assert client.get("laps", session_key=9161) == [{"lap_number": 1}]
    assert route.calls.last.request.url.query == b"session_key=9161"


@respx.mock
def test_get_sends_repeated_filters(client):
    route = respx.get(f"{BASE_URL}/drivers").mock(return_value=httpx.Response(200, json=[]))

    client.get("drivers", driver_number=[4, 81], session_key=9158)

    assert route.calls.last.request.url.query == (
        b"driver_number=4&driver_number=81&session_key=9158"
    )


@respx.mock
def test_get_returns_empty_list_on_empty_response(client):
    respx.get(f"{BASE_URL}/pit").mock(return_value=httpx.Response(200, json=[]))

    assert client.get("pit", session_key=1) == []


@respx.mock
def test_get_returns_empty_list_on_no_results_404(client):
    respx.get(f"{BASE_URL}/pit").mock(
        return_value=httpx.Response(404, json={"detail": "No results found."})
    )

    assert client.get("pit", session_key=1) == []


@respx.mock
def test_get_raises_on_other_404(client):
    respx.get(f"{BASE_URL}/nope").mock(return_value=httpx.Response(404, text="Not Found"))

    with pytest.raises(ExtractionError, match="404"):
        client.get("nope")


@respx.mock
def test_get_does_not_retry_client_errors(client, fake_time):
    route = respx.get(f"{BASE_URL}/laps").mock(return_value=httpx.Response(422, json={}))

    with pytest.raises(ExtractionError, match="422"):
        client.get("laps")
    assert route.call_count == 1
    assert fake_time.sleeps == []


@respx.mock
@pytest.mark.parametrize("status", [429, 500])
def test_get_retries_transient_status_with_backoff(client, fake_time, status):
    route = respx.get(f"{BASE_URL}/laps").mock(
        side_effect=[
            httpx.Response(status),
            httpx.Response(status),
            httpx.Response(200, json=[{"lap_number": 1}]),
        ]
    )

    assert client.get("laps") == [{"lap_number": 1}]
    assert route.call_count == 3
    assert fake_time.sleeps == [1, 2]


@respx.mock
def test_get_honors_retry_after_header(client, fake_time):
    respx.get(f"{BASE_URL}/laps").mock(
        side_effect=[
            httpx.Response(429, headers={"Retry-After": "7"}),
            httpx.Response(200, json=[]),
        ]
    )

    client.get("laps")

    assert fake_time.sleeps == [7.0]


@respx.mock
def test_get_ignores_non_numeric_retry_after(client, fake_time):
    respx.get(f"{BASE_URL}/laps").mock(
        side_effect=[
            httpx.Response(503, headers={"Retry-After": "Wed, 21 Oct 2015 07:28:00 GMT"}),
            httpx.Response(200, json=[]),
        ]
    )

    client.get("laps")

    assert fake_time.sleeps == [1]


@respx.mock
def test_get_raises_after_exhausting_retries(client):
    route = respx.get(f"{BASE_URL}/laps").mock(return_value=httpx.Response(500))

    with pytest.raises(ExtractionError, match="após 3 tentativas"):
        client.get("laps")
    assert route.call_count == 3


@respx.mock
def test_get_retries_network_errors_and_preserves_cause(client):
    respx.get(f"{BASE_URL}/laps").mock(side_effect=httpx.ConnectError("boom"))

    with pytest.raises(ExtractionError, match="Falha de rede") as info:
        client.get("laps")
    assert isinstance(info.value.__cause__, httpx.ConnectError)


@respx.mock
def test_get_recovers_from_timeout(client):
    respx.get(f"{BASE_URL}/laps").mock(
        side_effect=[httpx.ReadTimeout("lento"), httpx.Response(200, json=[{"a": 1}])]
    )

    assert client.get("laps") == [{"a": 1}]


@respx.mock
def test_get_raises_on_invalid_json(client):
    respx.get(f"{BASE_URL}/laps").mock(return_value=httpx.Response(200, text="<html>"))

    with pytest.raises(ExtractionError, match="JSON"):
        client.get("laps")


@respx.mock
def test_get_raises_when_payload_is_not_a_list(client):
    respx.get(f"{BASE_URL}/laps").mock(return_value=httpx.Response(200, json={"detail": "x"}))

    with pytest.raises(ExtractionError, match="esperava lista"):
        client.get("laps")


@respx.mock
def test_get_waits_request_interval_between_calls(fake_time):
    respx.get(f"{BASE_URL}/laps").mock(return_value=httpx.Response(200, json=[]))
    api = OpenF1Client(BASE_URL, request_interval=0.5, sleep=fake_time.sleep, clock=fake_time.clock)

    api.get("laps")
    fake_time.now += 0.2
    api.get("laps")
    api.close()

    assert fake_time.sleeps == [pytest.approx(0.3)]


def test_close_keeps_injected_http_client_open():
    http = httpx.Client()
    OpenF1Client(BASE_URL, http_client=http).close()

    assert not http.is_closed
    http.close()
