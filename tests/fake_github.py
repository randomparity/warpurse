"""A small in-memory GitHub for the setup and remove scripts."""

import base64
import copy
import re

from scratch.setup import GhError


class FakeGitHub:
    """Answers the same calls as scratch.setup.Gh and logs every change."""

    def __init__(self, login="dave", scopes=("repo", "workflow", "delete_repo")):
        self.login = login
        self.scope_list = set(scopes)
        self.repos = {}
        self.changes = []
        self.fail_on = None  # (method, regex): the call that breaks
        self.default_branch = "main"
        self.moved = {}  # an old name and the repo it now leads to
        self.history_rule_off = False
        self._id = 0

    def scopes(self):
        return self.scope_list

    def secret(self, repo, env, name, value):
        self.changes.append(("SECRET", repo, name))
        self._maybe_fail("SECRET", name)
        self.repos[repo]["environments"][env]["secrets"][name] = value

    def _maybe_fail(self, method, path):
        if self.fail_on and method == self.fail_on[0] and re.search(self.fail_on[1], path):
            raise GhError(500, "made to fail: " + path)

    def add_repo(self, name, description, private=False):
        self.repos[name] = {
            "description": description, "private": private, "default_branch": self.default_branch,
            "files": {"README.md": b"# x\n"}, "rulesets": [], "keys": [], "environments": {},
            "actions": {"enabled": True, "allowed_actions": "all"},
            "workflow": {"default_workflow_permissions": "write", "can_approve_pull_request_reviews": False},
        }

    def _update_rule_active(self, repo):
        return any(r["enforcement"] == "active" and any(x["type"] == "update" for x in r["rules"])
                   for r in repo["rulesets"])

    def api(self, method, path, body=None):
        body = copy.deepcopy(body)
        if method != "GET":
            self.changes.append((method, path))
        self._maybe_fail(method, path)
        if path == "user":
            return {"login": self.login}
        if (method, path) == ("POST", "user/repos"):
            full = self.login + "/" + body["name"]
            self.add_repo(full, body["description"], body["private"])
            return {"full_name": full}
        m = re.fullmatch(r"repos/([^/]+/[^/]+)(?:/(.*))?", path)
        name, rest = self.moved.get(m.group(1), m.group(1)), m.group(2) or ""
        if name not in self.repos:
            raise GhError(404, "Not Found")
        repo = self.repos[name]
        if not rest:
            if method == "DELETE":
                del self.repos[name]
                return None
            return {"full_name": name, "description": repo["description"], "private": repo["private"],
                    "default_branch": repo["default_branch"]}
        return self._inside(repo, method, rest, body)

    def _inside(self, repo, method, rest, body):
        self._id += 1
        rest = rest.split("?")[0]
        if rest.startswith("contents/"):
            path = rest[len("contents/"):]
            if method == "GET":
                if path not in repo["files"]:
                    raise GhError(404, "Not Found")
                data = repo["files"][path]
                return {"sha": str(hash(data)), "content": base64.encodebytes(data).decode()}
            if self._update_rule_active(repo):
                raise GhError(409, "Repository rule violations found")
            if path in repo["files"] and body.get("sha") != str(hash(repo["files"][path])):
                raise GhError(409, "sha does not match")
            repo["files"][path] = base64.b64decode(body["content"])
            return {}
        if rest.startswith("branches/") and rest.endswith("/rename"):
            repo["default_branch"] = body["new_name"]
            return {}
        if method in ("POST", "PUT") and rest.startswith("rulesets"):
            if body["enforcement"] != "active" and any(r["type"] != "update" for r in body["rules"]):
                self.history_rule_off = True
        if rest == "rulesets":
            if method == "GET":  # the list leaves out the details, as GitHub's does
                return [{k: r[k] for k in ("id", "name", "enforcement")} for r in repo["rulesets"]]
            repo["rulesets"].append(dict(body, id=self._id))
            return {}
        if rest.startswith("rulesets/"):
            old = next(r for r in repo["rulesets"] if r["id"] == int(rest.split("/")[1]))
            if method == "PUT":
                old.update(body)
            return copy.deepcopy(old)
        if rest == "keys":
            if method == "GET":
                return copy.deepcopy(repo["keys"])
            repo["keys"].append(dict(body, id=self._id))
            return {}
        if rest.startswith("keys/"):
            repo["keys"] = [k for k in repo["keys"] if k["id"] != int(rest.split("/")[1])]
            return None
        if rest == "actions/permissions":
            repo["actions"].update(body or {})
            return dict(repo["actions"])
        if rest == "actions/permissions/workflow":
            repo["workflow"].update(body or {})
            return dict(repo["workflow"])
        m = re.fullmatch(r"environments/([^/]+)(?:/(.*))?", rest)
        env = m.group(1)
        if not m.group(2):
            if method == "PUT":
                entry = repo["environments"].setdefault(env, {"policies": [], "secrets": {}})
                entry["deployment_branch_policy"] = body["deployment_branch_policy"]
            if env not in repo["environments"]:
                raise GhError(404, "Not Found")
            return {"deployment_branch_policy": repo["environments"][env]["deployment_branch_policy"]}
        entry = repo["environments"][env]
        if m.group(2) == "deployment-branch-policies":
            if method == "POST":
                entry["policies"].append({"id": self._id, "name": body["name"]})
            return {"branch_policies": copy.deepcopy(entry["policies"])}
        if m.group(2).startswith("deployment-branch-policies/"):
            entry["policies"] = [p for p in entry["policies"] if p["id"] != int(m.group(2).split("/")[1])]
            return None
        if m.group(2) == "secrets":
            return {"secrets": [{"name": n} for n in sorted(entry["secrets"])]}
        raise AssertionError("the fake doesn't know " + method + " " + rest)
