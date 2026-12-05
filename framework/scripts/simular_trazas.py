"""Generate exactly ten explicitly synthetic audit events, without ADB/API."""
import argparse
from pathlib import Path
from operator_traces import simulate_ten

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--directorio', type=Path)
    args = parser.parse_args()
    print(simulate_ten(args.directorio))
