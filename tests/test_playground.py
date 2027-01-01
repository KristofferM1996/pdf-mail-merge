"""The web page uses the real program. These tests check its tricks and the big list."""

import json
from collections import Counter

import pytest

from demo_site.playground import Run


def start(*tricks):
    run = Run(tricks)
    rows = json.loads(run.check())
    run.make(0, len(rows))
    return run, rows


def test_a_thousand_people_get_the_notice_for_their_own_company():
    run, rows = start()
    assert len(rows) == 1000 and not any(reason for _, reason in rows)
    assert run.count_right() == 1000
    run.close()


@pytest.mark.parametrize(
    "trick, stopped, reason",
    [
        ("swap", {"3005": 88, "3009": 92}, "the notice does not name the company"),
        ("delete", {"3008": 69}, "there is no notice for the company"),
        ("twice", {"3002": 77}, "there are 2 notices for the company"),
        ("address", {"3001": 1}, "the email address is not valid"),
    ],
)
def test_each_trick_stops_only_the_people_it_concerns(trick, stopped, reason):
    run, rows = start(trick)
    assert Counter(company for company, why in rows if why) == stopped
    assert {why for _, why in rows if why} == {reason}
    assert run.count_right() == len(list(run.drafts.iterdir())) == 1000 - sum(stopped.values())
    run.close()


def test_the_page_shows_what_is_in_the_finished_draft():
    run, rows = start("delete")
    place = next(n for n, (company, _) in enumerate(rows) if company == "3004")
    draft = json.loads(run.read(place))
    assert draft["file"] == "3004 notice.pdf"
    assert "Company: Bølgen Kafé AS" in draft["notice"]
    assert run.pdf(place).startswith(b"%PDF") and b"X-Unsent: 1" in run.eml(place)
    missing = next(n for n, (_, reason) in enumerate(rows) if reason)
    assert json.loads(run.read(missing))["reason"] == "there is no notice for the company"
    run.close()
