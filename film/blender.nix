let
  pkgs = import (builtins.getFlake "nixpkgs") { };
  version = "5.3.1";
  release =
    system: sha256:
    pkgs.fetchurl {
      url = "https://download.blender.org/release/Blender5.3/blender-${version}-${system}";
      inherit sha256;
    };

  signedMacRelease = pkgs.stdenvNoCC.mkDerivation {
    pname = "blender-release";
    inherit version;
    src = release "macos-arm64.dmg" "06033f8b57a87dc29cd93ad0046cb9b8aabfdcc7f03414bf31d652670da7288f";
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

  linuxLibraries = pkgs.lib.makeLibraryPath (
    with pkgs;
    [
      alsa-lib
      libGL
      libdrm
      libice
      libsm
      libx11
      libxfixes
      libxi
      libxkbcommon
      libxrender
      libxxf86vm
      numactl
      stdenv.cc.cc.lib
      vulkan-loader
      wayland
      zlib
    ]
  );

  linuxRelease = pkgs.stdenv.mkDerivation {
    pname = "blender-release";
    inherit version;
    src = release "linux-x64.tar.xz" "32949925325bb85ee4273ea4c05841aa7abad81c5549c1543409f6824bc182fe";
    nativeBuildInputs = [ pkgs.makeWrapper ];
    dontStrip = true;
    dontPatchELF = true;
    dontPatchShebangs = true;
    installPhase = ''
      mkdir -p $out/libexec $out/bin
      cp -R . $out/libexec/blender
      patchelf --set-interpreter "$(cat $NIX_CC/nix-support/dynamic-linker)" $out/libexec/blender/blender
      makeWrapper $out/libexec/blender/blender $out/bin/blender \
        --prefix LD_LIBRARY_PATH : /run/opengl-driver/lib:${linuxLibraries}
    '';
  };
in
if pkgs.stdenv.isDarwin then signedMacRelease else linuxRelease
