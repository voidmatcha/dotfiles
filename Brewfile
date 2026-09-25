# ── Taps ──
tap "oven-sh/bun"

# ── CLI tools ──
brew "git"
brew "git-filter-repo"           # surgical rewrites of git history (author, paths, etc.)
brew "gh"
brew "uv"                        # Astral's fast Python package/tool installer
brew "pyright"                   # Python language server for Claude Code's pyright-lsp plugin
brew "typescript-language-server" # TS/JS language server for Claude Code's typescript-lsp plugin
brew "jdtls"                     # Java language server for Claude Code's jdtls-lsp plugin (brings its own openjdk)
brew "curl"
brew "wget"
brew "jq"                       # JSON parser/filter
brew "gettext"                  # envsubst — used by install.sh to render MCP template
brew "tree"                     # directory tree viewer
brew "htop"                     # system monitor (top replacement)
brew "ripgrep"                  # fast grep replacement
brew "fd"                       # friendlier find replacement
brew "bat"                      # cat with syntax highlighting
brew "git-delta"                # syntax-highlighted git diff/blame viewer
brew "eza"                      # ls with icons and colors
brew "fzf"                      # fuzzy finder (Ctrl+R etc.)
brew "atuin"                    # SQLite-backed shell history with sync
brew "direnv"                   # auto-load per-directory env from .envrc
brew "zoxide"                   # smarter cd with directory learning
brew "rtk"                      # CLI proxy for 60-90% LLM token savings
brew "mkcert"
brew "whisper-cpp"
brew "vercel-cli"               # Vercel deployment CLI
brew "postgresql@18"            # PostgreSQL database (pinned major; keg-only — link/PATH as needed)
brew "mole"
brew "bats-core"                # Bash Automated Testing System
brew "shellcheck"               # shell lint used by local and CI verification
brew "gitleaks" # secret scanner for dotfiles pre-push checks
brew "lefthook"                 # git hooks manager; install.sh activates the pre-push gate
brew "pipx"                     # isolated Python CLI installer (used for twitter-cli, rdt-cli)
brew "oven-sh/bun/bun"          # Bun JS runtime — general-purpose JS runtime
brew "yt-dlp"                   # YouTube/Bilibili/1800+ sites — metadata + subtitle extraction
brew "code-server"              # VS Code in browser (auto-launched via LaunchAgent)
brew "docker"                   # docker CLI only (no Docker Desktop); colima below provides the engine
brew "mas"                      # Mac App Store CLI
brew "ast-grep"                 # structural code search/rewrite
brew "awscli"                   # AWS CLI
brew "colima"                   # container runtime for the docker CLI (no Docker Desktop)
brew "docker-compose"           # compose plugin for the docker CLI
brew "docker-buildx"            # buildx plugin (docker build) without Docker Desktop
brew "docker-credential-helper" # docker-credential-osxkeychain for credsStore without Docker Desktop
brew "dssim"                    # image similarity metric (visual diffing)
brew "git-lfs"                  # Git Large File Storage
brew "go"                       # Go toolchain
brew "imagemagick"              # image conversion/manipulation
brew "poppler"                  # PDF tools (pdftotext, pdftoppm)
brew "python@3.12"              # Homebrew Python 3.12 (pyenv manages project Pythons)
brew "rust"                     # Rust toolchain
brew "subversion"               # svn client
brew "terminal-notifier"        # macOS notifications from the shell
brew "vhs"                      # scripted terminal recordings


# ── GUI apps (Cask) ──
cask "google-chrome"
cask "visual-studio-code"
cask "slack"
cask "notion"
cask "obsidian"
cask "microsoft-teams"
cask "discord"
cask "figma"
cask "karabiner-elements"
cask "rectangle"
cask "cursor"
cask "agentsview"                # local-first Claude/Codex session browser + usage analytics
cask "zoom"
cask "keka"                     # file archiver
cask "tailscale-app"            # private mesh VPN for remote access (cask renamed from "tailscale" in 2025)
cask "gemini"                   # Gemini desktop app
cask "microsoft-edge"

# ── VS Code extensions ──
vscode "alefragnani.bookmarks"
vscode "anthropic.claude-code"
vscode "arcanis.vscode-zipfs"
vscode "clinyong.vscode-css-modules"
vscode "dbaeumer.vscode-eslint"
vscode "eamodio.gitlens"
vscode "editorconfig.editorconfig"
vscode "esbenp.prettier-vscode"
vscode "formulahendry.auto-close-tag"
vscode "formulahendry.auto-complete-tag"
vscode "formulahendry.auto-rename-tag"
vscode "formulahendry.code-runner"
vscode "github.vscode-github-actions"
vscode "gruntfuggly.todo-tree"
vscode "henrynguyen5-vsc.vsc-nvm"
vscode "lottiefiles.vscode-lottie"
vscode "mechatroner.rainbow-csv"
vscode "ms-playwright.playwright"
vscode "rangav.vscode-thunder-client"
vscode "redhat.vscode-yaml"
vscode "ritwickdey.liveserver"
vscode "shd101wyy.markdown-preview-enhanced"
vscode "sibiraj-s.vscode-scss-formatter"
vscode "streetsidesoftware.code-spell-checker"
vscode "stylelint.vscode-stylelint"
vscode "unifiedjs.vscode-mdx"
vscode "vincaslt.highlight-matching-tag"
vscode "usernamehw.errorlens"
vscode "wix.vscode-import-cost"
vscode "vitest.explorer"
vscode "christian-kohler.npm-intellisense"
vscode "mkxml.vscode-filesize"
vscode "tomoki1207.pdf"
vscode "vscode-icons-team.vscode-icons"

# ── Mac App Store apps (managed via mas) ──
# Re-generate with: mas list | awk '{id=$1; $1=""; sub(/^ /,""); name=$0; sub(/ +\([^)]+\) *$/,"",name); printf "mas \"%s\", id: %s\n", name, id}'
