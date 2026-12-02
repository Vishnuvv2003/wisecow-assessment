"""Check an HTTP(S) endpoint and return an exit code suitable for automation."""
import argparse
import ssl
import sys
from time import monotonic
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, HTTPSHandler, build_opener


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, message, headers, new_url):
        return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url")
    parser.add_argument("--timeout", type=float, default=5)
    parser.add_argument("--ca-file", help="PEM certificate or CA to trust for HTTPS")
    args = parser.parse_args()
    try:
        url = urlsplit(args.url)
    except ValueError as error:
        parser.error(str(error))
    if url.scheme not in {"http", "https"} or not url.hostname:
        parser.error("URL must begin with http:// or https:// and include a hostname")
    if not 0 < args.timeout < float("inf"):
        parser.error("timeout must be a positive, finite number")

    start = monotonic()
    try:
        context = ssl.create_default_context(cafile=args.ca_file)
        opener = build_opener(NoRedirect(), HTTPSHandler(context=context))
        with opener.open(args.url, timeout=args.timeout) as response:
            status = response.status
    except HTTPError as error:
        status = error.code
        error.close()
    except (URLError, OSError, ValueError) as error:
        print(f"DOWN {args.url} ({error})")
        return 1

    elapsed = (monotonic() - start) * 1000
    healthy = 200 <= status < 300
    print(f"{'UP' if healthy else 'DOWN'} {args.url} HTTP {status} ({elapsed:.0f} ms)")
    return 0 if healthy else 1


if __name__ == "__main__":
    sys.exit(main())
