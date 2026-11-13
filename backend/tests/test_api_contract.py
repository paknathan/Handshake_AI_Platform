"""
The public API, frozen. If a route is added, removed or renamed this test fails,
so the change has to be deliberate (and the docs/ guides updated with it).
"""

EXPECTED = {
    ("DELETE", "/students/me/preferences"),
    ("GET", "/auth/me"),
    ("GET", "/companies/me/applications/{application_id}/resume"),
    ("GET", "/companies/me/events"),
    ("GET", "/companies/me/events/{event_id}/registrations"),
    ("GET", "/companies/me/jobs"),
    ("GET", "/companies/me/jobs/{job_id}/applications"),
    ("GET", "/companies/me/profile"),
    ("GET", "/companies/me/students"),
    ("GET", "/companies/me/students/{student_id}"),
    ("GET", "/events"),
    ("DELETE", "/jobs/{job_id}/save"),
    ("GET", "/assistant/conversation"),
    ("GET", "/events/{event_id}"),
    ("GET", "/health"),
    ("GET", "/jobs"),
    ("GET", "/jobs/saved"),
    ("GET", "/jobs/{job_id}"),
    ("GET", "/students"),
    ("GET", "/students/me/applications"),
    ("GET", "/students/me/notifications"),
    ("GET", "/students/me/preferences"),
    ("GET", "/students/me/profile"),
    ("GET", "/students/me/registrations"),
    ("GET", "/students/{student_id}"),
    ("POST", "/assistant/chat"),
    ("POST", "/assistant/confirm"),
    ("POST", "/auth/company/login"),
    ("POST", "/auth/company/signup"),
    ("POST", "/auth/logout"),
    ("POST", "/auth/student/login"),
    ("POST", "/auth/student/signup"),
    ("POST", "/companies/me/events"),
    ("POST", "/companies/me/jobs"),
    ("POST", "/companies/me/profile-picture"),
    ("POST", "/events/{event_id}/register"),
    ("POST", "/jobs/{job_id}/apply"),
    ("POST", "/jobs/{job_id}/save"),
    ("POST", "/students/me/profile-picture"),
    ("PUT", "/companies/me/applications/{application_id}/status"),
    ("PUT", "/companies/me/profile"),
    ("PUT", "/students/me/applications/{application_id}/resume"),
    ("PUT", "/students/me/preferences"),
    ("PUT", "/students/me/profile"),
}


def test_the_set_of_endpoints_is_exactly_the_documented_one(app):
    actual = {(m.upper(), p) for p, ms in app.openapi()["paths"].items() for m in ms}
    assert actual - EXPECTED == set(), "new endpoints (document them, then add them here)"
    assert EXPECTED - actual == set(), "endpoints that disappeared"
