from __future__ import annotations

from collections.abc import Generator
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import UTC, datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    create_engine,
    func,
    select,
)
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

from course_registration.clock import Clock
from course_registration.errors import (
    AlreadyEnrolledError,
    AlreadyWaitlistedError,
    ConflictError,
    NotEnrolledError,
    PrerequisiteNotMetError,
    ResourceNotFoundError,
    ValidationError,
)
from course_registration.models import (
    DroppedRegistration,
    RegistrationPage,
    RegistrationRecord,
    RegistrationState,
    validate_learner_id,
)


class SqlBase(DeclarativeBase):
    pass


class OfferingRow(SqlBase):
    __tablename__ = "offerings"
    __table_args__ = (
        CheckConstraint("capacity > 0", name="ck_offerings_positive_capacity"),
        CheckConstraint(
            "next_waitlist_sequence > 0",
            name="ck_offerings_positive_waitlist_sequence",
        ),
    )

    offering_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    capacity: Mapped[int] = mapped_column(Integer, nullable=False)
    next_waitlist_sequence: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
    )


class RegistrationRow(SqlBase):
    __tablename__ = "registrations"
    __table_args__ = (
        CheckConstraint(
            "state IN ('ENROLLED', 'WAITLISTED')",
            name="ck_registrations_valid_state",
        ),
        CheckConstraint(
            "(state = 'WAITLISTED' AND waitlist_sequence IS NOT NULL) OR "
            "(state = 'ENROLLED' AND waitlist_sequence IS NULL)",
            name="ck_registrations_waitlist_sequence_state",
        ),
        UniqueConstraint(
            "offering_id",
            "waitlist_sequence",
            name="uq_registrations_offering_waitlist_sequence",
        ),
    )

    learner_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    offering_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("offerings.offering_id", ondelete="RESTRICT"),
        nullable=False,
    )
    state: Mapped[str] = mapped_column(String(16), nullable=False)
    eligible: Mapped[bool] = mapped_column(Boolean, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )
    waitlist_sequence: Mapped[int | None] = mapped_column(Integer, nullable=True)


