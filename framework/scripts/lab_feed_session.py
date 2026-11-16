"""Exercise a fictional feed and count gestures entirely in memory."""
import json
from dataclasses import dataclass, field
from time import perf_counter


@dataclass
class LabFeed:
    plate: str
    app_ready: bool
    vision_response: str
    vision_calls: int = 0
    gestures: list = field(default_factory=list)

    def inspect(self):
        self.vision_calls += 1
        return self.vision_response

    def scroll(self):
        if self.gestures:
            raise AssertionError('Duplicate gesture')
        self.gestures.append('scroll')


def run_lab(feeds):
    """Run separate ten-plate batches using only fictional feed receivers."""
    ids = [feed.plate for feed in feeds]
    if not ids or len(ids) % 10 or len(set(ids)) != len(ids):
        raise ValueError('Provide distinct fictional plates in batches of ten')
    batches = []
    for offset in range(0, len(feeds), 10):
        rows = []
        for feed in feeds[offset:offset + 10]:
            start = perf_counter()
            verdict = feed.inspect() if feed.app_ready else 'OMITIDO'
            if verdict == 'PASS':
                feed.scroll()
            rows.append(dict(plate=feed.plate, app_ready=feed.app_ready, vision=verdict,
                             scrolls=len(feed.gestures), vision_calls=feed.vision_calls,
                             duration_ms=round((perf_counter()-start)*1000, 3), cost_usd=0))
        passed = sum(row['scrolls'] for row in rows)
        batches.append(dict(passed=passed, stopped=passed < 8, rows=rows))
        if passed < 8:
            break
    return dict(synthetic=True, planned=len(feeds), batches=batches)


if __name__ == '__main__':
    feeds = [LabFeed(f'lab-{i:02}', i != 9, 'BLOQUEO' if i in (7, 8) else 'PASS')
             for i in range(30)]
    print(json.dumps(run_lab(feeds), indent=2))
