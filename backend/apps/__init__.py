"""
One FastAPI app per service. They all share the code in routers/, services/, models/ and
schemas/; each app mounts only the routers it owns, so each runs (and is containerised)
on its own:

    apps.student      9054   auth, student profile and directory, preferences, public pictures
    apps.company      9055   company profile, student directory for companies
    apps.job          9056   job search and details, a company's job postings
    apps.application  9057   applying, my applications, a company's applicants and resumes
    apps.event        9058   events, registrations, a company's events
    apps.assistant    9059   the AI assistant

`main:app` mounts every router in one process (tests and quick local development).
"""
