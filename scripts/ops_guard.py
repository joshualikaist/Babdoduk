"""Offline checks on a Git tree. Never execute code from the candidate tree."""
from pathlib import PurePosixPath
import re
import subprocess
import sys


def git(*args):
    return subprocess.check_output(["git", *args])


def verify(tree, production=False):
    if not re.fullmatch("[0-9a-f]{40,64}|HEAD", tree):
        raise ValueError("invalid tree")
    files = git("ls-tree", "-rz", "--name-only", tree).decode().split("\0")
    if production and {"panel.html", "monthly.html"} & set(files):
        raise ValueError("lab-only page in production")
    for name in files:
        path = PurePosixPath(name)
        if (path.name == ".env" or path.name.startswith(".env.") and path.name != ".env.example"
                or path.suffix.lower() in (".pem", ".p12", ".pfx", ".key")):
            raise ValueError("private configuration file in tree")
    sql = "\n".join(git("show", tree + ":" + f).decode() for f in files
                    if f.startswith("supabase/migrations/") and f.endswith(".sql"))
    check_sql(sql)
    for name in ("index.html", "ggongbab.html", "data/ggongbab/latest.json"):
        body = git("show", tree + ":" + name)
        if re.search(rb'(?i)sb_secret_|SUPABASE_SERVICE_ROLE_KEY|OPENAI_API_KEY|"raw_html"\s*:|"raw_body"\s*:', body):
            raise ValueError("private configuration or raw fields in public output")


def check_sql(sql):
    sql = re.sub(r"--[^\n]*|/\*.*?\*/", "", sql.lower(), flags=re.S)
    sql = " ".join(sql.replace('"', '').split())
    tables = set(re.findall(r"create table (?:if not exists )?(?:public\.)?(\w+)\s*\(", sql))
    protected = set(re.findall(r"alter table (?:if exists )?(?:only )?(?:public\.)?(\w+) enable row level security", sql))
    if not tables or tables - protected or "disable row level security" in sql:
        raise ValueError("review migration row-level security")
    if re.search(r"grant [^;]*? on (?:table )?(?:public\.)?(?:raw_items|ai_parse_runs|ggongbab_tip_secret|"
                 r"push_devices|calendar_feeds) to (?:public|anon|authenticated)\b", sql):
        raise ValueError("review private table grant")
    return tables


if __name__ == "__main__":
    if sys.argv[1:] == ["--pre-push"]:
        for line in sys.stdin:
            _, candidate, target, _ = line.split()
            if target in ("refs/heads/main", "refs/heads/lab") and candidate.strip("0"):
                verify(candidate, target == "refs/heads/main")
    else:
        for candidate in sys.argv[1:] or ["HEAD"]:
            verify(candidate)
