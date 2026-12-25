{
  pkgs,
  computeInventoryFile ? null,
}:
let
  python = pkgs.python312.withPackages (import ./python-packages.nix);
  mediaDirectory = ../media-generation;
  image = import (mediaDirectory + /image-package.nix) { inherit pkgs; };
  movie = import (mediaDirectory + /movie-package.nix) { inherit pkgs; };
  speech = import (mediaDirectory + /speech-package.nix) { inherit pkgs; };
  video = import (mediaDirectory + /video-package.nix) { inherit pkgs; };
  film = import ../film/package.nix { inherit pkgs; };
  job = import ./job-package.nix { inherit pkgs; };
  runtime = pkgs.lib.makeBinPath [
    job
    pkgs.ffmpeg
    pkgs.whisper-cpp
    pkgs.pandoc
    film
    image
    movie
    speech
    video
  ];
  inventoryExport = pkgs.lib.optionalString (
    computeInventoryFile != null
  ) ''export AGENT_API_COMPUTE_INVENTORY="${computeInventoryFile}"'';
in
pkgs.writeShellScriptBin "agent-api" ''
  export PYTHONDONTWRITEBYTECODE=1
  export PATH="${runtime}:$PATH"
  ${inventoryExport}
  exec ${python}/bin/python3 ${./scripts}/agent_api_cli.py "$@"
''
