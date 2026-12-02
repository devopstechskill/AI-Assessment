from course_registration.errors import ValidationError
from course_registration.models import validate_learner_id
from tests.support.base import BaseTestCase


class TestLearnerIdValidation(BaseTestCase):
    def test_valid_learner_ids_are_accepted(self) -> None:
        validate_learner_id("Learner-01:a_b.c")
        validate_learner_id("7")
        validate_learner_id("a" * 64)

    def test_invalid_learner_ids_are_rejected(self) -> None:
        invalid_ids = ("", " leading", "trailing ", "_starts-wrong", "x" * 65, "a/b")
        for learner_id in invalid_ids:
            with self.subTest(learner_id=learner_id):
                with self.assertRaises(ValidationError):
                    validate_learner_id(learner_id)

    def test_non_string_learner_id_is_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            validate_learner_id(123)  # type: ignore[arg-type]
