{
  description = "Agent API and its media generation providers";

  inputs.nixpkgs.url = "github:nixos/nixpkgs/nixos-26.05";
  inputs.nixpkgs-image-engine.url = "github:nixos/nixpkgs/dc6ea0273c338051f4e9a3cbfc6f6525e1a04aa0";

  outputs =
    {
      self,
      nixpkgs,
      nixpkgs-image-engine,
      ...
    }:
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
          pkgs = nixpkgs.legacyPackages.${system}.extend (
            _: _: {
              image-engine = import ./media-generation/image-engine.nix {
                pkgs = nixpkgs-image-engine.legacyPackages.${system};
              };
            }
          );
        in
        rec {
          default = agent-api;
          agent-api = pkgs.callPackage ./api/package.nix { };
          agent-api-job = pkgs.callPackage ./api/job-package.nix { };
          media-film = pkgs.callPackage ./film/package.nix { };
          media-image = pkgs.callPackage ./media-generation/image-package.nix { };
          media-movie = pkgs.callPackage ./media-generation/movie-package.nix { };
          media-speech = pkgs.callPackage ./media-generation/speech-package.nix { };
          media-video = pkgs.callPackage ./media-generation/video-package.nix { };
          media-ffmpeg = pkgs.ffmpeg;
        }
        // nixpkgs.lib.optionalAttrs pkgs.stdenv.hostPlatform.isDarwin {
          local-decisions = import ./decision-model/package.nix {
            pkgs = nixpkgs-image-engine.legacyPackages.${system};
          };
        }
      );
    };
}
