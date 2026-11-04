"""
Service layer: business rules and database queries, with no HTTP in sight.

Routers (routers/) parse the request and call a service; a service takes the
MongoDB `db` plus plain values, does the work, and either returns document
objects (models/) or raises a DomainError (exceptions.py).
"""
