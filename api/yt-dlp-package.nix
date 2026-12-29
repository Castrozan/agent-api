pythonPackages:
let
  release = "2026.12.12";
  solver = pythonPackages.yt-dlp-ejs.overridePythonAttrs (nixpkgsPackage: rec {
    version = "0.9.0";
    src = nixpkgsPackage.src.override {
      tag = version;
      hash = "sha256-FcPmzfDM+mkxAxY4+MsMjgelQdb33z81351pNeBFKaM=";
    };
    pnpmDeps = nixpkgsPackage.pnpmDeps.overrideAttrs {
      inherit src;
      outputHash = "sha256-95++ahL7kOLuD79jwYy4Qs7K2Ai8OCqib/0ZzN2c4+c=";
    };
  });
  newerRelease = pythonPackages.yt-dlp.overridePythonAttrs (nixpkgsPackage: {
    version = release;
    src = nixpkgsPackage.src.override {
      tag = release;
      hash = "sha256-5cO2Eoym8PiAx0fk77C59Yrlk2+YcVaSwNdH7OT4Vzg=";
    };
    dependencies = map (
      dependency: if dependency.pname == "yt-dlp-ejs" then solver else dependency
    ) nixpkgsPackage.dependencies;
  });
in
if builtins.compareVersions pythonPackages.yt-dlp.version release >= 0 then
  pythonPackages.yt-dlp
else
  pythonPackages.toPythonModule newerRelease
