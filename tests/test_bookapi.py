import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import Mock, patch

from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from app.database import create_access_token, get_current_user_id
from app.main import booking, canсel_booking, log, password_hasher, require_admin
from app.models import Bookings, Rooms
from app.schemas import CreateBooking, UserLogin


class AuthTests(unittest.TestCase):
    def setUp(self):
        self.db = Mock(spec=Session)
        self.user = SimpleNamespace(id=7, password_hash=password_hasher.hash("test-password"))
        self.db.scalar.return_value = self.user

    @patch("app.database.jwt_secret", "test-key-at-least-thirty-two-bytes")
    def test_login_issues_token_for_user(self):
        result = log(UserLogin(username="alice", password="test-password"), self.db)
        credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=result.access_token)
        self.assertEqual(result.token_type, "bearer")
        self.assertEqual(get_current_user_id(credentials), self.user.id)

    def test_login_rejects_wrong_password(self):
        with self.assertRaises(HTTPException) as error:
            log(UserLogin(username="alice", password="wrong-password"), self.db)
        self.assertEqual(error.exception.status_code, 401)

    @patch("app.database.jwt_secret", "test-key-at-least-thirty-two-bytes")
    def test_auth_rejects_token_with_invalid_signature(self):
        token = create_access_token(self.user.id)
        credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)
        with patch("app.database.jwt_secret", "another-key-at-least-thirty-two-bytes"):
            with self.assertRaises(HTTPException) as error:
                get_current_user_id(credentials)
        self.assertEqual(error.exception.status_code, 401)

    def test_non_admin_cannot_create_room(self):
        self.db.scalar.return_value = False
        with self.assertRaises(HTTPException) as error:
            require_admin(self.db, self.user.id)
        self.assertEqual(error.exception.status_code, 403)


class BookingTests(unittest.TestCase):
    def setUp(self):
        self.db = Mock(spec=Session)
        self.db.get.return_value = Rooms(id=3, name="Room A", capacity=6)
        self.db.scalar.return_value = None
        self.starts_at = datetime(2030, 1, 7, 10, tzinfo=timezone(timedelta(hours=5)))
        self.ends_at = self.starts_at + timedelta(hours=1)

    def booking_data(self, **changes):
        data = {"room_id": 3, "starts_at": self.starts_at, "ends_at": self.ends_at}
        data.update(changes)
        return CreateBooking(**data)

    def test_available_room_can_be_booked(self):
        result = booking(self.booking_data(), self.db, user_id=7)
        self.assertEqual((result.room_id, result.user_id), (3, 7))
        self.assertEqual((result.starts_at, result.ends_at), (self.starts_at, self.ends_at))
        self.db.add.assert_called_once_with(result)
        self.db.commit.assert_called_once_with()

    def test_missing_room_returns_404(self):
        self.db.get.return_value = None
        with self.assertRaises(HTTPException) as error:
            booking(self.booking_data(), self.db, user_id=7)
        self.assertEqual(error.exception.status_code, 404)
        self.db.add.assert_not_called()

    def test_invalid_booking_intervals_return_422(self):
        cases = {
            "missing timezone": self.booking_data(starts_at=self.starts_at.replace(tzinfo=None)),
            "zero duration": self.booking_data(ends_at=self.starts_at),
            "before opening": self.booking_data(starts_at=self.starts_at.replace(hour=8)),
            "weekend": self.booking_data(
                starts_at=self.starts_at - timedelta(days=1),
                ends_at=self.ends_at - timedelta(days=1),
            ),
        }
        for name, data in cases.items():
            with self.subTest(name=name), self.assertRaises(HTTPException) as error:
                booking(data, self.db, user_id=7)
            self.assertEqual(error.exception.status_code, 422)
        self.db.add.assert_not_called()

    def test_conflicting_booking_returns_409(self):
        self.db.scalar.return_value = 12
        with self.assertRaises(HTTPException) as error:
            booking(self.booking_data(), self.db, user_id=7)
        self.assertEqual(error.exception.status_code, 409)
        self.db.add.assert_not_called()

    def test_cancel_deletes_booking_returned_for_owner(self):
        existing = Bookings(id=12, room_id=3, user_id=7)
        self.db.scalar.return_value = existing
        canсel_booking(12, self.db, user_id=7)
        self.assert_cancel_query_filters_by_booking_and_owner()
        self.db.delete.assert_called_once_with(existing)
        self.db.commit.assert_called_once_with()

    def test_cancel_returns_404_when_booking_is_unavailable_to_user(self):
        with self.assertRaises(HTTPException) as error:
            canсel_booking(12, self.db, user_id=7)
        self.assertEqual(error.exception.status_code, 404)
        self.assert_cancel_query_filters_by_booking_and_owner()
        self.db.delete.assert_not_called()
        self.db.commit.assert_not_called()

    def assert_cancel_query_filters_by_booking_and_owner(self):
        statement = self.db.scalar.call_args.args[0]
        self.assertEqual(statement.compile().params, {"id_1": 12, "user_id_1": 7})
