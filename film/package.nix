{ pkgs }:
let
  three = pkgs.fetchzip {
    url = "https://registry.npmjs.org/three/-/three-0.188.0.tgz";
    hash = "sha256-nmdQn2XXbx8PEFrIsIIivZrUuhRgfC/2mPSQTGRknPQ=";
  };
  antonFont = pkgs.fetchurl {
    url = "https://raw.githubusercontent.com/google/fonts/ba5b6e57f9ba58c967fbe54dafb5eaa12fcc77c9/ofl/anton/Anton-Regular.ttf";
    hash = "sha256-pLo6kjUOuwMdoMtHYwrEnrJlCCyhvARQRC9Kg6uUfKs=";
  };
  fonts = pkgs.runCommand "media-film-fonts" { } ''
    install -Dm444 ${antonFont} $out/Anton-Regular.ttf
  '';
  python = pkgs.python312.withPackages (pythonPackages: [ pythonPackages.numpy ]);
  speech = import ../media-generation/speech-package.nix { inherit pkgs; };
  chromeExecutable =
    if pkgs.stdenv.isDarwin then
      "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
    else
      "google-chrome-stable";
in
pkgs.writeShellScriptBin "media-film" ''
  export PYTHONDONTWRITEBYTECODE=1
  export MEDIA_FILM_THREE=${three}
  export MEDIA_FILM_FONTS=${fonts}
  export MEDIA_FILM_CHROME="''${MEDIA_FILM_CHROME:-${chromeExecutable}}"
  export MEDIA_FILM_FFMPEG=${pkgs.ffmpeg}/bin/ffmpeg
  export MEDIA_FILM_FFPROBE=${pkgs.ffmpeg}/bin/ffprobe
  export MEDIA_FILM_SPEECH=${speech}/bin/media-speech
  exec ${python}/bin/python3 ${./.}/scripts/media_film_cli.py "$@"
''
