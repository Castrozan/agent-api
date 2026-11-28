{
  description = "Agent API and its media generation providers";

  inputs.nixpkgs.url = "github:nixos/nixpkgs/nixos-26.05";

  outputs =
    { nixpkgs, ... }:
    let
      forSystems = nixpkgs.lib.genAttrs [
        "x86_64-linux"
        "aarch64-darwin"
      ];
    in
    {
      lib.testPythonPackages =
        pythonPackages:
        import ./media-generation/image-python-packages.nix pythonPackages
        ++ import ./api/python-packages.nix pythonPackages;

      packages = forSystems (
        system:
        let
          pkgs = nixpkgs.legacyPackages.${system};
        in
        rec {
          default = agent-api;
          agent-api = pkgs.callPackage ./api/package.nix { };
          agent-api-job = pkgs.callPackage ./api/job-package.nix { };
          media-image = pkgs.callPackage ./media-generation/image-package.nix { };
          media-movie = pkgs.callPackage ./media-generation/movie-package.nix { };
          media-speech = pkgs.callPackage ./media-generation/speech-package.nix { };
          media-video = pkgs.callPackage ./media-generation/video-package.nix { };
          media-ffmpeg = pkgs.callPackage ./media-generation/video-ffmpeg-package.nix { };
        }
      );

      checks = forSystems (
        system:
        let
          pkgs = nixpkgs.legacyPackages.${system};
          testPython = pkgs.python312.withPackages (
            pythonPackages: [ pythonPackages.pytest ] ++ import ./api/python-packages.nix pythonPackages
          );
        in
        import ./media-generation/__tests__/checks.nix { inherit pkgs; }
        // {
          agent-api-contract =
            pkgs.runCommand "agent-api-contract"
              {
                nativeBuildInputs = [ pkgs.git ];
              }
              ''
                export PYTHONDONTWRITEBYTECODE=1
                cd ${./api}
                ${testPython}/bin/python3 -m pytest -q -p no:cacheprovider __tests__
                touch "$out"
              '';
        }
      );
    };
}
