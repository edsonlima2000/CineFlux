# faster-whisper small (CTranslate2)

CineFlux's optional local ASR uses the `Systran/faster-whisper-small` model, pinned to repository revision `536b0662742c02347bc0e980a01041f333bce120`. The model card identifies its license as MIT: https://huggingface.co/Systran/faster-whisper-small

The included files are the model configuration, CTranslate2 weights, tokenizer, and vocabulary. CineFlux runs inference on the local Windows CPU (`int8`); it does not upload source audio. The model is about 486 MB. The separate `faster-whisper` Python package is pinned in `scripts/locks/windows-runtime-python.txt` and carries its own MIT license: https://github.com/SYSTRAN/faster-whisper/blob/master/LICENSE

Model files SHA-256 values are recorded in the transcription metadata produced for each project. This copy was sourced from the local Hugging Face cache; no model download is needed by the installed CineFlux package.