class SqlAlchemyOfferingRepository:
    def __init__(
        self,
        database_url: str,
        capacity: int,
        offering_id: str,
        clock: Clock,
        *,
        engine: Engine | None = None,
    ) -> None:
        if not isinstance(capacity, int) or isinstance(capacity, bool) or capacity < 1:
            raise ValidationError("capacity must be a positive integer.")
        if not offering_id or len(offering_id) > 64:
            raise ValidationError("offering_id must be 1-64 characters.")
        if database_url.startswith("postgresql://"):
            database_url = database_url.replace(
                "postgresql://",
                "postgresql+psycopg://",
                1,
            )
        self._engine = engine or create_engine(
            database_url,
            pool_pre_ping=True,
            pool_recycle=300,
        )
        self._sessions = sessionmaker(
            bind=self._engine,
            expire_on_commit=False,
            class_=Session,
        )
        self._capacity = capacity
        self._offering_id = offering_id
        self._clock = clock
        self._active_session: ContextVar[Session | None] = ContextVar(
            f"registration_session_{id(self)}",
            default=None,
        )

    @property
    def engine(self) -> Engine:
        return self._engine

    @property
    def capacity(self) -> int:
        return self._capacity

    @property
    def enrolled_count(self) -> int:
        with self._session_scope() as session:
            return int(
                session.scalar(
                    select(func.count())
                    .select_from(RegistrationRow)
                    .where(
                        RegistrationRow.offering_id == self._offering_id,
                        RegistrationRow.state == RegistrationState.ENROLLED.value,
                    )
                )
                or 0
            )

    def ensure_offering(self) -> None:
        with self._sessions() as session, session.begin():
            if session.get(OfferingRow, self._offering_id) is None:
                try:
                    with session.begin_nested():
                        session.add(
                            OfferingRow(
                                offering_id=self._offering_id,
                                capacity=self._capacity,
                                next_waitlist_sequence=1,
                            )
                        )
                        session.flush()
                except IntegrityError:
                    pass
            offering = session.get(OfferingRow, self._offering_id)
            if offering is None:
                raise ResourceNotFoundError("The configured offering was not found.")
            if offering.capacity != self._capacity:
                raise ValidationError(
                    "Configured capacity does not match the persisted offering."
                )

    @contextmanager
    def transaction(self) -> Generator[object, None, None]:
        if self._active_session.get() is not None:
            raise RuntimeError("Nested repository transactions are not supported.")
        with self._sessions() as session, session.begin():
            offering = session.scalar(
                select(OfferingRow)
                .where(OfferingRow.offering_id == self._offering_id)
                .with_for_update()
            )
            if offering is None:
                raise ResourceNotFoundError("The configured offering was not found.")
            token = self._active_session.set(session)
            try:
                yield self
            finally:
                self._active_session.reset(token)

    def find_by_learner_id(self, learner_id: str) -> RegistrationRecord | None:
        validate_learner_id(learner_id)
        with self._session_scope() as session:
            row = session.get(RegistrationRow, learner_id)
            if row is None or row.offering_id != self._offering_id:
                return None
            return _to_record(row)

    def list_registrations(
        self,
        state: RegistrationState | None = None,
        offset: int = 0,
        limit: int = 50,
    ) -> RegistrationPage:
        _validate_page(offset, limit)
        if state is not None and not isinstance(state, RegistrationState):
            raise ValidationError("state must be an active registration state.")
        with self._session_scope() as session:
            statement = select(RegistrationRow).where(
                RegistrationRow.offering_id == self._offering_id
            )
            count_statement = (
                select(func.count())
                .select_from(RegistrationRow)
                .where(RegistrationRow.offering_id == self._offering_id)
            )
            if state is not None:
                statement = statement.where(RegistrationRow.state == state.value)
                count_statement = count_statement.where(
                    RegistrationRow.state == state.value
                )
            rows = session.scalars(
                statement.order_by(
                    RegistrationRow.waitlist_sequence.asc().nulls_last(),
                    RegistrationRow.learner_id.asc(),
                )
                .offset(offset)
                .limit(limit)
            ).all()
            total = int(session.scalar(count_statement) or 0)
            return RegistrationPage(
                records=tuple(_to_record(row) for row in rows),
                offset=offset,
                limit=limit,
                total=total,
            )

    def enroll(self, learner_id: str) -> RegistrationRecord:
        validate_learner_id(learner_id)
        if self._active_session.get() is None:
            with self.transaction():
                return self.enroll(learner_id)
        with self._session_scope() as session:
            self._ensure_unregistered(session, learner_id)
            if self.enrolled_count >= self._capacity:
                raise ConflictError("The offering has no available seats.")
            now = self._now()
            row = RegistrationRow(
                learner_id=learner_id,
                offering_id=self._offering_id,
                state=RegistrationState.ENROLLED.value,
                eligible=True,
                created_at=now,
                updated_at=now,
            )
            session.add(row)
            session.flush()
            return _to_record(row)

    def add_to_waitlist(
        self,
        learner_id: str,
        eligible: bool = True,
    ) -> RegistrationRecord:
        validate_learner_id(learner_id)
        if not isinstance(eligible, bool):
            raise ValidationError("eligible must be a boolean.")
        if not eligible:
            raise PrerequisiteNotMetError()
        if self._active_session.get() is None:
            with self.transaction():
                return self.add_to_waitlist(learner_id, eligible)
        with self._session_scope() as session:
            self._ensure_unregistered(session, learner_id)
            offering = session.get(OfferingRow, self._offering_id)
            if offering is None:
                raise ResourceNotFoundError("The configured offering was not found.")
            now = self._now()
            row = RegistrationRow(
                learner_id=learner_id,
                offering_id=self._offering_id,
                state=RegistrationState.WAITLISTED.value,
                eligible=eligible,
                created_at=now,
                updated_at=now,
                waitlist_sequence=offering.next_waitlist_sequence,
            )
            offering.next_waitlist_sequence += 1
            session.add(row)
            session.flush()
            return _to_record(row)

    def drop_enrollment(self, learner_id: str) -> DroppedRegistration:
        validate_learner_id(learner_id)
        if self._active_session.get() is None:
            with self.transaction():
                return self.drop_enrollment(learner_id)
        with self._session_scope() as session:
            row = session.get(RegistrationRow, learner_id)
            if (
                row is None
                or row.offering_id != self._offering_id
                or row.state != RegistrationState.ENROLLED.value
            ):
                raise NotEnrolledError()
            dropped = DroppedRegistration(
                learner_id=row.learner_id,
                created_at=_utc(row.created_at),
                dropped_at=self._now(),
            )
            session.delete(row)
            session.flush()
            return dropped

    def promote(self, learner_id: str) -> RegistrationRecord:
        validate_learner_id(learner_id)
        if self._active_session.get() is None:
            with self.transaction():
                return self.promote(learner_id)
        with self._session_scope() as session:
            row = session.get(RegistrationRow, learner_id)
            if (
                row is None
                or row.offering_id != self._offering_id
                or row.state != RegistrationState.WAITLISTED.value
            ):
                raise ConflictError("Only a waitlisted learner can be promoted.")
            if not row.eligible:
                raise PrerequisiteNotMetError()
            if self.enrolled_count >= self._capacity:
                raise ConflictError("The offering has no available seats.")
            row.state = RegistrationState.ENROLLED.value
            row.updated_at = self._now()
            row.waitlist_sequence = None
            session.flush()
            return _to_record(row)

    def refresh_waitlist_eligibility(
        self,
        learner_id: str,
        eligible: bool,
    ) -> RegistrationRecord:
        validate_learner_id(learner_id)
        if not isinstance(eligible, bool):
            raise ValidationError("eligible must be a boolean.")
        if self._active_session.get() is None:
            with self.transaction():
                return self.refresh_waitlist_eligibility(learner_id, eligible)
        with self._session_scope() as session:
            row = session.get(RegistrationRow, learner_id)
            if (
                row is None
                or row.offering_id != self._offering_id
                or row.state != RegistrationState.WAITLISTED.value
            ):
                raise ConflictError("Only a waitlisted learner can be re-evaluated.")
            row.eligible = eligible
            row.updated_at = self._now()
            session.flush()
            return _to_record(row)

    def close(self) -> None:
        self._engine.dispose()

    @contextmanager
    def _session_scope(self) -> Generator[Session, None, None]:
        active = self._active_session.get()
        if active is not None:
            yield active
            return
        with self._sessions() as session, session.begin():
            yield session

    def _ensure_unregistered(self, session: Session, learner_id: str) -> None:
        row = session.get(RegistrationRow, learner_id)
        if row is None or row.offering_id != self._offering_id:
            return
        if row.state == RegistrationState.ENROLLED.value:
            raise AlreadyEnrolledError()
        raise AlreadyWaitlistedError()

    def _now(self) -> datetime:
        return self._clock.now()


def _to_record(row: RegistrationRow) -> RegistrationRecord:
    return RegistrationRecord(
        learner_id=row.learner_id,
        state=RegistrationState(row.state),
        created_at=_utc(row.created_at),
        updated_at=_utc(row.updated_at),
        eligible=row.eligible,
        waitlist_sequence=row.waitlist_sequence,
    )


def _utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _validate_page(offset: int, limit: int) -> None:
    if not isinstance(offset, int) or isinstance(offset, bool) or offset < 0:
        raise ValidationError("offset must be a non-negative integer.")
    if (
        not isinstance(limit, int)
        or isinstance(limit, bool)
        or limit < 1
        or limit > 100
    ):
        raise ValidationError("limit must be between 1 and 100.")
