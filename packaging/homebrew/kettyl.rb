class Kettyl < Formula
  include Language::Python::Shebang

  desc "Terminal focus timer with menu bar and tray controls"
  homepage "https://github.com/kingo55/kettyl"
  url "https://github.com/kingo55/kettyl/releases/download/v@VERSION@/kettyl"
  version "@VERSION@"
  sha256 "@SHA256@"
  license "GPL-3.0-only"

  depends_on "python@3.13"

  def install
    bin.install "kettyl"
    rewrite_shebang detected_python_shebang, bin/"kettyl"
  end

  test do
    assert_equal "kettyl #{version}\n", shell_output("#{bin}/kettyl --version")
  end
end
