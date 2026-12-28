from uuid import uuid4

from apps.discipline.domain.dismissals import CardEvent, SecondCautionPolicy


def test_second_caution_and_correction_plan():
    first = CardEvent(uuid4(), 1, 2, 1)
    second = CardEvent(uuid4(), 1, 2, 2)
    policy = SecondCautionPolicy()
    assert policy.reconcile([first, second], [], set()).caution_ids == (second.id,)
    dismissal = CardEvent(uuid4(), 1, 2, 3, second.id)
    assert policy.reconcile([first, second], [dismissal], set()).caution_ids == ()
    plan = policy.reconcile([first, second], [dismissal], {first.id})
    assert plan.void_ids == (dismissal.id,)
    assert plan.caution_ids == ()
