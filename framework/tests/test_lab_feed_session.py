from scripts.lab_feed_session import LabFeed, run_lab


def fixture():
    return [LabFeed(f'lab-{i:02}', True, 'PASS') for i in range(30)]


def test_t1_pass_sends_one_scroll():
    feeds = fixture()
    report = run_lab(feeds)
    assert len(report['batches']) == 3
    assert all(feed.gestures == ['scroll'] for feed in feeds)


def test_t2_block_sends_no_scroll():
    feeds = fixture()
    feeds[0].vision_response = 'BLOQUEO'
    run_lab(feeds)
    assert feeds[0].vision_calls == 1 and not feeds[0].gestures


def test_t3_app_failure_skips_vision_and_scroll():
    feeds = fixture()
    feeds[0].app_ready = False
    run_lab(feeds)
    assert feeds[0].vision_calls == 0 and not feeds[0].gestures


def test_t4_seven_pass_stop_later_batches():
    feeds = fixture()
    for feed in feeds[:3]:
        feed.vision_response = 'BLOQUEO'
    report = run_lab(feeds)
    assert len(report['batches']) == 1
    assert report['batches'][0]['passed'] == 7
    assert report['batches'][0]['stopped']
    assert all(not feed.vision_calls and not feed.gestures for feed in feeds[10:])
