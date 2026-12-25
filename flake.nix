{
  description = "Agent API and its media generation providers";

  inputs.nixpkgs.url = "github:nixos/nixpkgs/nixos-26.05";

  outputs =
    { self, nixpkgs, ... }:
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
          media-film = pkgs.callPackage ./film/package.nix { };
          media-image = pkgs.callPackage ./media-generation/image-package.nix { };
          media-movie = pkgs.callPackage ./media-generation/movie-package.nix { };
          media-speech = pkgs.callPackage ./media-generation/speech-package.nix { };
          media-video = pkgs.callPackage ./media-generation/video-package.nix { };
          media-ffmpeg = pkgs.ffmpeg;
        }
      );

      devShells = forSystems (
        system:
        let
          pkgs = nixpkgs.legacyPackages.${system};
          ffmpeg = self.packages.${system}.media-ffmpeg;
          python = pkgs.python312.override {
            packageOverrides = _: previousPackages: {
              curl-cffi = previousPackages.curl-cffi.overridePythonAttrs { doCheck = false; };
            };
          };
          testPython = python.withPackages (
            pythonPackages:
            with pythonPackages;
            [
              pytest
              hypothesis
              elevenlabs
            ]
            ++ self.lib.testPythonPackages pythonPackages
          );
        in
        {
          test = pkgs.mkShell {
            packages = [
              testPython
              pkgs.git
              ffmpeg
            ]
            ++ pkgs.lib.optional pkgs.stdenv.hostPlatform.isLinux pkgs.procps;
            MEDIA_MOVIE_FFMPEG = "${ffmpeg}/bin/ffmpeg";
            MEDIA_MOVIE_FFPROBE = "${ffmpeg}/bin/ffprobe";
          };
        }
      );
    };
}
