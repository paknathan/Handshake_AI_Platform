"""
Service layer: business rules and database queries, with no HTTP in sight.

Routers (routers/) parse the request and call a service; a service takes a
SQLAlchemy Session plus plain values, does the work, and either returns model
objects or raises a DomainError (exceptions.py).
"""
