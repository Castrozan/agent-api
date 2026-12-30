{
  pkgs,
  packageOverrides ? _: _: { },
}:
let
  mlxOverride = final: _: {
    mlx = final.buildPythonPackage {
      pname = "mlx";
      version = "0.32.5";
      format = "wheel";
      src = pkgs.fetchurl {
        url = "https://files.pythonhosted.org/packages/5b/8d/55c78da00de97fa857d1f7b3ecbd30a436a4f702537ef87d24a106048ae2/mlx-0.32.5-cp314-cp314-macosx_26_0_arm64.whl";
        hash = "sha256-5srjRHzwsUTaGQYSYRgPi97ZWBh6pY6tVHIuLBbSABo=";
      };
      metal = pkgs.fetchurl {
        url = "https://files.pythonhosted.org/packages/e7/a3/d8420d6f61fb704fd14be453eb1993baa01310155783c128739db3d7acd7/mlx_metal-0.32.5-py3-none-macosx_26_0_arm64.whl";
        hash = "sha256-tjZXyGvNzmNFNnF7JBVGTae5RO8JE0y5bpCz3IrQQ+s=";
      };
      nativeBuildInputs = [ pkgs.unzip ];
      pythonRemoveDeps = [ "mlx-metal" ];
      postInstall = ''
        unzip -q -o "$metal" 'mlx/*' -d "$out/${final.python.sitePackages}"
      '';
      dontStrip = true;
      pythonImportsCheck = [ "mlx.core" ];
    };
  };
  python = pkgs.python3.override {
    self = python;
    packageOverrides = pkgs.lib.composeExtensions mlxOverride packageOverrides;
  };
in
python
