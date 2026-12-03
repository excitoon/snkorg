"""Collect daily commit counts from a GitHub organization."""

import collections
import collections.abc
import datetime
import itertools
import json
import re
import urllib.error
import urllib.parse
import urllib.request


class GitHubError(RuntimeError):
    """GitHub could not provide the requested activity."""


def _search_page(query: str, page: int, token: str | None) -> tuple[dict, bool]:
    params = urllib.parse.urlencode({
        "q": query, "sort": "committer-date", "order": "asc", "per_page": 100, "page": page,
    })
    request = urllib.request.Request(
        f"https://api.github.com/search/commits?{params}",
        headers={
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "snkorg",
        },
    )
    if token:
        request.add_unredirected_header("Authorization", f"Bearer {token}")

    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            result = json.load(response)
            has_next = 'rel="next"' in response.headers.get("Link", "")
    except urllib.error.HTTPError as error:
        try:
            with error:
                message = json.load(error).get("message") or ""
        except (ValueError, AttributeError):
            message = ""
        if error.code == 429 or (error.code == 403 and (
            error.headers.get("X-RateLimit-Remaining") == "0" or "rate limit" in message.lower()
        )):
            hint = " Try again later." if token else " Set GITHUB_TOKEN or try again later."
            raise GitHubError(f"GitHub commit search rate limit reached.{hint}") from None
        detail = message or error.reason
        raise GitHubError(f"GitHub commit search (HTTP {error.code}): {detail}") from None
    except ValueError:
        raise GitHubError("Invalid GitHub commit search request or response.") from None
    except OSError as error:
        raise GitHubError(f"Could not read GitHub commit search: {error}") from None

    if not isinstance(result, dict) or not isinstance(result.get("items"), list):
        raise GitHubError("Unexpected GitHub commit search response.")
    if result.get("incomplete_results"):
        raise GitHubError("GitHub commit search returned incomplete results. Try again later.")
    return result, has_next


def _search_commits(
    organization: str, start: datetime.datetime, end: datetime.datetime, token: str | None
) -> collections.abc.Iterator[dict]:
    query = f"org:{organization} is:public committer-date:{start:%Y-%m-%dT%H:%M:%SZ}..{end:%Y-%m-%dT%H:%M:%SZ}"
    for page in itertools.count(1):
        result, has_next = _search_page(query, page, token)
        if page == 1:
            total = result.get("total_count")
            if not isinstance(total, int) or total < 0:
                raise GitHubError("Unexpected GitHub commit search result count.")
            if total > 1000:
                if start == end:
                    raise GitHubError(f"GitHub commit search exceeds 1,000 results at {start:%Y-%m-%dT%H:%M:%SZ}.")
                middle = start + datetime.timedelta(seconds=int((end - start).total_seconds()) // 2)
                yield from _search_commits(organization, start, middle, token)
                yield from _search_commits(organization, middle + datetime.timedelta(seconds=1), end, token)
                return
        yield from result["items"]
        if not has_next:
            return


def collect_activity(
    organization: str, start: datetime.date, end: datetime.date, token: str | None = None
) -> collections.Counter[datetime.date]:
    """Count distinct default-branch commits per UTC day, including both endpoints."""
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]*", organization):
        raise ValueError(f"Invalid GitHub organization name: {organization!r}")
    if start > end:
        raise ValueError("Start date must be on or before the end date")

    start_time = datetime.datetime.combine(start, datetime.time.min, datetime.timezone.utc)
    end_time = datetime.datetime.combine(end, datetime.time(23, 59, 59), datetime.timezone.utc)
    activity: collections.Counter[datetime.date] = collections.Counter()
    seen: set[str] = set()
    for item in _search_commits(organization, start_time, end_time, token):
        repo = item["repository"]
        sha = item["sha"]
        if repo["private"] or repo["fork"] or sha in seen:
            continue
        timestamp = item["commit"]["committer"]["date"]
        commit_time = datetime.datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
        day = commit_time.astimezone(datetime.timezone.utc).date()
        if start <= day <= end:
            seen.add(sha)
            activity[day] += 1
    return activity
