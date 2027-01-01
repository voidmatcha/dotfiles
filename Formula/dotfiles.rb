class Dotfiles < Formula
  desc "Set up a macOS development environment with T3 Code and agent skills"
  homepage "https://github.com/voidmatcha/dotfiles"
  url "https://raw.githubusercontent.com/voidmatcha/dotfiles/443276b27ac99d4d2638de7077582ddcf4280533/scripts/dotfiles-setup",
      using: :nounzip
  version "1.3.0"
  sha256 "afa63de0aacab021305026cf4982afd9597e8aa72b83cfa09d37693912328fa6"

  depends_on :macos

  def install
    inreplace "dotfiles-setup", "__DOTFILES_REVISION__", "443276b27ac99d4d2638de7077582ddcf4280533"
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
