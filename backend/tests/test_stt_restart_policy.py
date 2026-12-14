"""Mirror web backendStt shouldRestartRecorderAfterSegment (single-utterance mic UX)."""


def should_restart(had_speech: bool, stopped: bool, single_utterance: bool) -> bool:
    if stopped:
        return False
    if had_speech and single_utterance:
        return False
    return True


def test_no_restart_after_user_spoke():
    assert should_restart(True, False, True) is False


def test_restart_idle_segment():
    assert should_restart(False, False, True) is True


def test_stopped_session_never_restarts():
    assert should_restart(True, True, True) is False