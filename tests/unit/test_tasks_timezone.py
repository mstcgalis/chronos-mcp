"""Due times with an offset, checked in the iCalendar data that gets saved."""

from datetime import datetime
from unittest.mock import Mock, patch

import pytest
from icalendar import Calendar

from chronos_mcp.tasks import TaskManager
from chronos_mcp.tools import tasks as tools

EXISTING = """BEGIN:VCALENDAR
VERSION:2.0
PRODID:-//test//EN
BEGIN:VTODO
UID:t1
DTSTAMP:20270101T000000Z
DUE:20270101T120000Z
SUMMARY:Send the draft
END:VTODO
END:VCALENDAR
"""

# input, the UTC value that must be saved
CASES = [
    ("2027-11-01T18:00:00+01:00", "20271101T170000Z"),
    ("2027-07-01T18:00:00+02:00", "20270701T160000Z"),
    ("2027-11-01T18:00:00-05:30", "20271101T233000Z"),
    ("2027-11-01T18:00:00Z", "20271101T180000Z"),
    ("2027-11-01T18:00:00", "20271101T180000Z"),
]


@pytest.fixture
def calendar():
    calendar = Mock()
    calendars = Mock()
    calendars.get_calendar.return_value = calendar
    with patch.dict(tools._managers, {"task_manager": TaskManager(calendars)}):
        yield calendar


def saved_due(ical):
    due = Calendar.from_ical(ical).walk("VTODO")[0]["DUE"]
    return due.to_ical().decode()


@pytest.mark.asyncio
@pytest.mark.parametrize("due, expected", CASES)
async def test_create_task_keeps_the_instant(calendar, due, expected):
    result = await tools.create_task(
        calendar_uid="c",
        summary="Send the draft",
        description=None,
        due=due,
        priority=None,
        status="NEEDS-ACTION",
        related_to=None,
        account="demo",
    )

    assert result["success"], result
    assert saved_due(calendar.save_todo.call_args[0][0]) == expected


@pytest.mark.asyncio
@pytest.mark.parametrize("due, expected", CASES)
async def test_update_task_keeps_the_instant(calendar, due, expected):
    item = Mock()
    item.data = EXISTING

    with patch("chronos_mcp.tasks.get_item_with_fallback", return_value=item):
        result = await tools.update_task(
            calendar_uid="c",
            task_uid="t1",
            summary=None,
            description=None,
            due=due,
            priority=None,
            status=None,
            percent_complete=None,
            account="demo",
        )

    assert result["success"], result
    assert saved_due(item.data) == expected
    returned = datetime.fromisoformat(result["task"]["due"])
    assert returned.strftime("%Y%m%dT%H%M%SZ") == expected
