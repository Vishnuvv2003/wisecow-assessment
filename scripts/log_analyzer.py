"""Summarize 404s, popular paths and client IPs in common or combined access logs."""
import argparse
import re
import sys
from collections import Counter
from pathlib import Path

ACCESS_LINE = re.compile(
    r'^\s*(?P<client>\S+) \S+ \S+ \[[^\]]+\] '
    r'"(?P<request>[^"]*)" (?P<status>\d{3}) (?:\d+|-)(?:\s|$)'
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path)
    parser.add_argument("--top", type=int, default=5)
    args = parser.parse_args()
    if args.top <= 0:
        parser.error("--top must be greater than zero")

    clients = Counter()
    pages = Counter()
    statuses = Counter()
    skipped = 0
    try:
        with args.log.open(encoding="utf-8", errors="replace") as log:
            for line in log:
                match = ACCESS_LINE.match(line)
                if not match:
                    skipped += 1
                    continue
                clients[match["client"]] += 1
                statuses[match["status"]] += 1
                request = match["request"].split()
                if len(request) >= 2:
                    path = request[1].partition("?")[0]
                    pages[path] += 1
    except OSError as error:
        print(f"Could not read log: {error}", file=sys.stderr)
        return 1

    print(f"Requests: {sum(statuses.values())}")
    print(f"404 responses: {statuses['404']}")
    print(f"Skipped lines: {skipped}")
    for title, counts in (("Top paths", pages), ("Top client IPs", clients)):
        print(title)
        for value, count in sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:args.top]:
            print(f"  {count:>5}  {value}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
