"""Long jobs and honest time left (jobs.py; 11 Dec 2026, Black Marsh's Generate LOD). Imported by tests/run.py."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))


def test_time_left_is_measured():
    """Time left comes from how fast this part goes, only once it has run a while; a new part (another total or kind
    of step) starts its own measure; an ended job is gone."""
    import jobs
    clock = [1000.0]
    real = jobs.time.time
    jobs.time.time = lambda: clock[0]
    try:
        jobs.start('t', 'A test job')
        jobs.step('t', 0, 100, 'object tiles')
        clock[0] += 5
        jobs.step('t', 2, 100, 'object tiles')
        assert jobs.running()[0]['left'] is None                 # (too soon to say)
        clock[0] += 15
        jobs.step('t', 20, 100, 'object tiles')                 # (20 in 20 s: 80 left = 80 s)
        j = jobs.running()[0]
        assert j['left'] == 80 and 'this part' in j['left_said'], j
        jobs.step('t', 0, 1000, 'land tiles')                   # (a new part: measured afresh)
        assert jobs.running()[0]['left'] is None
        clock[0] += 60
        jobs.step('t', 10, 1000, 'land tiles')                  # (10 a minute: 990 left = 99 min)
        assert jobs.running()[0]['left'] == 5940 and jobs.running()[0]['left_said'].startswith('about 1.6 h'), jobs.running()
        jobs.end('t')
        assert jobs.running() == []
    finally:
        jobs.time.time = real
        jobs.JOBS.clear()


if __name__ == '__main__':
    test_time_left_is_measured()
    print('ok')
