import asyncio
import time
import unittest
from unittest.mock import patch
from fastapi import HTTPException
from twiggy_concurrency.limits import Admission, configured_limit
from twiggy_web import app as web


class LimitTests(unittest.IsolatedAsyncioTestCase):
    def test_reservation_and_recovery(self):
        limit = Admission(2)
        with limit.reserve():
            with limit.reserve():
                with self.assertRaises(HTTPException) as error:
                    with limit.reserve():
                        self.fail("over capacity")
                self.assertEqual(error.exception.status_code, 429)
                self.assertEqual(error.exception.headers["Retry-After"], "3")
            self.assertEqual(limit.active, 1)
        self.assertEqual((limit.active, limit.peak), (0, 2))
        with self.assertRaises(RuntimeError):
            with limit.reserve():
                raise RuntimeError()
        self.assertEqual(limit.active, 0)

    def test_login_reservations_and_expired_busy_session(self):
        old = web.Conversation("test", None, time.monotonic()-10)
        with patch.object(web, "sessions", {"expired": old}), patch.object(web, "login_admission", Admission(1)):
            with web.session_slot():
                self.assertNotIn("expired", web.sessions)
                with self.assertRaises(HTTPException):
                    with web.session_slot():
                        pass
                web.sessions["new"] = web.Conversation("test", None, time.monotonic()+10)
            with self.assertRaises(HTTPException):
                with web.session_slot():
                    pass

    async def test_expired_busy_not_purged(self):
        old = web.Conversation("test", None, time.monotonic()-10)
        await old.lock.acquire()
        with patch.object(web, "sessions", {"expired": old}), patch.object(web, "login_admission", Admission(1)):
            with self.assertRaises(HTTPException):
                with web.session_slot():
                    pass
            self.assertIn("expired", web.sessions)
        old.lock.release()

    def test_config_bounds(self):
        for value in ("0", "31", "eight"):
            with patch.dict("os.environ", {"CAP": value}):
                with self.assertRaises(RuntimeError):
                    configured_limit("CAP", 8, 30)
        with patch.dict("os.environ", {"CAP": "4"}):
            self.assertEqual(configured_limit("CAP", 8, 30), 4)

    async def test_disconnect_before_first_chunk(self):
        session = web.Conversation("test", None, time.monotonic()+10)
        limit = Admission(1)
        with patch.object(web, "chat_admission", limit), patch.object(web, "sessions", {"valid":session}):
            response = await web.chat(web.Turn(text="cart"), "valid")
            async def send(message):
                raise OSError("disconnected")
            async def receive():
                await asyncio.Future()
            with self.assertRaises(Exception):
                await response({"type":"http","asgi":{"spec_version":"2.4"}},receive,send)
            self.assertFalse(session.lock.locked())
            self.assertEqual(limit.active, 0)

    async def test_disconnect_during_stream(self):
        session = web.Conversation("test", None, time.monotonic()+10)
        limit = Admission(1)
        cancelled = asyncio.Event()
        async def fake_turn(sess, text, queue):
            try:
                queue.put_nowait({"started":True})
                await asyncio.Future()
            finally:
                cancelled.set()
        with patch.object(web, "chat_admission", limit), patch.object(web, "sessions", {"valid":session}), patch.object(web,"run_turn",fake_turn):
            response = await web.chat(web.Turn(text="cart"), "valid")
            async def send(message):
                if message["type"] == "http.response.body":
                    raise OSError("disconnected")
            async def receive():
                await asyncio.Future()
            with self.assertRaises(Exception):
                await asyncio.wait_for(response({"type":"http","asgi":{"spec_version":"2.4"}},receive,send), 3)
            self.assertTrue(cancelled.is_set())
            self.assertFalse(session.lock.locked())
            self.assertEqual(limit.active, 0)

    async def test_admission_released_before_terminal_frame(self):
        session = web.Conversation("test", None, time.monotonic()+10)
        limit = Admission(1)
        async def fake_turn(sess,text,queue):
            queue.put_nowait({"answer":"done"})
            queue.put_nowait(None)
        with patch.object(web,"chat_admission",limit),patch.object(web,"sessions",{"valid":session}),patch.object(web,"run_turn",fake_turn):
            response=await web.chat(web.Turn(text="cart"),"valid")
            async def send(message):
                if message["type"]=="http.response.body" and not message.get("more_body",False):
                    self.assertEqual(limit.active,0)
                    self.assertFalse(session.lock.locked())
                    # Simulate another request acquiring the session before the
                    # previous response's outer finally executes.
                    await session.lock.acquire()
            async def receive():
                await asyncio.Future()
            await asyncio.wait_for(response({"type":"http","asgi":{"spec_version":"2.4"}},receive,send),3)
            self.assertTrue(session.lock.locked())
            session.lock.release()
            self.assertEqual(limit.active,0)
