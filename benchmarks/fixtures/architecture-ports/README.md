# Notification architecture fixture

A T4 architectural fixture. `core.service` currently constructs a concrete email
adapter directly. The task is to invert that dependency without changing the
observable message format.
