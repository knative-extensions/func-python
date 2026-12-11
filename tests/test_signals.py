import asyncio
import signal

import pytest

import func_python.cloudevent
import func_python.http


@pytest.mark.parametrize("middleware", [func_python.http, func_python.cloudevent])
def test_start_without_add_signal_handler(middleware, monkeypatch):
    """
    ensures that functions start, and stop gracefully on SIGINT, where the
    event loop does not support add_signal_handler, as on Windows.
    """
    def add_signal_handler(self, sig, callback, *args):
        raise NotImplementedError

    loop = asyncio.new_event_loop()
    monkeypatch.setattr(type(loop), "add_signal_handler", add_signal_handler)
    loop.close()
    monkeypatch.setenv("LISTEN_ADDRESS", "127.0.0.1:0")

    events = []

    class MyFunction:
        def start(self, cfg):
            events.append("start")
            # Interrupt once the server is up.
            asyncio.get_running_loop().call_later(
                1, signal.raise_signal, signal.SIGINT)

        def stop(self):
            events.append("stop")

        async def handle(self, scope, receive, send):
            pass

    def new():
        return MyFunction()

    names = [n for n in ("SIGINT", "SIGTERM", "SIGBREAK") if hasattr(signal, n)]
    handlers = {n: signal.getsignal(getattr(signal, n)) for n in names}
    try:
        middleware.serve(new)
    finally:
        for name, handler in handlers.items():
            signal.signal(getattr(signal, name), handler)

    assert events == ["start", "stop"]
