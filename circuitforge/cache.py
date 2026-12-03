"""Polite, disk-backed fetching: descriptive UA, robots.txt, >=1 req/sec, never refetch."""
import hashlib, os, time, urllib.parse, urllib.request, urllib.robotparser

USER_AGENT = "reimagined-spoon/0.1 (+https://github.com/Ljrseals-dev/reimagined-spoon)"


class Cache:
    def __init__(self, root=".cache/circuitforge", fetcher=None, min_interval=1.0):
        """fetcher(url)->str overrides HTTP (tests); robots/UA apply only to real HTTP."""
        self.root, self.fetcher = root, fetcher
        self.min_interval = max(1.0, min_interval) if fetcher is None else min_interval
        self._last = None
        self._robots: dict[str, urllib.robotparser.RobotFileParser] = {}
        os.makedirs(root, exist_ok=True)

    def _path(self, url):
        return os.path.join(self.root, hashlib.sha256(url.encode()).hexdigest() + ".txt")

    def _wait(self):
        now = time.monotonic()
        if self._last is not None and now - self._last < self.min_interval:
            time.sleep(self.min_interval - (now - self._last))
        self._last = time.monotonic()

    def _allowed(self, url):
        u = urllib.parse.urlparse(url)
        base = f"{u.scheme}://{u.netloc}"
        if base not in self._robots:
            rp = urllib.robotparser.RobotFileParser(base + "/robots.txt")
            try:
                self._wait()
                req = urllib.request.Request(base + "/robots.txt", headers={"User-Agent": USER_AGENT})
                with urllib.request.urlopen(req, timeout=20) as r:
                    rp.parse(r.read().decode("utf-8", "replace").splitlines())
            except urllib.error.HTTPError as e:
                if e.code == 404: rp.parse([])
                else: rp.disallow_all = True
            except Exception:
                rp.disallow_all = True
            self._robots[base] = rp
        return self._robots[base].can_fetch(USER_AGENT, url)

    def _http(self, url):
        if not self._allowed(url):
            raise RuntimeError(f"robots.txt disallows (or could not be read for) {url}")
        self._wait()
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.read().decode("utf-8", "replace")

    def get(self, url: str, force: bool = False) -> str:
        p = self._path(url)
        if not force and os.path.exists(p):
            return open(p, encoding="utf-8").read()
        if self.fetcher is not None:
            self._wait()
            text = self.fetcher(url)
        else:
            text = self._http(url)
        with open(p, "w", encoding="utf-8") as f:
            f.write(text)
        return text
