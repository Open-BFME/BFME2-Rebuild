"""Read only this protected run's authenticated Actions artifacts."""

from datetime import datetime
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path, PurePosixPath
import re
import urllib.error
import urllib.parse
import urllib.request
from zipfile import ZipFile

from common import REPO, REPO_ID
from compact_matrix import run_id
from github_status import NoRedirect

ZIP_LIMIT = 24 * 1024**2
ROOT = "https://api.github.com/repos/" + REPO + "/"
STORAGE_SUFFIXES = (".blob.core.windows.net", ".actions.githubusercontent.com")


def active_run():
    return run_id(os.environ["GITHUB_RUN_ID"], os.environ["GITHUB_RUN_ATTEMPT"])


def epoch(value):
    ts = datetime.fromisoformat(value)
    if ts.tzinfo is None:
        raise ValueError("A GitHub artifact lacks an authenticated UTC timestamp.")
    return int(ts.timestamp())


def unavailable_zip(status):
    return status in (404, 409, 429) or 500 <= status < 600


class ArtifactPending(Exception):
    """GitHub lists this immutable artifact, but its ZIP is temporarily unreadable."""


class Actions:
    def __init__(self, head, *, base=None):
        self.run, self.head, self.base, self.run_head = active_run(), head, base, head
        self.token = os.environ.pop("BFME_RECOVERY_READ_TOKEN", "")
        if (os.environ.get("GITHUB_REPOSITORY") != REPO
                or os.environ.get("GITHUB_REPOSITORY_ID") != str(REPO_ID)
                or not re.fullmatch(r"[0-9a-f]{40}", head)
                or not re.fullmatch(r"[A-Za-z0-9_.-]{15,2048}", self.token)):
            raise ValueError("Recovery requires the protected repository and read-only Actions token.")
        self.api = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())

    def request(self, path):
        return urllib.request.Request(ROOT + path, headers={
            "Authorization": "Bearer " + self.token, "Accept": "application/vnd.github+json",
        })

    @staticmethod
    def bounded(response, limit):
        with response:
            value = response.read(limit + 1)
        if len(value) > limit:
            raise ValueError("A GitHub recovery response exceeded the configured size.")
        return value

    def get(self, path):
        try:
            return json.loads(self.bounded(self.api.open(self.request(path), timeout=12), 2 * 1024**2))
        except urllib.error.HTTPError as exc:
            raise ValueError(f"Expected protected GitHub recovery metadata; found HTTP {exc.code}.") from None
        except (urllib.error.URLError, TimeoutError):
            raise ValueError("Expected protected GitHub recovery metadata; found unavailable service.") from None

    def anchor(self):
        row = self.get(f"actions/runs/{self.run['id']}/attempts/{self.run['attempt']}")
        expected = {"pull_request_target": self.head, "repository_dispatch": self.base}.get(row["event"])
        if (str(row["id"]) != self.run["id"] or str(row["run_attempt"]) != self.run["attempt"]
                or expected is None or row["head_sha"] != expected
                or row["path"] != ".github/workflows/managed-pr.yml"):
            raise ValueError("Expected the protected recovery attempt and revision. Found different Actions metadata.")
        self.run_head = expected
        return epoch(row["run_started_at"])

    def download(self, artifact):
        ident, expected = artifact
        try:
            response = self.api.open(self.request(f"actions/artifacts/{ident}/zip"), timeout=12)
        except urllib.error.HTTPError as error:
            if error.code != 302:
                if unavailable_zip(error.code):
                    raise ArtifactPending(f"GitHub ZIP {ident} is unavailable (HTTP {error.code}).") from None
                raise ValueError(f"Expected a protected GitHub ZIP; found HTTP {error.code}.") from None
            location = error.headers["Location"]
            error.close()
            url = urllib.parse.urlsplit(location)
            if (url.scheme != "https" or not url.hostname or url.username or url.password
                    or url.port not in (443, None) or not url.hostname.endswith(STORAGE_SUFFIXES)):
                raise ValueError("Unexpected artifact storage origin.")
            # A signed storage URL authenticates the ZIP. Never forward the repo token.
            try:
                response = self.api.open(urllib.request.Request(location), timeout=15)
            except urllib.error.HTTPError as exc:
                if unavailable_zip(exc.code):
                    raise ArtifactPending(f"Signed ZIP {ident} is unavailable (HTTP {exc.code}).") from None
                raise ValueError(f"Expected a signed storage ZIP; found HTTP {exc.code}.") from None
            except (urllib.error.URLError, TimeoutError):
                raise ArtifactPending(f"Signed ZIP {ident} is temporarily unreachable.") from None
        except (urllib.error.URLError, TimeoutError):
            raise ArtifactPending(f"GitHub ZIP {ident} is temporarily unreachable.") from None
        data = self.bounded(response, ZIP_LIMIT)
        if sha256(data).hexdigest() != expected:
            raise ValueError("Recovery artifact ZIP differs from its GitHub digest.")
        return data

    def extract(self, artifact, allowed, limit, output, *, require_all=True):
        output = Path(output)
        with ZipFile(BytesIO(self.download(artifact))) as archive:
            seen = set()
            for item in archive.infolist():
                name, parts = item.filename, PurePosixPath(item.filename).parts
                if item.is_dir():
                    if len(parts) != 1 or not any(path.startswith(parts[0] + "/") for path in allowed):
                        raise ValueError("Unexpected directory in recovery ZIP.")
                    continue
                if name not in allowed or name in seen or item.file_size > limit:
                    raise ValueError("Unexpected or oversized recovery ZIP member.")
                if ((item.external_attr >> 16) & 0o170000) not in (0, 0o100000):
                    raise ValueError("Non-file entry in trusted recovery ZIP.")
                seen.add(name)
                to = output / name
                to.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                with archive.open(item) as src, to.open("xb") as dest:
                    data = src.read(limit + 1)
                    if len(data) > limit:
                        raise ValueError("Recovery decompression exceeded the configured limit.")
                    dest.write(data)
            if require_all and seen != allowed:
                raise ValueError("Missing trusted recovery ZIP member.")
        return seen
