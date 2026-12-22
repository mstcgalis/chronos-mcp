"""The timezone option of the event tools, checked in the iCalendar data that gets saved."""

from unittest.mock import Mock, patch

import pytest
from icalendar import Calendar

from chronos_mcp.events import EventManager
from chronos_mcp.tools import events as tools

EXISTING = """BEGIN:VCALENDAR
VERSION:2.0
PRODID:-//test//EN
BEGIN:VEVENT
UID:e1
DTSTAMP:20270101T000000Z
DTSTART:20270701T060000Z
DTEND:20270701T070000Z
SUMMARY:Studio visit
END:VEVENT
END:VCALENDAR
"""


@pytest.fixture
def calendar():
    calendar = Mock()
    calendars = Mock()
    calendars.get_calendar.return_value = calendar
    with patch.dict(tools._managers, {"event_manager": EventManager(calendars)}):
        yield calendar


def dtstart(ical):
    event = Calendar.from_ical(ical).walk("VEVENT")[0]
    return event["DTSTART"].params.get("TZID"), event["DTSTART"].to_ical().decode()


async def create(**kwargs):
    defaults = dict.fromkeys(
        [
            "description",
            "location",
            "alarm_minutes",
            "recurrence_rule",
            "attendees_json",
            "related_to",
            "timezone",
        ]
    )
    defaults.update(calendar_uid="c", summary="Studio visit", all_day=False, account="demo")
    return await tools.create_event(**{**defaults, **kwargs})


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "start, end, zone, expected",
    [
        # no offset: 10:00 means 10:00 in the given zone
        (
            "2027-07-01T10:00",
            "2027-07-01T11:00",
            "Europe/Prague",
            ("Europe/Prague", "20270701T100000"),
        ),
        ("2027-07-01T10:00", "2027-07-01T11:00", "+05:30", ("UTC+05:30", "20270701T100000")),
        # explicit offset: same moment, shown in the given zone
        (
            "2027-07-01T08:00Z",
            "2027-07-01T09:00Z",
            "Europe/Prague",
            ("Europe/Prague", "20270701T100000"),
        ),
        # no zone: stored in UTC, as before
        ("2027-07-01T10:00", "2027-07-01T11:00", None, (None, "20270701T100000Z")),
        ("2027-07-01T10:00+02:00", "2027-07-01T11:00+02:00", None, (None, "20270701T080000Z")),
    ],
)
async def test_create_event(calendar, start, end, zone, expected):
    result = await create(start=start, end=end, timezone=zone)
    assert result["success"], result
    assert dtstart(calendar.save_event.call_args[0][0]) == expected


@pytest.mark.asyncio
async def test_create_event_unknown_zone(calendar):
    result = await create(start="2027-07-01T10:00", end="2027-07-01T11:00", timezone="Mars/Base")
    assert not result["success"]
    calendar.save_event.assert_not_called()


@pytest.mark.asyncio
async def test_create_recurring_event(calendar):
    result = await tools.create_recurring_event(
        calendar_uid="c",
        summary="Studio visit",
        start="2027-07-01T10:00",
        duration_minutes=60,
        recurrence_rule="FREQ=WEEKLY;COUNT=3",
        description=None,
        location=None,
        alarm_minutes=None,
        attendees_json=None,
        timezone="Europe/Prague",
        account="demo",
    )
    assert result["success"], result
    assert dtstart(calendar.save_event.call_args[0][0]) == ("Europe/Prague", "20270701T100000")


@pytest.mark.asyncio
async def test_update_event(calendar):
    saved = Mock(data=EXISTING)
    with patch("chronos_mcp.events.get_item_with_fallback", return_value=saved):
        result = await tools.update_event(
            calendar_uid="c",
            event_uid="e1",
            summary=None,
            description=None,
            start="2027-07-01T10:00",
            end="2027-07-01T11:00",
            location=None,
            all_day=None,
            alarm_minutes=None,
            recurrence_rule=None,
            attendees_json=None,
            timezone="Europe/Prague",
            account="demo",
        )
    assert result["success"], result
    assert dtstart(saved.data) == ("Europe/Prague", "20270701T100000")
