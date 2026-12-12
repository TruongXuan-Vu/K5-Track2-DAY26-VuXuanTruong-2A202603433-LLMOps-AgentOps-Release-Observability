"""Bonus B1 — test riêng cho StickyRouter.

Mục tiêu: bắt được lỗi "bốc thăm lại ở mỗi lượt". Nếu `assign` đánh giá lại theo
`canary_percent` hiện tại thay vì trả lại assignment cũ, các test dưới đây fail.
"""

from lab.canary import StickyRouter


def test_assignment_is_sticky_when_percent_increases():
    """Session đã gán ở 0% phải ở lại stable dù sau đó tăng lên 100%."""
    router = StickyRouter()
    router.set_percent(0)
    assert router.assign("sess-A") == "stable"

    router.set_percent(100)
    # Nếu assign bốc thăm lại, bucket < 100 nên sẽ trả "canary" -> test fail.
    assert router.assign("sess-A") == "stable"


def test_assignment_is_sticky_across_repeated_calls():
    """Gọi nhiều lượt trong cùng session luôn trả cùng một cohort."""
    router = StickyRouter()
    router.set_percent(50)
    first = router.assign("sess-B")
    assert all(router.assign("sess-B") == first for _ in range(20))


def test_new_session_follows_current_percent():
    """Session mới thì theo tỉ lệ hiện tại; 100% -> canary, 0% -> stable."""
    router = StickyRouter()
    router.set_percent(100)
    assert router.assign("sess-new-1") == "canary"
    router.set_percent(0)
    assert router.assign("sess-new-2") == "stable"


def test_abort_drains_canary_sessions_and_freezes_percent():
    """abort trả danh sách canary đã sort, đưa tỉ lệ về 0, session mới đi stable."""
    router = StickyRouter()
    router.set_percent(100)
    for sid in ("sess-3", "sess-1", "sess-2"):
        assert router.assign(sid) == "canary"

    drained = router.abort()
    assert drained == ["sess-1", "sess-2", "sess-3"]
    assert router.canary_percent == 0
    assert router.aborted is True

    # Session mới sau abort luôn stable.
    assert router.assign("sess-after-abort") == "stable"
    # Session đang mở giữ nguyên cohort cũ để drain có kiểm soát.
    assert router.assign("sess-1") == "canary"
