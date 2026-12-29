from ytlogin.watchdog import Watchdog


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t

    def advance(self, minutes):
        self.t += minutes * 60


def make():
    c = Clock()
    return c, Watchdog(clock=c)


def test_waits_quietly_at_first():
    _, w = make()
    assert w.status().level == "waiting"


def test_complains_if_chrome_never_reports():
    c, w = make()
    c.advance(21)
    s = w.status()
    assert s.level == "quiet" and s.needs_attention


def test_ok_after_a_signed_in_post():
    c, w = make()
    c.advance(1)
    w.got_post(True)
    c.advance(5)
    s = w.status()
    assert s.level == "ok" and "5 min ago" in s.message and not s.needs_attention


def test_goes_quiet_after_two_missed_heartbeats():
    c, w = make()
    w.got_post(True)
    c.advance(19)
    assert w.status().level == "ok"
    c.advance(2)
    s = w.status()
    assert s.level == "quiet" and "21 min" in s.message


def test_signed_out_is_reported_even_though_chrome_is_talking():
    c, w = make()
    w.got_post(True)
    c.advance(3)
    w.got_post(False)
    s = w.status()
    assert s.level == "signed_out" and s.needs_attention


def test_recovers_when_signed_in_again():
    c, w = make()
    w.got_post(False)
    assert w.status().level == "signed_out"
    c.advance(2)
    w.got_post(True)
    assert w.status().level == "ok"


def test_long_silence_is_shown_in_hours():
    c, w = make()
    w.got_post(True)
    c.advance(17 * 60)
    assert "17 h" in w.status().message
