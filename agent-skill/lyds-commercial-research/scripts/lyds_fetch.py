"""Explicit public sources only. Controls apply to this process, not other tools."""
import argparse
import json
import time
import urllib.error
import urllib.parse
import urllib.request


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def request(url):
    opener = urllib.request.build_opener(NoRedirect)
    try:
        with opener.open(urllib.request.Request(url, headers={'User-Agent': 'LYDS research/1.0'}), timeout=15) as response:
            return response.status, dict(response.headers), response.read(1048577)
    except urllib.error.HTTPError as exc:
        return exc.code, dict(exc.headers), b''


class Fetcher:
    def __init__(self, transport=request, clock=time.monotonic, sleep=time.sleep, interval=1, ttl=300, attempts=2):
        self.transport, self.clock, self.sleep = transport, clock, sleep
        self.interval, self.ttl, self.attempts = interval, ttl, attempts
        self.cache, self.next_at, self.blocked = {}, {}, set()

    def fetch(self, urls):
        log = []
        for url in urls:
            parsed = urllib.parse.urlsplit(url)
            if parsed.scheme not in ('http', 'https') or not parsed.hostname or parsed.username or parsed.password:
                raise ValueError('URL pública HTTP(S) inválida')
            origin = (parsed.scheme.lower(), parsed.hostname.lower(), parsed.port or (443 if parsed.scheme == 'https' else 80))
            if origin in self.blocked:
                log.append({'url': url, 'action': 'blocked_origin'}); continue
            cached = self.cache.get(url)
            if cached and self.clock() - cached[0] < self.ttl:
                log.append({'url': url, 'action': 'cache'}); return {'url': url, 'body': cached[1], 'log': log}
            for attempt in range(self.attempts):
                self.sleep(max(0, self.next_at.get(origin, 0) - self.clock()))
                self.next_at[origin] = self.clock() + self.interval
                try:
                    status, headers, body = self.transport(url)
                except (OSError, urllib.error.URLError):
                    status, headers, body = 503, {}, b''
                log.append({'url': url, 'status': status})
                if status == 200:
                    if len(body) > 1048576: raise ValueError('Resposta excede 1 MiB')
                    value = body.decode('utf-8', errors='replace')
                    self.cache[url] = (self.clock(), value)
                    return {'url': url, 'body': value, 'log': log}
                if status in (403, 999): self.blocked.add(origin); break
                if status not in (429, 500, 502, 503, 504): break
                retry = headers.get('Retry-After', headers.get('retry-after', ''))
                delay = max(60 if status == 429 else 1, float(retry) if retry.isdigit() else 0, 2 ** attempt)
                if delay > 60:
                    self.blocked.add(origin)
                    log.append({'url': url, 'action': 'deferred_origin'})
                    break
                self.next_at[origin] = max(self.next_at[origin], self.clock() + delay)
        return {'url': None, 'body': None, 'log': log}


def main():
    parser = argparse.ArgumentParser(description='Consulta URLs públicas explicitamente fornecidas; sem redirecionamentos automáticos.')
    parser.add_argument('urls', nargs='+')
    args = parser.parse_args()
    try:
        result = Fetcher().fetch(args.urls)
    except (ValueError, OSError) as exc:
        print(json.dumps({'error': str(exc)}, ensure_ascii=False))
        return 2
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result['url'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
