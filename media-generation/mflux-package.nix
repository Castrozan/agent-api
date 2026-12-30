{ pkgs }:
let
  python = import ./mlx-python.nix {
    inherit pkgs;
    packageOverrides = _: previous: {
      mflux = previous.mflux.overridePythonAttrs {
        version = "0.25.0";
        src = pkgs.fetchurl {
          url = "https://files.pythonhosted.org/packages/41/b0/64c568fd835578210e343748da46f86c0db6fe61df74234bec46995a381f/mflux-0.25.0.tar.gz";
          hash = "sha256-lbYUlBf9dVPNCYcz5YwLu9RQJnnSAL0YHx3kWxD5DNQ=";
        };
        doCheck = false;
        dontStrip = true;
      };
    };
  };
in
python.pkgs.toPythonApplication python.pkgs.mflux
