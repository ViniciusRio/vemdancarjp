#!/usr/bin/env python3
"""workflow-kit: PreToolUse (Edit|Write|NotebookEdit|Bash).

Bloqueia, em repositório na main/master ou com HEAD destacado:
- Edit/Write/NotebookEdit no arquivo;
- Bash com git commit/push/merge/rebase/cherry-pick/am/revert, ou com escrita em arquivo
  (`sed -i`, `perl -i`, `tee`, redirecionamento `>`, `>>`, `&>`, `N>`), em qualquer comando.

Barreira de melhor esforço contra erro acidental, não contra quem tenta contorná-la: comando aninhado
($(...), crase, eval, sh -c, xargs, find -exec) com operação coberta é bloqueado se qualquer caminho citado
no texto estiver na main; o interior não é interpretado. A garantia final é o ruleset e o merge humano.

O comando é tokenizado respeitando aspas. Depois de um `cd`, o diretório só muda com certeza se o próximo
operador for `&&` e o destino existir; nos demais casos, valem o anterior e o novo. `git -C`, `--git-dir` e
`--work-tree` são resolvidos. Se algo não puder ser determinado (variável, glob, substituição de comando,
pushd, GIT_DIR), o trecho que faz commit, push ou escrita é bloqueado.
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

SEPARATORS = {";", "&&", "||", "|", "&", "|&", "\n"}
REDIRECTS = {">", ">>", ">|", "&>", "&>>"}
SAFE_REDIRECT = ("/dev/",)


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
          "(docs/AI-WORKFLOW.md, etapa 2). Se o destino for outra worktree, use `git -C <caminho>`.",
          file=sys.stderr)
    sys.exit(2)


def check(path: str, what: str) -> None:
    s = state(path)
    if s == "main":
        block(f"{what} em repositório na main ({path}).")
    if s == "detached":
        block(f"{what} em repositório com HEAD destacado ({path}).")


def resolve(base: str, target: str) -> str | None:
    if re.search(r"[$`*?]", target):
        return None
    target = os.path.expanduser(target)
    return os.path.normpath(target if os.path.isabs(target) else os.path.join(base, target))


def tokenize(cmd: str) -> list[str]:
    """Tokens respeitando aspas; operadores e redirecionamentos viram tokens próprios."""
    lex = shlex.shlex(cmd.replace("\n", " ; "), posix=True, punctuation_chars=";&|<>()")
    lex.whitespace_split = True
    lex.commenters = ""
    return list(lex)


def segments(tokens: list[str]):
    """Gera (operador anterior, tokens do trecho, alvos de redirecionamento de escrita)."""
    op, cur, outs, i = None, [], [], 0
    while i < len(tokens):
        t = tokens[i]
        if t in SEPARATORS:
            yield op, cur, outs
            op, cur, outs = t, [], []
        elif t in ("(", ")"):
            yield op, cur, outs
            yield t, [], []
            op, cur, outs = None, [], []
        elif t in REDIRECTS or (t.endswith(">") and t.rstrip(">").isdigit()):
            if i + 1 < len(tokens):
                outs.append(tokens[i + 1]); i += 1
        elif t == ">&" and i + 1 < len(tokens):
            nxt = tokens[i + 1]; i += 1
            if not nxt.isdigit() and nxt != "-":
                outs.append(nxt)
        elif t in ("<", "<<", "<<<") and i + 1 < len(tokens):
            i += 1
        elif t.isdigit() and i + 1 < len(tokens) and tokens[i + 1] in (">", ">>", ">&", ">|"):
            pass  # descritor antes do redirecionamento (2>, 1>>)
        else:
            cur.append(t)
        i += 1
    yield op, cur, outs


WT: list[str] = []


def git_targets(tokens: list[str], dirs: set[str | None]) -> tuple[str | None, set[str | None]]:
    """Para `git [opções globais] sub`, devolve (sub, diretórios efetivos). Work trees ficam em WT."""
    WT.clear()
    i = 1
    while i < len(tokens):
        t = tokens[i]
        val = None
        if t in ("-C", "--git-dir") and i + 1 < len(tokens):
            val, i = tokens[i + 1], i + 2
        elif t.startswith("-C") and len(t) > 2:
            val, i = t[2:], i + 1
        elif t.startswith("--git-dir="):
            val, i = t.split("=", 1)[1], i + 1
        elif t == "--work-tree" and i + 1 < len(tokens):
            WT.append(tokens[i + 1]); i += 2; continue  # a branch vem do git dir; a work tree vale p/ merge etc.
        elif t.startswith("--work-tree="):
            WT.append(t.split("=", 1)[1]); i += 1; continue
        elif t in ("-c", "--namespace", "--exec-path") and i + 1 < len(tokens):
            i += 2; continue
        elif t.startswith("-"):
            i += 1; continue
        else:
            return t, dirs
        if val is not None:
            if t.startswith("--git-dir"):
                val = val[:-5] if val.rstrip("/").endswith("/.git") else os.path.join(val, "..")
            dirs = {resolve(d, val) if d else None for d in dirs}
    return None, dirs


def in_place(t: str) -> bool:
    """`-i`, `-i.bak`, `-Ei`, `-pi`, `-ni`, `--in-place[=SUF]`."""
    if t.startswith("--in-place"):
        return True
    return t.startswith("-") and not t.startswith("--") and "i" in t[1:]


def sed_files(tokens: list[str]) -> list[str]:
    """Para `sed -i`/`perl -i`: todo operando que não é opção (nem argumento de -e/-f) pode ser arquivo."""
    out, i = [], 1
    while i < len(tokens):
        t = tokens[i]
        if t in ("-e", "-f", "--expression", "--file", "-E" if tokens[0] == "perl" else "\0"):
            i += 2; continue
        if not t.startswith("-"):
            out.append(t)
        i += 1
    return out


COVERED = re.compile(r"\bgit\b.*\b(commit|push|merge|rebase|cherry-pick|am|revert|pull|reset|checkout|switch|restore|stash)\b"
                     r"|\b(sed|perl)\b.*\s(-[A-Za-z0-9.]*i|--in-place)|\btee\b|[^0-9&]>|^>", re.S)
NESTED = re.compile(r"\$\(|`|<\(|>\(|\beval\b|\b(ba|z|da|k)?sh\s+(-\w+\s+)*-\w*c\b|\bxargs\b|\bfind\b.*-exec"
                    r"|\bsource\b|\bparallel\b", re.S)
WRAPPERS = {"command", "builtin", "exec", "nohup", "time", "sudo", "env", "timeout", "nice", "stdbuf"}
PATHLIKE = re.compile(r"""(?:^|(?<=[\s'"=(:]))(~?/[^\s'"`;&|()<>]+|\.\.?(?:/[^\s'"`;&|()<>]*)?)""")
WORKTREE_OPS = {"merge", "rebase", "cherry-pick", "revert", "am", "pull", "reset", "checkout", "switch", "restore", "stash"}


def possible_dirs(tokens: list[str], cwd: str, cmd: str = "") -> set[str | None]:
    """O diretório inicial, todo destino de cd ou git -C/--git-dir e todo caminho citado no texto do comando
    (inclusive dentro de aspas, $(...) e sh -c)."""
    out: set[str | None] = {cwd}
    for m in PATHLIKE.finditer(cmd):
        out.add(resolve(cwd, m.group(1)))
    for i, t in enumerate(tokens):
        nxt = tokens[i + 1] if i + 1 < len(tokens) else None
        if t in ("cd", "-C", "--git-dir") and nxt:
            out.add(resolve(cwd, nxt))
        elif t.startswith("-C") and len(t) > 2:
            out.add(resolve(cwd, t[2:]))
        elif t.startswith("--git-dir="):
            out.add(resolve(cwd, t.split("=", 1)[1]))
    return out


def guard_bash(cmd: str, cwd: str) -> None:
    cmd = cmd.replace("\\\n", "")  # continuação de linha
    try:
        tokens = tokenize(cmd)
    except ValueError:
        if re.search(r"\bgit\b.*\b(commit|push)\b|\bsed\b.*-i|\btee\b|>", cmd):
            block("comando que o hook não consegue analisar (aspas desbalanceadas).")
        return
    dirs: set[str | None] = {cwd}
    if NESTED.search(cmd) and COVERED.search(cmd):
        # comando aninhado (substituição, eval, sh -c, xargs, find -exec): não seguimos o interior;
        # basta haver operação coberta e algum diretório possível fora de branch de trabalho
        for d in possible_dirs(tokens, cwd, cmd):
            if d is None:
                block("operação coberta dentro de comando aninhado, num diretório que o hook não consegue determinar.")
            check(d, "operação coberta dentro de comando aninhado ($(...), eval, sh -c, xargs)")
    stack: list[set[str | None]] = []
    pending_cd: tuple[set, set] | None = None
    for op, toks, outs in segments(tokens):
        if op == "(":
            stack.append(set(dirs)); continue
        if op == ")":
            dirs = stack.pop() if stack else dirs
            pending_cd = None
            continue
        if pending_cd is not None:
            prev, new = pending_cd
            ok = op == "&&" and all(d and os.path.isdir(d) for d in new)
            dirs = new if ok else prev | new
            pending_cd = None
        env = {}
        while toks and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*=.*", toks[0]):
            k, v = toks[0].split("=", 1); env[k] = v; toks = toks[1:]
        while toks and toks[0] in WRAPPERS:
            w = toks.pop(0)
            if w == "timeout" and toks and re.fullmatch(r"[0-9.]+[smhd]?", toks[0]):
                toks.pop(0)
            while w in ("env", "sudo", "nice", "stdbuf") and toks and (toks[0].startswith("-") or "=" in toks[0]):
                k = toks.pop(0)
                if "=" in k and k.split("=", 1)[0] in ("GIT_DIR", "GIT_WORK_TREE"):
                    env[k.split("=", 1)[0]] = k.split("=", 1)[1]
        name = toks[0] if toks else ""
        for f in outs:
            if f.startswith(SAFE_REDIRECT):
                continue
            for d in dirs:
                p = resolve(d, f) if d else None
                if p is None:
                    block(f"escrita em {f}: o hook não consegue determinar o caminho.")
                check(p, f"escrita em {f}")
        if name in ("cd", "pushd", "popd"):
            if name == "cd" and len(toks) >= 2:
                new = {resolve(d, toks[1]) if d else None for d in dirs}
            elif name == "cd":
                new = {os.path.expanduser("~")}
            else:
                new = {None}
            pending_cd = (dirs, new)
            continue
        targets: list[tuple[str | None, str]] = []
        if name == "git":
            sub, gdirs = git_targets(toks, dirs)
            if "GIT_DIR" in env or "GIT_WORK_TREE" in env:
                gdirs = {None}
            if sub in {"commit", "push"} | WORKTREE_OPS:
                targets += [(d, f"git {sub}") for d in gdirs]
            if sub in WORKTREE_OPS:
                targets += [(resolve(d, w) if d else None, f"git {sub} na work tree {w}") for w in WT for d in dirs]
        elif name in ("sed", "perl") and any(in_place(t) for t in toks[1:]):
            targets += [(resolve(d, f) if d else None, f"{name} -i em {f}") for f in sed_files(toks) for d in dirs]
        elif name == "tee":
            targets += [(resolve(d, f) if d else None, f"tee em {f}") for f in toks[1:] if not f.startswith("-") for d in dirs]
        for path, what in targets:
            if path is None:
                block(f"{what}: o hook não consegue determinar o diretório ou o caminho.")
            check(path, what)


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
    try:
        main()
    except SystemExit:
        raise
    except Exception as exc:  # erro do próprio hook: falha fechada (bloqueia e diz onde corrigir)
        print(f"guard-main-branch.py falhou ({type(exc).__name__}: {exc}); operação bloqueada por segurança. "
              "Corrija o hook em ai-docs/workflow-kit e rode sync.py.", file=sys.stderr)
        sys.exit(2)
