#!/usr/bin/env bats

setup() {
  root="$(cd "$BATS_TEST_DIRNAME/.." && pwd)"
  cd "$BATS_TEST_TMPDIR"
  export PATH="$PWD:$PATH"
}

@test "only matching SHA-256 downloads are accepted" {
  cat >curl <<'SH'
#!/bin/bash
[[ "$*" == *"--proto =https --proto-redir =https"* ]] || exit 2
printf abc > "${!#}"
exit "${CURL_EXIT:-0}"
SH
  chmod +x curl
  source "$root/scripts/lib/common.sh"
  hash=ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad
  download_verified https://example.test/file "$hash" tmp
  [ "$(cat tmp)" = abc ]
  run download_verified https://example.test/file "0${hash:1}" tmp
  [ "$status" -ne 0 ]
  [[ "$output" == *"SHA-256 mismatch"* ]]
  run download_verified https://example.test/file '' tmp
  [ "$status" -ne 0 ]
  export CURL_EXIT=22
  run download_verified https://example.test/file "$hash" tmp
  [ "$status" -ne 0 ]
}

@test "release assets without a matching digest never run or replace a binary" {
  cat >curl <<'SH'
#!/bin/bash
if [[ "$*" == *releases/latest* ]]; then
  printf '{"tag_name":"v2.0","assets":[{"name":"tool","digest":"%s","browser_download_url":"https://example.test/tool"}]}' "$DIGEST"
else
  printf '#!/bin/sh\ntouch executed\necho 2.0\n' > "${!#}"
fi
SH
  chmod +x curl
  source "$root/scripts/lib/common.sh"
  printf '#!/bin/sh\necho 1.0\n' >tool
  chmod +x tool
  export UPGRADE=true DIGEST
  for DIGEST in '' "sha256:$(printf '%064d' 0)"; do
    run ensure_github_release_binary_latest org/tool tool "$PWD/tool" tool
    [ "$status" -ne 0 ]
    [ ! -f executed ]
    [ "$(./tool)" = 1.0 ]
  done
}

@test "private files stay untracked while templates remain visible" {
  git init -q
  cp "$root/.gitignore" .
  for file in .env .env.production nested/.env.local client.pem tls.key login.p12 .improve/test credentials.json; do
    git -c core.excludesFile=/dev/null check-ignore -q "$file"
  done
  for file in .env.example .env.sample .env.template .envrc id_ed25519.pub; do
    run git -c core.excludesFile=/dev/null check-ignore -q "$file"
    [ "$status" -eq 1 ]
  done
}

@test "T3 listener check detects mixed binds and never assumes missing evidence is safe" {
  export T3CODE_HOME="$PWD"
  mkdir userdata
  echo '{"pid":42,"port":3773,"host":"127.0.0.1"}' >userdata/server-runtime.json
  cat >lsof <<'SH'
#!/bin/sh
[ "$*" = "-nP -a -p 42 -iTCP:3773 -sTCP:LISTEN -Fn" ] || exit 1
printf '%s\n' "$LISTENERS"
SH
  chmod +x lsof
  export LISTENERS=$'n127.0.0.1:3773\nn[::1]:3773'
  python3 "$root/scripts/t3_security.py" --check-lan
  for LISTENERS in $'n127.0.0.1:3773\nn192.168.1.1:3773' 'n*:3773' ''; do
    run python3 "$root/scripts/t3_security.py" --check-lan
    [ "$status" -ne 0 ]
  done
  [ ! -e service.env ]
}
