
import threading

import app.worker as worker


def test_heartbeat_loop_stops_when_event_is_set(monkeypatch):
    stop_event = threading.Event()
    heartbeat_calls = []

    def fake_send_heartbeat():
        heartbeat_calls.append(True)

    monkeypatch.setattr(
        worker,
        "send_heartbeat",
        fake_send_heartbeat
    )
    monkeypatch.setattr(
        worker,
        "HEARTBEAT_INTERVAL",
        0.02
    )

    thread = threading.Thread(
        target=worker.heartbeat_loop,
        args=(stop_event,)
    )

    thread.start()
    thread.join(timeout=0.1)

    stop_event.set()
    thread.join(timeout=1)

    assert not thread.is_alive()
    assert len(heartbeat_calls) >= 1


def test_shutdown_event_interrupts_heartbeat_wait():
    stop_event = threading.Event()

    thread = threading.Thread(
        target=worker.heartbeat_loop,
        args=(stop_event,)
    )

    thread.start()

    stop_event.set()
    thread.join(timeout=1)

    assert not thread.is_alive()
