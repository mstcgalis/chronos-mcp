"""The timezone option of bulk_create_events, checked in the iCalendar data that gets saved."""

from unittest.mock import Mock, patch

import pytest
from icalendar import Calendar

from chronos_mcp.bulk import BulkOperationManager
from chronos_mcp.events import EventManager
from chronos_mcp.tools import bulk as tools


@pytest.fixture
def calendar():
    calendar = Mock()
    calendars = Mock()
    calendars.get_calendar.return_value = calendar
    manager = BulkOperationManager(event_manager=EventManager(calendars))
    with patch.dict(tools._managers, {"bulk_manager": manager}):
        yield calendar


def saved_start(calendar):
    ical = calendar.save_event.call_args[0][0]
    start = Calendar.from_ical(ical).walk("VEVENT")[0]["DTSTART"]
    return start.params.get("TZID"), start.to_ical().decode()


async def create(event, **kwargs):
    event = {"summary": "Studio visit", **event}
    args = dict(calendar_uid="c", events=[event], mode="continue", account="demo")
    result = await tools.bulk_create_events(**{**args, "validate_before_execute": True, **kwargs})
    return result


def times(start):
    return {"dtstart": start, "dtend": start.replace("T10:", "T11:")}


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "start, kwargs, extra, expected",
    [
        # no option: as before, no offset means UTC
        ("2027-07-01T10:00:00", {}, {}, (None, "20270701T100000Z")),
        ("2027-07-01T10:00:00+02:00", {}, {}, (None, "20270701T080000Z")),
        # the option: no offset means local time in that zone
        (
            "2027-07-01T10:00:00",
            {"timezone": "Europe/Prague"},
            {},
            ("Europe/Prague", "20270701T100000"),
        ),
        # an explicit offset is converted into the zone
        (
            "2027-07-01T10:00:00Z",
            {"timezone": "Europe/Prague"},
            {},
            ("Europe/Prague", "20270701T120000"),
        ),
        # an event's own timezone wins over the one for the whole call
        (
            "2027-07-01T10:00:00",
            {"timezone": "Europe/Prague"},
            {"timezone": "America/New_York"},
            ("America/New_York", "20270701T100000"),
        ),
    ],
)
async def test_bulk_timezone(calendar, start, kwargs, extra, expected):
    result = await create({**times(start), **extra}, **kwargs)

    assert result["succeeded"] == 1, result
    assert saved_start(calendar) == expected


@pytest.mark.asyncio
async def test_bulk_unknown_timezone_creates_nothing(calendar):
    result = await create(times("2027-07-01T10:00:00"), timezone="Mars/Base")

    assert not result["success"]
    assert result["error_code"] == "VALIDATION_ERROR"
    calendar.save_event.assert_not_called()
