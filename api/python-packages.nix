pythonPackages: with pythonPackages; [
  fastapi
  feedparser
  html2text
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
