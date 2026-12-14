import http.client
import socket
import threading
import unittest
from unittest.mock import patch
from opendevops.config import Config
from opendevops.server import Server, Handler


class HardeningTests(unittest.TestCase):
    def test_server_requires_valid_token(self):
        for token in ('', 'short', 'x'*24+'\n', 'é'*24):
            with self.subTest(token=token), self.assertRaises(ValueError):
                Server(0, Config(token=token))

    def test_concurrency_bound_and_recovery(self):
        started = threading.Event()
        release = threading.Event()
        lock = threading.Lock()
        workers = 0
        original = Handler.handle

        def blocked(handler):
            nonlocal workers
            with lock:
                workers += 1
                if workers == 2:
                    started.set()
            if not release.wait(5):
                return
            original(handler)

        with patch.object(Server, 'MAX_CONNECTIONS', 2):
            with Server(0, Config(token='x'*32)) as server:
                t = threading.Thread(target=server.serve_forever, daemon=True)
                t.start()
                sockets = []
                try:
                    with patch.object(Handler, 'handle', blocked):
                        for _ in range(2):
                            sockets.append(socket.create_connection(('127.0.0.1', server.server_port), timeout=3))
                        self.assertTrue(started.wait(3))
                        with socket.create_connection(('127.0.0.1', server.server_port), timeout=3) as extra:
                            try:
                                self.assertEqual(extra.recv(1), b'')
                            except ConnectionResetError:
                                pass
                        self.assertEqual(workers, 2)
                        for sock in sockets:
                            sock.close()
                        release.set()
                    # Wait for both worker slots to be returned, then release them.
                    acquired = 0
                    try:
                        for _ in range(2):
                            self.assertTrue(server.connection_slots.acquire(timeout=3))
                            acquired += 1
                    finally:
                        for _ in range(acquired):
                            server.connection_slots.release()
                    conn = http.client.HTTPConnection('127.0.0.1', server.server_port, timeout=3)
                    try:
                        conn.request('GET', '/')
                        self.assertEqual(conn.getresponse().status, 200)
                    finally:
                        conn.close()
                finally:
                    release.set()
                    for sock in sockets:
                        sock.close()
                    server.shutdown()
                    t.join()
