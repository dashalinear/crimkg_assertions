# Cluster B3 - candidate local LLMs for CPU-only inference (factual notes)

Checked on 2026-11-27. All values below were read from the pages listed in the "Source" lines
(Hugging Face model cards, the Hugging Face repository file listings via
`https://huggingface.co/api/models/<repo>/tree/main`, arXiv records, GitHub API).
File sizes are exact byte counts from the repository listings; GB = 10^9 bytes, GiB = 2^30 bytes.
Nothing here is a benchmark result of this project. RAM needed at run time is larger than the file size
(context buffers are added on top); it was not measured here.

Target hardware: AMD Ryzen 7 7840HS, 16 GB RAM, no discrete GPU.

## Summary table

| Model | License | Official citation | GGUF repository | Q4_K_M file(s) | Q4_K_M size | Context length (card) | Russian support stated on card |
|---|---|---|---|---|---|---|---|
| Qwen2.5-7B-Instruct | Apache-2.0 | Qwen2.5 Technical Report, arXiv:2412.15115 | https://huggingface.co/Qwen/Qwen2.5-7B-Instruct-GGUF | `qwen2.5-7b-instruct-q4_k_m-00001-of-00002.gguf` + `qwen2.5-7b-instruct-q4_k_m-00002-of-00002.gguf` | 3,993,201,344 + 689,872,288 = 4,683,073,632 bytes (4.68 GB / 4.36 GiB) | GGUF card: 32,768 tokens (full model card: 131,072), generation 8,192 | Yes: "over 29 languages", Russian is listed by name |
| Qwen2.5-3B-Instruct | Qwen Research License (non-commercial; `license: other`, `license_name: qwen-research`) | same report | https://huggingface.co/Qwen/Qwen2.5-3B-Instruct-GGUF | `qwen2.5-3b-instruct-q4_k_m.gguf` | 2,104,932,768 bytes (2.10 GB / 1.96 GiB) | 32,768 (GGUF metadata) | same family statement |
| Qwen3-8B | Apache-2.0 | Qwen3 Technical Report, arXiv:2505.09388 | https://huggingface.co/Qwen/Qwen3-8B-GGUF | `Qwen3-8B-Q4_K_M.gguf` | 5,027,783,488 bytes (5.03 GB / 4.68 GiB) | 32,768 natively; 131,072 with YaRN | "100+ languages and dialects" (Russian not named on the card) |
| Qwen3-4B | Apache-2.0 | same report | https://huggingface.co/Qwen/Qwen3-4B-GGUF | `Qwen3-4B-Q4_K_M.gguf` | 2,497,280,256 bytes (2.50 GB / 2.33 GiB) | GGUF metadata context_length 40,960 | same family statement |
| T-lite-it-1.0 (T-Tech) | Apache-2.0 (LICENSE file in the repository; the card metadata has no `license` field) | no paper; model card + Habr post | https://huggingface.co/t-tech/T-lite-it-1.0-Q8_0-GGUF | no official Q4_K_M; only `t-lite-it-1.0-q8_0.gguf` | Q8_0: 8,095,474,784 bytes (8.10 GB / 7.54 GiB) | GGUF metadata context_length 32,768; card examples use `-c 8192` | Yes: `language: ru`; continual pre-training on Russian data |
| T-lite-it-2.1 (T-Tech) | Apache-2.0 | no paper; model card + Habr post | https://huggingface.co/t-tech/T-lite-it-2.1-GGUF | `T-lite-it-2.1-Q4_K_M.gguf` | 5,027,750,240 bytes (5.03 GB / 4.68 GiB) | GGUF metadata context_length 40,960 | Yes: `language: ru`, "efficient Russian model" |
| Gemma 3 4B-it | Gemma Terms of Use (`license: gemma`), gated access on the Google repositories | Gemma 3 Technical Report, arXiv:2503.19786 | https://huggingface.co/ggml-org/gemma-3-4b-it-GGUF (ggml-org, the llama.cpp organisation); Google's own GGUF is QAT Q4_0 only: https://huggingface.co/google/gemma-3-4b-it-qat-q4_0-gguf | `gemma-3-4b-it-Q4_K_M.gguf` (ggml-org); `gemma-3-4b-it-q4_0.gguf` (Google QAT) | Q4_K_M: 2,489,757,856 bytes (2.49 GB / 2.32 GiB); Google QAT Q4_0: 3,155,051,328 bytes (3.16 GB / 2.94 GiB) | 128K input for 4B/12B/27B, output 8,192 | "multilingual support in over 140 languages" (Russian not named on the card) |
| Gemma 3 12B-it | Gemma Terms of Use, gated | same report | https://huggingface.co/ggml-org/gemma-3-12b-it-GGUF; Google QAT: https://huggingface.co/google/gemma-3-12b-it-qat-q4_0-gguf | `gemma-3-12b-it-Q4_K_M.gguf` (ggml-org); `gemma-3-12b-it-q4_0.gguf` (Google QAT) | Q4_K_M: 7,300,574,976 bytes (7.30 GB / 6.80 GiB); Google QAT Q4_0: 8,074,473,920 bytes (8.07 GB / 7.52 GiB) | 128K input, output 8,192 | same family statement |

