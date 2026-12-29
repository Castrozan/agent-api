{
  pkgs,
  computeInventoryFile ? null,
  toolboxFile ? null,
  providersFile ? null,
}:
let
  python = pkgs.python312.withPackages (import ./python-packages.nix);
  mediaDirectory = ../media-generation;
  handwriting = import (mediaDirectory + /handwriting-package.nix) { inherit pkgs; };
  image = import (mediaDirectory + /image-package.nix) { inherit pkgs; };
  movie = import (mediaDirectory + /movie-package.nix) { inherit pkgs; };
  speech = import (mediaDirectory + /speech-package.nix) { inherit pkgs; };
  video = import (mediaDirectory + /video-package.nix) { inherit pkgs; };
  film = import ../film/package.nix { inherit pkgs; };
  job = import ./job-package.nix { inherit pkgs; };
  whisper = if pkgs.stdenv.hostPlatform.isLinux then pkgs.whisper-cpp-vulkan else pkgs.whisper-cpp;
  speechModel = pkgs.fetchurl {
    url = "https://huggingface.co/ggerganov/whisper.cpp/resolve/5359861c739e955e79d9a303bcbc70fb988958b1/ggml-large-v3-turbo-q5_0.bin";
    hash = "sha256-OUIhcJzVrR9AxG5gMcphvOiJMebgiMGIKUxtWlX/p+I=";
  };
  runtime = pkgs.lib.makeBinPath [
    job
    pkgs.ffmpeg
    whisper
    pkgs.pandoc
    film
    handwriting
    image
    movie
    speech
    video
  ];
  scripts = pkgs.runCommand "agent-api-scripts" { } ''
    cp -r ${./scripts} $out
    chmod -R u+w $out
    ${python}/bin/python3 -m compileall -q --invalidation-mode unchecked-hash $out
  '';
  inventoryExport = pkgs.lib.optionalString (
    computeInventoryFile != null
  ) ''export AGENT_API_COMPUTE_INVENTORY="${computeInventoryFile}"'';
  toolboxExport = pkgs.lib.optionalString (
    toolboxFile != null
  ) ''export AGENT_API_TOOLBOX="${toolboxFile}"'';
  providersExport = pkgs.lib.optionalString (
    providersFile != null
  ) ''export AGENT_API_PROVIDERS="${providersFile}"'';
in
pkgs.writeShellScriptBin "agent-api" ''
  export PYTHONDONTWRITEBYTECODE=1
  export PATH="${runtime}:$PATH"
  export AGENT_API_SPEECH_MODEL="${speechModel}"
  ${inventoryExport}
  ${toolboxExport}
  ${providersExport}
  export AGENT_API_CONFIG="${./config}"
  exec ${python}/bin/python3 ${scripts}/agent_api_cli.py "$@"
''
