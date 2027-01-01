class Dotfiles < Formula
  desc "Set up a macOS development environment with T3 Code and agent skills"
  homepage "https://github.com/voidmatcha/dotfiles"
  url "https://raw.githubusercontent.com/voidmatcha/dotfiles/__REVISION__/scripts/dotfiles-setup",
      using: :nounzip
  version "__VERSION__"
  sha256 "__SHA256__"

  depends_on :macos

  def install
    inreplace "dotfiles-setup", "__DOTFILES_REVISION__", "__REVISION__"
    bin.install "dotfiles-setup"
  end

  def caveats
    "Run dotfiles-setup to start interactive setup or dotfiles-setup --dry-run to preview."
  end

  test do
    assert_match "Usage: dotfiles-setup", shell_output("#{bin}/dotfiles-setup --help")
    assert_match "Usage:", shell_output("#{bin}/dotfiles-setup --unknown 2>&1", 2)
  end
end
