from uuid import uuid4

import pytest

from apps.discipline.domain.dismissals import CardEvent


def test_second_caution_and_correction_plan(dismissal_policy, card_pair):
    first, second = card_pair
    assert dismissal_policy.reconcile([first, second], [], set()).caution_ids == (second.id,)
    dismissal = CardEvent(uuid4(), 1, 2, 3, second.id)
    assert dismissal_policy.reconcile([first, second], [dismissal], set()).caution_ids == ()
    plan = dismissal_policy.reconcile([first, second], [dismissal], {first.id})
    assert plan.void_ids == (dismissal.id,)
    assert plan.caution_ids == ()


@pytest.mark.parametrize("void_index", [0, 1])
def test_voided_caution_does_not_count(dismissal_policy, card_pair, void_index):
    assert (
        dismissal_policy.reconcile(list(card_pair), [], {card_pair[void_index].id}).caution_ids
        == ()
    )


def test_cautions_of_distinct_players_do_not_trigger_dismissal(dismissal_policy, card_pair):
    first, _ = card_pair
    other = CardEvent(uuid4(), 1, 3, 2)
    assert dismissal_policy.reconcile([first, other], [], set()).caution_ids == ()
