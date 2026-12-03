#!/usr/bin/env python3
"""workflow-kit: PreToolUse (Edit|Write|NotebookEdit|Bash).

Bloqueia, em repositório na main/master ou com HEAD destacado:
- Edit/Write/NotebookEdit no arquivo;
- Bash com `git commit`/`git push`, ou com escrita em arquivo (`sed -i`, `perl -i`, `tee`, `>`/`>>`).

O diretório de cada trecho do comando é seguido em ordem (`cd X`, `git -C X`). Se não for possível resolvê-lo
(variável, substituição de comando, pushd), o trecho que faz commit, push ou escrita é bloqueado.
Arquivo fora de qualquer repositório Git (memória, scratchpad) é liberado de propósito.
Limite conhecido: escrita por um programa arbitrário (python -c, um script) não é detectada.
"""
from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import sys

SEGMENT_SPLIT = re.compile(r"\|\||&&|;|\||\n|&")
SAFE_REDIRECT = ("/dev/", "/tmp/")


def state(path: str) -> str:
    """main | detached | ok | none (fora de repositório)."""
    d = path
    while d and not os.path.isdir(d):
        d = os.path.dirname(d)
    if not d:
        return "none"
    run = lambda *a: subprocess.run(["git", "-C", d, *a], capture_output=True, text=True)
    if run("rev-parse", "--git-dir").returncode != 0:
        return "none"
    r = run("symbolic-ref", "--quiet", "--short", "HEAD")
    if r.returncode != 0:
        return "detached"
    return "main" if r.stdout.strip() in ("main", "master") else "ok"


def block(msg: str) -> None:
    print(f"Bloqueado: {msg} Crie a branch (feat/..., fix/..., chore/..., docs/...) antes "
          "(docs/AI-WORKFLOW.md, etapa 2).", file=sys.stderr)
    sys.exit(2)


def check(path: str, what: str) -> None:
    s = state(path)
    if s == "main":
        block(f"{what} em repositório na main ({path}).")
    if s == "detached":
        block(f"{what} em repositório com HEAD destacado ({path}).")


def resolve(base: str, target: str) -> str | None:
    if re.search(r"[$`]|\$\(", target):
        return None
    target = os.path.expanduser(target)
    return os.path.normpath(target if os.path.isabs(target) else os.path.join(base, target))


def git_subcommand(tokens: list[str]) -> tuple[str | None, list[str]]:
    """Para `git [opções globais] sub ...`, devolve (sub, alvos de -C)."""
    targets, i = [], 1
    while i < len(tokens):
        t = tokens[i]
        if t == "-C" and i + 1 < len(tokens):
            targets.append(tokens[i + 1]); i += 2; continue
        if t in ("-c", "--git-dir", "--work-tree", "--namespace") and i + 1 < len(tokens):
            i += 2; continue
        if t.startswith("-"):
            i += 1; continue
        return t, targets
    return None, targets


def writes_file(tokens: list[str], raw: str) -> list[str]:
    """Arquivos que o trecho escreve (aproximação)."""
    out = []
    if tokens and tokens[0] in ("sed", "perl") and any(t.startswith("-i") or t == "-pi" for t in tokens[1:]):
        out += [t for t in tokens[1:] if not t.startswith("-")][1:]  # depois do script
    if tokens and tokens[0] == "tee":
        out += [t for t in tokens[1:] if not t.startswith("-")]
    for m in re.finditer(r"(?<![0-9&])>>?\s*([^\s;&|]+)", raw):
        out.append(m.group(1))
    for m in re.finditer(r"\b1>>?\s*([^\s;&|]+)", raw):
        out.append(m.group(1))
    return [f for f in out if not f.startswith(SAFE_REDIRECT) and not f.startswith("&")]


def guard_bash(cmd: str, cwd: str) -> None:
    cur: str | None = cwd
    for raw in SEGMENT_SPLIT.split(cmd):
        raw = raw.strip().lstrip("(").rstrip(")").strip()
        if not raw:
            continue
        try:
            tokens = shlex.split(raw, comments=False)
        except ValueError:
            tokens = raw.split()
        while tokens and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*=.*", tokens[0]):
            tokens = tokens[1:]  # VAR=valor comando
        if not tokens:
            continue
        if tokens[0] in ("cd", "pushd"):
            if tokens[0] == "pushd" or len(tokens) < 2:
                cur = None if tokens[0] == "pushd" else os.path.expanduser("~")
            else:
                cur = resolve(cur, tokens[1]) if cur else None
            continue
        if tokens[0] == "git":
            sub, targets = git_subcommand(tokens)
            if sub in ("commit", "push"):
                d = cur
                for t in targets:
                    d = resolve(d, t) if d else None
                if d is None:
                    block(f"`git {sub}` num diretório que o hook não consegue determinar.")
                check(d, f"git {sub}")
            continue
        files = writes_file(tokens, raw)
        if files:
            if cur is None:
                block("escrita em arquivo num diretório que o hook não consegue determinar.")
            for f in files:
                p = resolve(cur, f)
                if p is None:
                    block(f"escrita em `{f}`, caminho que o hook não consegue determinar.")
                check(p, f"escrita em {f}")


def main() -> None:
    data = json.load(sys.stdin)
    tool = data.get("tool_name", "")
    ti = data.get("tool_input") or {}
    if tool == "Bash":
        guard_bash(ti.get("command", ""), data.get("cwd") or os.getcwd())
        return
    f = ti.get("file_path") or ti.get("notebook_path")
    if f:
        check(f, "edição")


if __name__ == "__main__":
    main()