Inference engine: llama.cpp, official repository https://github.com/ggml-org/llama.cpp (MIT license, description "LLM inference in C/C++";
the older address https://github.com/ggerganov/llama.cpp, still used on the Qwen and T-Tech cards, returns HTTP 301 to the ggml-org address).
Source: https://api.github.com/repos/ggml-org/llama.cpp. There is no paper; cite the repository as software (type `misc`).

## Details per model

### Qwen2.5 (Alibaba Cloud, Qwen Team)

- Technical report: Qwen Team (An Yang, Baosong Yang, Beichen Zhang, Binyuan Hui, Bo Zheng, Bowen Yu, Chengyuan Li, Dayiheng Liu, Fei Huang,
  Haoran Wei, Huan Lin, Jian Yang, Jianhong Tu, Jianwei Zhang, Jianxin Yang, Jiaxi Yang, Jingren Zhou, Junyang Lin, Kai Dang, Keming Lu,
  Keqin Bao, Kexin Yang, Le Yu, Mei Li, Mingfeng Xue, Pei Zhang, Qin Zhu, Rui Men, Runji Lin, Tianhao Li, Tianyi Tang, Tingyu Xia,
  Xingzhang Ren, Xuancheng Ren, Yang Fan, Yang Su, Yichang Zhang, Yu Wan, Yuqiong Liu, Zeyu Cui, Zhenru Zhang, Zihan Qiu).
  "Qwen2.5 Technical Report". arXiv:2412.15115 [cs.CL], submitted 2024-12-19, v2 2025-01-03. https://arxiv.org/abs/2412.15115
  (author list as returned by the arXiv API; the first author field on arXiv is the collective "Qwen").
