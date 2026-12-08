"""The far end of the harness's fake transports: accepts TCP connections and records
the CLOCK_MONOTONIC time at which each complete fixed-size message arrived.

    python3 sink.py PORTFILE OUTFILE SIZE[,SIZE...]

The n-th accepted connection carries messages of the n-th SIZE (the fans' frames and
the mouse's, each behind a 16-byte head; harness.py says the sizes). Runs in its own
process, so it adds no GIL contention to the engine under test.
"""
import json
import socket
import sys
import threading
import time

portfile, outfile, sizes = sys.argv[1], sys.argv[2], [int(s) for s in sys.argv[3].split(',')]
server = socket.create_server(('127.0.0.1', 0))
with open(portfile, 'w') as stream:
    stream.write(str(server.getsockname()[1]))
arrivals = [[] for _ in sizes]
done = threading.Event()


def serve(index, conn):
    size, buf, log = sizes[index], b'', arrivals[index]
    while True:
        chunk = conn.recv(65536)
        if not chunk:
            break
        now = time.monotonic_ns()
        buf += chunk
        while len(buf) >= size:
            log.append(now)
            buf = buf[size:]
    if all(not t.is_alive() or t is threading.current_thread() for t in workers):
        done.set()


workers = []
for i in range(len(sizes)):
    conn, _ = server.accept()
    conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    worker = threading.Thread(target=serve, args=(i, conn))
    workers.append(worker)
    worker.start()
for worker in workers:
    worker.join()
with open(outfile, 'w') as stream:
    json.dump(arrivals, stream)
