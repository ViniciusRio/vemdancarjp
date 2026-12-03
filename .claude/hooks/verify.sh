#!/usr/bin/env bash
# Checagem rápida do hook Stop, deste repositório (o kit não sobrescreve este arquivo).
# stdin: arquivos alterados. Sai 0 (ok), 3 (nada a checar) ou outro código (falha).
# Frontend: type-check e só os testes relacionados aos arquivos alterados. Backend: só compila,
# porque os testes usam Testcontainers e ficam para o handoff e o CI.
set -o pipefail
files=$(cat)
status=3
run() { status=0; "$@" 2>&1 | tail -40 || exit 1; }
front=$(grep -E '^(src/.*\.(ts|vue)|[^/]*\.(ts|json))$' <<<"$files" | grep -v '^package-lock\.json$')
if [ -n "$front" ]; then
  run npm run -s type-check
  mapfile -t related < <(grep -E '^src/' <<<"$front")
  [ ${#related[@]} -gt 0 ] && run npx vitest related --run --passWithNoTests "${related[@]}"
fi
grep -qE '^backend/' <<<"$files" && run sh -c 'cd backend && ./gradlew -q testClasses'
exit $status
