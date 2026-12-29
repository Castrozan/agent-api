pythonPackages: with pythonPackages; [
  fastapi
  httpx
  jsonschema
  (scrapy.overridePythonAttrs {
    doCheck = false;
    pythonImportsCheck = [ ];
  })
  (trafilatura.overridePythonAttrs {
    doCheck = false;
    pythonImportsCheck = [ ];
  })
  uvicorn
  (import ./yt-dlp-package.nix pythonPackages)
]
