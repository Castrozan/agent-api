let
  pkgs = import (builtins.getFlake "nixpkgs") { config.allowUnfree = true; };
  signedMacRelease = pkgs.stdenvNoCC.mkDerivation {
    pname = "blender-signed-release";
    version = "5.3.1";
    src = pkgs.fetchurl {
      url = "https://download.blender.org/release/Blender5.3/blender-5.3.1-macos-arm64.dmg";
      sha256 = "06033f8b57a87dc29cd93ad0046cb9b8aabfdcc7f03414bf31d652670da7288f";
    };
    dontUnpack = true;
    dontFixup = true;
    installPhase = ''
      mkdir -p $out/Applications $out/bin
      ${pkgs._7zz}/bin/7zz x -snld -o"$TMPDIR/image" "$src" > /dev/null || true
      cp -R "$(find "$TMPDIR/image" -maxdepth 3 -name Blender.app -print -quit)" $out/Applications/
      printf '#!/bin/sh\nexec "%s" "$@"\n' "$out/Applications/Blender.app/Contents/MacOS/Blender" > $out/bin/blender
      chmod +x $out/bin/blender
    '';
  };
in
if pkgs.stdenv.isDarwin then signedMacRelease else pkgs.blender.override { cudaSupport = true; }
