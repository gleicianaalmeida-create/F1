import pytest

from f1.extract.openf1 import fetch_by_session, fetch_meetings, fetch_sessions


@pytest.fixture
def client(mocker):
    return mocker.Mock()


def test_fetch_meetings_filters_by_year(client):
    client.get.return_value = [{"meeting_key": 1}]

    assert fetch_meetings(client, 2024) == [{"meeting_key": 1}]
    client.get.assert_called_once_with("meetings", year=2024)


def test_fetch_meetings_without_year_fetches_all_seasons(client):
    fetch_meetings(client)

    client.get.assert_called_once_with("meetings")


def test_fetch_sessions_filters_by_meeting(client):
    fetch_sessions(client, 1229)

    client.get.assert_called_once_with("sessions", meeting_key=1229)


def test_fetch_by_session_filters_by_session(client):
    fetch_by_session(client, "laps", 9472)

    client.get.assert_called_once_with("laps", session_key=9472)


def test_fetch_by_session_rejects_unsupported_endpoint(client):
    with pytest.raises(ValueError, match="car_data"):
        fetch_by_session(client, "car_data", 9472)
    client.get.assert_not_called()
