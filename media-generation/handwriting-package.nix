{ pkgs }:
let
  python = pkgs.python312.withPackages (packages: [
    packages.numpy
    packages.pillow
    packages.scipy
  ]);
  pen = pkgs.fetchurl {
    url = "https://raw.githubusercontent.com/greydanus/pengpt/2345402e36b941e5a08f12a62cc8ef81cbfb0022/inference/pen.py";
    hash = "sha256-q9kdofTWsAoJ5Av6BP2pRKmuDmKgHj7m6R8kU4M+QYQ=";
  };
  weights = pkgs.fetchurl {
    url = "https://github.com/greydanus/pengpt/releases/download/models-2026-11-16/hand.npz";
    hash = "sha256-RHBUTcQo0dpBp8XGCWZSVWsdxq/EyH0czR7mJxYVNRQ=";
  };
in
pkgs.writeShellScriptBin "media-handwriting" ''
  export PYTHONDONTWRITEBYTECODE=1
  export MEDIA_HANDWRITING_PEN=${pen} MEDIA_HANDWRITING_WEIGHTS=${weights}
  exec ${python}/bin/python3 ${./scripts}/media_handwriting_cli.py "$@"
''
