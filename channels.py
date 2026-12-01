"""
PA 10: Channels (final PA of the semester).

A synchronized, bounded FIFO channel for passing GCHeap handles (PA 9)
between threads, plus a producer/consumer driver.

Reference-ownership protocol for a handle crossing the channel:

    producer:  h = heap.allocate(v)        refcount 1  (creator reference)
               ch.put(h)                   refcount 2  (channel's reference,
                                                        taken only once the
                                                        channel is open and
                                                        has space)
               heap.decref(h)              refcount 1  (creator released)
    consumer:  h = ch.get()                refcount 1  (channel's reference is
                                                        TRANSFERRED, no change)
               ... use heap.get(h) ...
               heap.decref(h)              refcount 0  -> freed

Because the channel holds its own reference while a value is buffered,
the producer dropping its reference can never free an object that is
still waiting to be delivered.

Synchronization: one lock shared by two condition variables,
`_not_full` (producers wait on it) and `_not_empty` (consumers wait on
it). Every wait is `Condition.wait()` inside a `while` loop that
re-checks its predicate, so there is no busy-waiting or sleep polling,
and spurious wakeups are harmless.
"""

import threading
from collections import deque
from typing import Any, Deque, List, Tuple

from gc_heap import GCHeap

_CLOSED_SENTINEL = object()


class Channel:
    def __init__(self, capacity: int, heap: GCHeap) -> None:
        if not isinstance(capacity, int) or capacity < 1:
            raise ValueError(f"Channel capacity must be a positive int, got {capacity!r}")
        self.capacity = capacity
        self.heap = heap
        self._buffer: Deque[Any] = deque()
        self._closed = False
        self._lock = threading.Lock()
        self._not_full = threading.Condition(self._lock)
        self._not_empty = threading.Condition(self._lock)

    def put(self, value: Any) -> None:
        """
        Block while the buffer is full. Once the channel is confirmed open
        and a slot is free, incref `value` (the channel's own reference)
        and enqueue it, then wake one waiting get().

        Raises RuntimeError if the channel is closed -- either before the
        call or while this producer was blocked. In that case no incref
        happens, so the creator reference stays solely with the caller.
        """
        with self._not_full:
            while not self._closed and len(self._buffer) >= self.capacity:
                self._not_full.wait()
            if self._closed:
                raise RuntimeError("put() on a closed channel")
            # Open and space available: take the channel's reference first,
            # then make the value visible to consumers.
            self.heap.incref(value)
            self._buffer.append(value)
            self._not_empty.notify()

    def get(self) -> Any:
        """
        Block while the buffer is empty and the channel is open. Returns
        the oldest buffered value, transferring the channel's reference to
        the caller (no refcount change here -- the caller must eventually
        decref it). Buffered values drain in FIFO order even after close();
        only an empty, closed channel returns Channel.CLOSED.
        """
        with self._not_empty:
            while not self._buffer and not self._closed:
                self._not_empty.wait()
            if not self._buffer:
                return Channel.CLOSED
            value = self._buffer.popleft()
            # A slot just freed up: wake exactly one blocked producer.
            self._not_full.notify()
            return value

    def close(self) -> None:
        """Mark closed and wake every blocked producer and consumer."""
        with self._lock:
            self._closed = True
            self._not_full.notify_all()
            self._not_empty.notify_all()

    @property
    def closed(self) -> bool:
        with self._lock:
            return self._closed

    def __len__(self) -> int:
        with self._lock:
            return len(self._buffer)

    CLOSED = _CLOSED_SENTINEL


def producer_consumer_driver(
    heap: GCHeap, values: list, channel: Channel, num_consumers: int = 1
) -> List[Tuple[int, Any]]:
    """
    One producer thread allocates + puts each value in `values` onto
    `channel`, then closes it. `num_consumers` consumer threads pull
    handles off, look up and record their value, then release their
    transferred reference, exiting cleanly on the CLOSED sentinel.
    Returns the list of delivered (handle, value) pairs.
    """
    delivered: List[Tuple[int, Any]] = []
    delivered_lock = threading.Lock()

    def produce() -> None:
        try:
            for v in values:
                handle = heap.allocate(v)  # creator reference (refcount 1)
                try:
                    channel.put(handle)  # channel reference (refcount 2)
                finally:
                    # Release the creator reference whether the put succeeded
                    # (channel now owns one) or was rejected (nobody else does).
                    heap.decref(handle)
        finally:
            # Always close, even if a put fails, so consumers never hang.
            channel.close()

    def consume() -> None:
        while True:
            handle = channel.get()
            if handle is Channel.CLOSED:
                return
            try:
                value = heap.get(handle)
                with delivered_lock:
                    delivered.append((handle, value))
            finally:
                heap.decref(handle)  # release the transferred reference

    producer_thread = threading.Thread(target=produce, name="producer")
    consumer_threads = [
        threading.Thread(target=consume, name=f"consumer-{i}") for i in range(num_consumers)
    ]
    for t in [producer_thread] + consumer_threads:
        t.start()
    producer_thread.join()
    for t in consumer_threads:
        t.join(timeout=10.0)

    return delivered


def main() -> None:
    """Demo: sum 1..100 through a capacity-4 channel with 3 consumers."""
    heap = GCHeap()
    channel = Channel(capacity=4, heap=heap)
    values = list(range(1, 101))
    delivered = producer_consumer_driver(heap, values, channel, num_consumers=3)
    total = sum(v for _, v in delivered)
    print(f"delivered {len(delivered)} values, sum = {total} (expected {sum(values)})")
    print(f"live handles after run: {heap.live_count()}")


if __name__ == "__main__":
    main()
