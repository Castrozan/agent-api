{ pkgs }:
let
  fetchModel =
    repository: revision: file: hash:
    pkgs.fetchurl {
      name = baseNameOf file;
      url = "https://huggingface.co/${repository}/resolve/${revision}/${file}";
      inherit hash;
    };
  arguments = ''
    prompt_file=$1 output=$2 seed=$3 width=$4 height=$5 steps=$6
    shift 6
  '';
  linuxWeights =
    fetchModel "leejet/flux-3-image-klein-GGUF" "57dfa91df2284f4985a4107c399d05d12e0f9b63"
      "flux3-image-klein-Q4_0.gguf"
      "sha256-ItCx+gX172P6aO6+gBpoDgRWy3hq8ovllS4Q+1yQBLI=";
  linuxTextReader =
    fetchModel "Qwen/Qwen3-VL-4B-Instruct-GGUF" "1cd86afb9a95c410a6038ab3b40d8b578c892266"
      "Qwen3VL-4B-Instruct-Q4_K_M.gguf"
      "sha256-ZjWMsYu2s7G2Z1qkEseojvAdIo9IEYTRNmjlIBxzCgo=";
  linuxDecoder =
    fetchModel "Comfy-Org/flux2-klein-4B" "5b3abca5c0dc1ecd4eaf3340868d09063fc1c965"
      "split_files/vae/flux2-vae.safetensors"
      "sha256-ho/ns0PMjzoZ28/K+8PV+IiAK+P4m9gbZbNiGgZs6PM=";
  macFiles = {
    "text_encoder/0.safetensors" = "sha256-1mIcEAHg2BoLtalAVhD+eNOv8WWN7YqFHvLUkGwwDoQ=";
    "text_encoder/chat_template.jinja" = "sha256-NjbQ8L1r7wJlTN/9xEe3nLLO+KsCzHUmc0WUYpGkieQ=";
    "text_encoder/model.safetensors.index.json" = "sha256-tIZCrYp3vADfASmLnr9HkQT8prwQhSXtX2jpnWk3iPg=";
    "text_encoder/tokenizer.json" = "sha256-vnVgYJPbIJTXzSDzwvOFwhJ1Bki9bqT7K/UHpqTFVQY=";
    "text_encoder/tokenizer_config.json" = "sha256-4RJUIbgcLu22vw5ApK6pVY14gBj9W9GaIfIjODnt8WQ=";
    "transformer/0.safetensors" = "sha256-KWCuua6Tm5ph4OUAWG5knmC3loj/lPX40zh6ncJ0u98=";
    "transformer/1.safetensors" = "sha256-gsmObjDNOs37fZdTWNt2IGqc7o894i/3Jflmi/iDOIA=";
    "transformer/model.safetensors.index.json" = "sha256-zaLGmatvmFu484WnDMiK/He5SnZS1JHSTiZ3zUt5SjI=";
    "vae/0.safetensors" = "sha256-nDN2zeW29RZvvUzq2dnl2E8RcC4oZRSaKCg3ihRnG0s=";
    "vae/model.safetensors.index.json" = "sha256-99tca5hySe2fjgvq1z3LGBVax0LxTPtyQgUJI6hhuyQ=";
  };
  macModel = pkgs.linkFarm "flux-3-image-klein-mflux-q4" (
    pkgs.lib.mapAttrs (
      fetchModel "mflux-community/flux-3-image-klein-mflux-q4" "79c0034de040c460e9685bf0127f40af042a2abe"
    ) macFiles
  );
  mflux = import ./mflux-package.nix { inherit pkgs; };
  linuxEngine = pkgs.writeShellScript "draw-image" ''
    ${arguments}
    references=() card_gigabytes=1.6 megabytes_needed=1900
    for picture; do references+=(--ref-image "$picture") card_gigabytes=2.8 megabytes_needed=3100; done
    while megabytes_free=$(nvidia-smi --id=0 --query-gpu=memory.free --format=csv,noheader,nounits) \
      && [ "$megabytes_free" -lt "$megabytes_needed" ]; do
      sleep 5
    done
    exec ${pkgs.stable-diffusion-cpp-vulkan}/bin/sd-cli \
      --diffusion-model ${linuxWeights} --llm ${linuxTextReader} --vae ${linuxDecoder} \
      --prompt-file "$prompt_file" --output "$output" --seed "$seed" --width "$width" --height "$height" \
      --steps "$steps" --cfg-scale 1 --sampling-method euler --diffusion-fa --disable-image-metadata \
      --offload-to-cpu --max-vram "$card_gigabytes" --vae-tiling "''${references[@]}"
  '';
  macEngine = pkgs.writeShellScript "draw-image" ''
    ${arguments}
    export HF_HUB_OFFLINE=1 HF_HOME="$PWD/home" MFLUX_CACHE_DIR="$PWD/cache"
    command=mflux-generate-flux3 references=()
    if [ "$#" -gt 0 ]; then command=mflux-generate-flux3-edit references=(--image-paths "$@"); fi
    exec "${mflux}/bin/$command" --model ${macModel} \
      --prompt-file "$prompt_file" --output "$output" --seed "$seed" --width "$width" --height "$height" \
      --steps "$steps" --low-ram --no-metadata "''${references[@]}"
  '';
in
if pkgs.stdenv.hostPlatform.isLinux then linuxEngine else macEngine
