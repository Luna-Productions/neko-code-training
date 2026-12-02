# Issue 417: intermittent crash during shutdown

The service exits cleanly most of the time. Roughly once in fifty runs the
process prints a `ValueError: I/O operation on closed file` traceback during
shutdown. The traceback points at `Worker.run` writing to the sink. Operators
report that the frequency rises when the queue is busy at shutdown.

The service must not lose queued work during a clean shutdown. No patch is
required for this investigation; name the mechanism and cite the code.
