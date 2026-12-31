# Modelos incluídos no CineFlux

Modelos usados pelas capacidades locais de recorte de pessoa, mapa de profundidade e tracking de mãos. Os arquivos são opcionais para os demais efeitos.

| Arquivo | Tamanho | SHA-256 | Licença e origem |
| --- | ---: | --- | --- |
| `selfie_multiclass_256x256.tflite` | 16,371,837 bytes | `c6748b1253a99067ef71f7e26ca71096cd449baefa8f101900ea23016507e0e0` | Apache-2.0 · [MediaPipe Selfie Segmentation model card](https://storage.googleapis.com/mediapipe-assets/Model%20Card%20MediaPipe%20Selfie%20Segmentation.pdf) |
| `depth_anything_v2_small.onnx` | 99,060,839 bytes | `afb6a5c28f3b6bf1618c6e43f02073ef9dfdc70e937502d51603e57b0a1df10c` | Apache-2.0 · [onnx-community model card](https://huggingface.co/onnx-community/depth-anything-v2-small) |
| `hand_landmarker.task` | 7,819,105 bytes | `fbc2a30080c3c557093b5ddfc334698132eb341044ccee322ccf8bcf3607cde1` | Apache-2.0 · MediaPipe Hand Landmarker Full FP16 · [arquivo oficial fixado em float16/1](https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task) |

Os avisos e textos de licença Apache 2.0 estão em `../../vendor/licenses/LICENSE-APACHE-2.0.txt`. O código Heditor adaptado mantém seu MIT em `../../vendor/heditor/LICENSE`. O modelo de mãos foi promovido da prova A04 para este diretório de runtime em 7 de dezembro de 2026; o hash foi conferido contra o relatório de execução antes da cópia.
