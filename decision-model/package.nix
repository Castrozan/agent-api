{ pkgs }:
let
  python = import ../media-generation/mlx-python.nix {
    inherit pkgs;
    packageOverrides = _: previous: {
      mlx-lm = previous.mlx-lm.overridePythonAttrs { doCheck = false; };
    };
  };
  fetchModel =
    file: hash:
    pkgs.fetchurl {
      name = baseNameOf file;
      url = "https://huggingface.co/mlx-community/gemma-4-e4b-it-4bit/resolve/475b9088d29754a3379866cf5aeb6b41acd313c2/${file}";
      inherit hash;
    };
  model = pkgs.linkFarm "gemma-4-e4b-it-4bit" (
    pkgs.lib.mapAttrs fetchModel {
      "chat_template.jinja" = "sha256-LxtNddBnuuP+ROZ2chx/B30kO8AHFWy5wvi1g2YT0II=";
      "config.json" = "sha256-eAzLOlFKXxztFh04P5SPwi7Km4S3UsoZSU9iW9m616Y=";
      "generation_config.json" = "sha256-1CJrvjEX0tJTukYJcguoLGxM5GJ6mmrgU4fHiYOsA94=";
      "model.safetensors" = "sha256-kyuCcfw/5lrcx4uWwQxiaLv7E+j2fRNYcnwNbul+Hv8=";
      "model.safetensors.index.json" = "sha256-+KzKxZ7n7+h+DCmMhUYQsmLDyt1HdAdQMUfHEgn/AJM=";
      "tokenizer.json" = "sha256-zI06DONkZszBJ4v5h99fcdsXGbnKa0EYJk9Fy2J7/g8=";
      "tokenizer_config.json" = "sha256-CA2eGv8oTi9gQ4ic0FNnlm98e4DgJfvAsGdF4hgVhlY=";
    }
  );
  decisionPython = python.withPackages (pythonPackages: [ pythonPackages.mlx-lm ]);
in
pkgs.writeShellScriptBin "local-decisions" ''
  export PYTHONDONTWRITEBYTECODE=1
  export HF_HUB_OFFLINE=1
  export LOCAL_DECISIONS_MODEL="${model}"
  exec ${decisionPython}/bin/python3 ${./scripts}/local_decisions_cli.py "$@"
''