- What the model card itself asks to cite (https://huggingface.co/Qwen/Qwen2.5-7B-Instruct): the blog post
  "Qwen2.5: A Party of Foundation Models", Qwen Team, September 2024, https://qwenlm.github.io/blog/qwen2.5/ and the
  "Qwen2 Technical Report", arXiv:2407.10671 (2024). The card does not mention arXiv:2412.15115, which appeared later;
  for the thesis the Qwen2.5 report is the more precise reference.
- License of Qwen2.5-7B-Instruct: `apache-2.0`, license file https://huggingface.co/Qwen/Qwen2.5-7B-Instruct/blob/main/LICENSE.
  Note: the 3B model of the same family is under the non-commercial Qwen Research License
  (https://huggingface.co/Qwen/Qwen2.5-3B-Instruct/blob/main/LICENSE), so licence terms differ by size.
- Card facts (7B-Instruct): 7.61B parameters, 28 layers, context "Full 131,072 tokens and generation 8192 tokens";
  the GGUF card states "Context Length: Full 32,768 tokens and generation 8192 tokens" and that longer contexts need the non-GGUF model.
  "Multilingual support for over 29 languages, including Chinese, English, French, Spanish, Portuguese, German, Italian, Russian, ...".
- Official GGUF repository https://huggingface.co/Qwen/Qwen2.5-7B-Instruct-GGUF, quantisations listed on the card:
  q2_K, q3_K_M, q4_0, q4_K_M, q5_0, q5_K_M, q6_K, q8_0. Files above ~4 GB are split in parts and can be merged with `llama-gguf-split --merge`
  (instruction on the card). Other sizes: q3_k_m 3,808,391,072 bytes; q5_k_m 3,989,841,792 + 1,454,989,568 = 5,444,831,360 bytes;
  q8_0 3,980,069,248 + 3,942,935,680 + 175,520,480 = 8,098,525,408 bytes.

### Qwen3 (Alibaba Cloud, Qwen Team)

- Technical report exists: An Yang, Anfeng Li, Baosong Yang, Beichen Zhang, Binyuan Hui, Bo Zheng, Bowen Yu, Chang Gao, Chengen Huang,
  Chenxu Lv, Chujie Zheng, Dayiheng Liu, Fan Zhou, Fei Huang, Feng Hu, Hao Ge, Haoran Wei, Huan Lin, Jialong Tang, Jian Yang, Jianhong Tu,
  Jianwei Zhang, Jianxin Yang, Jiaxi Yang, Jing Zhou, Jingren Zhou, Junyang Lin, Kai Dang, Keqin Bao, Kexin Yang, Le Yu, Lianghao Deng,
  Mei Li, Mingfeng Xue, Mingze Li, Pei Zhang, Peng Wang, Qin Zhu, Rui Men, Ruize Gao, Shixuan Liu, Shuang Luo, Tianhao Li, Tianyi Tang,
  Wenbiao Yin, Xingzhang Ren, Xinyu Wang, Xinyu Zhang, Xuancheng Ren, Yang Fan, Yang Su, Yichang Zhang, Yinger Zhang, Yu Wan, Yuqiong Liu,
  Zekun Wang, Zeyu Cui, Zhenru Zhang, Zhipeng Zhou, Zihan Qiu. "Qwen3 Technical Report". arXiv:2505.09388 [cs.CL], 2025-05-14.
  https://arxiv.org/abs/2505.09388. The model card recommends exactly this citation (author given as "Qwen Team").
- License: `apache-2.0` (https://huggingface.co/Qwen/Qwen3-8B/blob/main/LICENSE).
- Card facts (Qwen3-8B, https://huggingface.co/Qwen/Qwen3-8B): 8.2B parameters, 36 layers,
  "Context Length: 32,768 natively and 131,072 tokens with YaRN"; thinking and non-thinking modes in one model;
  "Support of 100+ languages and dialects".
- Official GGUF repositories: https://huggingface.co/Qwen/Qwen3-8B-GGUF (Q4_K_M, Q5_0, Q5_K_M, Q6_K, Q8_0;
  `Qwen3-8B-Q5_K_M.gguf` 5,851,112,224 bytes; `Qwen3-8B-Q8_0.gguf` 8,709,518,112 bytes) and
  https://huggingface.co/Qwen/Qwen3-4B-GGUF (`Qwen3-4B-Q4_K_M.gguf` 2,497,280,256 bytes; `Qwen3-4B-Q8_0.gguf` 4,280,404,704 bytes).
- Practical note for a classification task: the thinking mode produces a reasoning block before the answer, which increases CPU time
  per item; the card documents how to switch it off (`enable_thinking=False` / `/no_think`). Not tested here.

### T-lite-it-1.0 (T-Tech / T-Bank)

- Model card: https://huggingface.co/t-tech/T-lite-it-1.0 (last modified 2024-12-13). No paper or BibTeX is given;
  the card refers to a Habr post for evaluation details: https://habr.com/ru/companies/tbank/articles/865582/ (URL taken from the card, the post itself was not opened).
- Base model: the card says the model "is built upon the Qwen 2.5 model family and incorporates both continual pre-training and alignment techniques";
  the card does not name the exact checkpoint, but the GGUF metadata shows architecture `qwen2` with 7,612,756,480 parameters (7B class),
  and the benchmark table on the card compares it with Qwen-2.5-7B-Instruct.
- Training data stated on the card: pre-training stage 1 - 100B tokens of Russian data (Common Crawl, books, code, proprietary data) mixed with English;
  stage 2 - 40B tokens of instruction and pre-training data; SFT - 1B tokens; preference tuning - 1B tokens.
- License: the card metadata has no `license` field; the repository contains a LICENSE file with the Apache License, Version 2.0
  (https://huggingface.co/t-tech/T-lite-it-1.0/blob/main/LICENSE).
- Warning on the card: the model "is designed for further fine-tuning and is not intended as a ready-to-use conversational assistant".
- Official GGUF: only Q8_0 - https://huggingface.co/t-tech/T-lite-it-1.0-Q8_0-GGUF, file `t-lite-it-1.0-q8_0.gguf`, 8,095,474,784 bytes
  (8.10 GB / 7.54 GiB). There is no official Q4_K_M file for version 1.0 (the T-Tech organisation page lists Q4_K_M only for T-pro-it-1.0).
  A Q4_K_M file would have to be produced locally with llama.cpp from the original weights or taken from a third-party repository
  (third-party repositories were not checked).
- Russian support: `language: ru`; benchmark table on the card reports MERA 0.552 vs 0.482 for Qwen-2.5-7B-Instruct (figures from the card, not reproduced here).

### T-lite-it-2.1 (T-Tech) - newer release found while checking, relevant as an alternative

- Model card: https://huggingface.co/t-tech/T-lite-it-2.1 (last modified 2025-12-23). `license: apache-2.0`, `base_model: Qwen/Qwen3-8B`, `language: ru`.
  Described as "an efficient Russian model built upon the Qwen 3 architecture"; non-thinking mode only; training details in a Habr post
  https://habr.com/ru/companies/tbank/articles/979650/ (URL from the card, post not opened). No paper.
- Official GGUF repository with Q4_K_M: https://huggingface.co/t-tech/T-lite-it-2.1-GGUF -
  `T-lite-it-2.1-Q4_K_M.gguf` 5,027,750,240 bytes (5.03 GB / 4.68 GiB); `T-lite-it-2.1-Q5_K_M.gguf` 5,850,952,544 bytes;
  `T-lite-it-2.1-Q6_K.gguf` 6,725,604,992 bytes; `T-lite-it-2.1-Q8_0.gguf` 8,708,734,016 bytes. GGUF metadata: architecture `qwen3`, context_length 40,960.
- The GGUF card reports that quantisation lowers the Ru Arena Hard score (83.9 for the original, 71.7 for q4_k_m) while ruIFeval stays the same (75.9);
  figures are the vendor's, from the card.

### Gemma 3 (Google DeepMind)

- Technical report: Gemma Team (Aishwarya Kamath, Johan Ferret, Shreya Pathak, Nino Vieillard, Ramona Merhej, Sarah Perrin, Tatiana Matejovicova,
  Alexandre Rame, Morgane Riviere, Louis Rouillard, Thomas Mesnard, Geoffrey Cideron, Jean-bastien Grill, Sabela Ramos, Edouard Yvinec,
  Michelle Casbon, Etienne Pot, Ivo Penchev, Gael Liu, Francesco Visin, Kathleen Kenealy, Lucas Beyer, Xiaohai Zhai, Anton Tsitsulin, et al.).
  "Gemma 3 Technical Report". arXiv:2503.19786 [cs.CL], 2025-03-25. https://arxiv.org/abs/2503.19786
  (the full author list is long; copy it from the arXiv page when formatting the reference, diacritics are omitted in this note).
- Citation recommended on the model card: `@article{gemma_2025, title={Gemma 3}, url={https://goo.gle/Gemma3Report}, publisher={Kaggle}, author={Gemma Team}, year={2025}}`.
- License: `gemma` - the Gemma Terms of Use, https://ai.google.dev/gemma/terms (link given on the card). This is Google's own licence, not an OSI-approved one;
  the Google repositories are gated (`gated: manual`: the terms must be accepted with a Hugging Face account before download).
  The model card text was read from the ungated copy in https://huggingface.co/ggml-org/gemma-3-4b-it-GGUF because
  https://huggingface.co/google/gemma-3-4b-it returns "Access to model ... is restricted" without login.
- Card facts: multimodal (text and image input); "128K context window, multilingual support in over 140 languages";
  input context 128K tokens for the 4B, 12B and 27B sizes and 32K for 1B; output 8,192 tokens.
- GGUF: Google publishes only quantisation-aware-trained Q4_0 files
  (https://huggingface.co/google/gemma-3-4b-it-qat-q4_0-gguf: `gemma-3-4b-it-q4_0.gguf` 3,155,051,328 bytes;
  https://huggingface.co/google/gemma-3-12b-it-qat-q4_0-gguf: `gemma-3-12b-it-q4_0.gguf` 8,074,473,920 bytes).
  Q4_K_M files are published by ggml-org (the organisation that maintains llama.cpp), not by Google:
  https://huggingface.co/ggml-org/gemma-3-4b-it-GGUF (`gemma-3-4b-it-Q4_K_M.gguf` 2,489,757,856 bytes) and
  https://huggingface.co/ggml-org/gemma-3-12b-it-GGUF (`gemma-3-12b-it-Q4_K_M.gguf` 7,300,574,976 bytes).
  The `mmproj-*.gguf` files in these repositories are the vision projector and are not needed for text-only use.

## Encoder used as the trained method: cointegrated/rubert-tiny2

- Model card: https://huggingface.co/cointegrated/rubert-tiny2 (`license: mit`, `language: ru`; last modified 2025-12-30).
- The card gives no BibTeX and no paper. It describes the model as "an updated version of cointegrated/rubert-tiny: a small Russian BERT-based
  encoder with high-quality sentence embeddings" and refers to a post in Russian for details: https://habr.com/ru/post/669674/
  (opened: title "Рейтинг русскоязычных энкодеров предложений", author David Dale, published 2022-06-05 on Habr).
- Card facts: vocabulary 83,828 tokens (29,564 in the previous version), supported sequence length 2,048 (512 before), embedding size 312,
  "the model is focused only on Russian".
- Recommended way to cite in the thesis: the model card itself plus the Habr post as `misc` (see keys `dale2022rubert_tiny2` in `cluster_B.json`).

## Observations relevant to the choice (facts only; the decision is the author's)

1. Every Q4_K_M file listed above fits in 16 GB RAM by file size: 2.1-2.5 GB (3B-4B models), 4.7-5.0 GB (7B-8B models), 7.3 GB (Gemma 3 12B).
2. Licence: Apache-2.0 for Qwen2.5-7B-Instruct, Qwen3 (4B, 8B), T-lite-it-1.0 and T-lite-it-2.1; non-commercial research licence for Qwen2.5-3B-Instruct;
   Gemma Terms of Use with gated download for Gemma 3.
3. Formal citation available: Qwen2.5 (arXiv:2412.15115), Qwen3 (arXiv:2505.09388), Gemma 3 (arXiv:2503.19786). T-lite models have no paper,
   only model cards and Habr posts.
4. Official Q4_K_M from the model's own publisher: Qwen2.5-7B-Instruct (split in two parts), Qwen2.5-3B-Instruct, Qwen3-4B/8B, T-lite-it-2.1.
   Not available officially: T-lite-it-1.0 (Q8_0 only, 8.10 GB), Gemma 3 (Google gives QAT Q4_0; Q4_K_M comes from ggml-org).
5. Russian explicitly stated: Qwen2.5 (Russian named among 29+ languages), T-lite-it-1.0 and 2.1 (Russian-specialised). Qwen3 and Gemma 3 state
   "100+" and "over 140" languages without naming Russian on the card.
