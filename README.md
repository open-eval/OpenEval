# OpenEval

A **community-driven, item-centered** data infrastructure toward **open science of AI evaluation**.
This GitHub repository is an official resource center for OpenEval, maintained by the [Open Eval Commons](https://huggingface.co/Open-Eval-Commons) project.

> [🌐 OpenEval Homepage](https://open-eval.com/)  |  [🤗 Hugging Face Dataset](https://huggingface.co/datasets/Open-Eval-Commons/OpenEval)

## AI Evaluation Requires Standardized Item-Level Data Releases

Our **position paper** has been accepted to the NeurIPS 2026 Position Paper Track! If you find our position, this repository, or OpenEval useful, please consider citing our paper:

```
@inproceedings{
    jiang2026item,
    title={{AI} Evaluation Should Require Standardized Item-Level Data Releases},
    author={Han Jiang and Susu Zhang and Dongyao Zhu and Yuzhuo Bai and Sang T. Truong and Xiaoyuan Yi and Sanmi Koyejo and Xing Xie and Ziang Xiao},
    booktitle={The Fortieth Annual Conference on Neural Information Processing Systems Position Paper Track},
    year={2026},
    url={https://openreview.net/forum?id=MTjR4BxEXy}
}
```


## About This Repository

1. **Browse the schema** — refer to [`item_schema.json`](item_schema.json) for the latest OpenEval schema (v1.0.0), including field requirements and descriptions. A detailed [Schema Reference](#-schema-reference-v100) is provided below.
2. **See our examples** — one example item (v1.0.0) is provided in [`item_examples.json`](item_examples.json). 
3. **Access full data** — all data are available in our [Hugging Face Dataset](https://huggingface.co/datasets/Open-Eval-Commons/OpenEval). 


## Contributing to OpenEval

Thank you for considering contributing your data to OpenEval!

1. **Convert** your evaluation results into the OpenEval schema according to [`item_schema.json`](item_schema.json). 
2. **Validate** your submission using [`validator.py`](validator.py) from the command line or via `validate_entry(entry)` in Python:
   ```bash
   python validator.py path/to/your_submission.jsonl
   ```
   Multiple `.json` / `.jsonl` files may be passed (defaults to `item_examples.json`); the CLI exits with `0` when all items pass and `1` when violations or parse errors are found. For programmatic use, `validate_entry` takes a JSON-formatted data entry as input and outputs:
   - Whether the entry passes validation
   - Which fields/keys need correction (if any)
   - The types of violations found
3. **Submit** your JSON or JSONL files via a pull request to our [Hugging Face dataset](https://huggingface.co/datasets/Open-Eval-Commons/OpenEval). On the dataset page, go to `Files and versions` → `+ Contribute` → `New pull request` → `On your machine`, name your PR branch, then click `Create PR branch`. Push your submissions to the `submissions/` directory on that branch. We will notify you throughout the review process.
4. **Integration** — once your submission passes review, we will integrate your data into our Hugging Face dataset and send you a confirmation regarding your contribution.

> If you need any further guidance or assistance, please don't hesitate to [open an issue](../../issues) or [email us](mailto:hjiang66@jh.edu,ziang.xiao@jhu.edu). We are more than happy to help!


## 📋 Schema Reference (v1.0.0)

Each OpenEval item is a self-contained JSON object capturing an evaluation instance, its experimental context, and all associated responses and scores. The schema is organized into four top-level fields:

| Field | Type | Requirement | Description |
|---|---|---|---|
| `item_id` | `str` | auto | Unique identifier for the item, generated automatically at ingestion. |
| `item_metadata` | `object` | required | Ingestion timestamp, contributor info, and benchmark provenance. |
| `item_content` | `object` | — | Original item content from the source benchmark. |
| `responses` | `list[object]` | non-empty | Response(s) produced by model(s) for this item, with scores. |

> **Requirement levels:** `auto` = populated automatically (do not fill); `required` = must be provided; `non-empty` = must be provided and non-empty; `optional` = may be omitted.

---

### `item_metadata`

Top-level metadata attached to an item upon ingestion.

| Field | Type | Requirement | Description |
|---|---|---|---|
| `ingestion_time` | `str` | auto | Timestamp of when the item was ingested (ISO 8601 format). |
| `contributor.name` | `str` | non-empty | Name of the contributor(s), comma-separated. |
| `contributor.email` | `str` | non-empty | Email address of the contributor(s). |
| `contributor.affiliation` | `str` | non-empty | Institutional or organizational affiliation of the contributor(s). |
| `source.benchmark_name` | `str` | non-empty | Name of the benchmark or dataset this item originates from. |
| `source.benchmark_version` | `str` | required | Version identifier of the benchmark or dataset; use an empty string if no version is specified. |
| `source.paper_url` | `str` | required | URL to the paper introducing or describing the benchmark; use an empty string if unavailable. |
| `source.dataset_url` | `str` | required | URL to the benchmark dataset; use an empty string if unavailable. |
| `source.benchmark_tags` | `list[str]` | non-empty | Tags or keywords associated with the benchmark. |
| `source.benchmark_license` | `str` | non-empty | License under which the benchmark is distributed. |

---

### `item_content`

The original content of the evaluation item as it appears in the source benchmark, before any model-specific adaptation.

| Field | Type | Requirement | Description |
|---|---|---|---|
| `input` | `object` | non-empty | Content of the item — e.g., a question, a dialogue, or multiple-choice options. |
| `references` | `object` | required | Reference answers or artifacts used by the evaluation metric. Use an empty object if references are unavailable. |

---

### `responses[]`

An array of response objects, one per model run associated with this item.

| Field | Type | Requirement | Description |
|---|---|---|---|
| `response_id` | `str` | auto | Unique identifier for the response, auto-generated and prefixed with the parent `item_id`. |
| `model` | `object` | — | Identity and configuration of the respondent model. |
| `item_adaptation` | `object` | — | The adapted form of the item as actually presented to the model. |
| `response_contributor` | `object` | optional | Contributor for this response when different from the item contributor. |
| `response_content` | `object` | — | Response output, represented by a `type` and its `content`. |
| `scores` | `list[object]` | non-empty | Metric score(s) assigned to this response. |

#### `responses[].model`

| Field | Type | Requirement | Description |
|---|---|---|---|
| `model.name` | `str` | non-empty | Name of the respondent model (e.g., `"gpt-4o"`). |
| `model.size` | `str` | required | Parameter count or size label of the model; use an empty string if unknown. |

#### `responses[].response_contributor`

This object may be omitted when the item contributor also contributed the response.

| Field | Type | Requirement | Description |
|---|---|---|---|
| `response_contributor.name` | `str` | optional | Name of the response contributor. |
| `response_contributor.email` | `str` | optional | Email address of the response contributor. |
| `response_contributor.affiliation` | `str` | optional | Institutional or organizational affiliation of the response contributor. |

#### `responses[].model.model_adaptation`

Describes how the model was configured for this response.

| Field | Type | Requirement | Description |
|---|---|---|---|
| `model_adaptation.system_instruction` | `str` | required | System instruction or system prompt used to configure the model. |
| `model_adaptation.generation_parameters.temperature` | `float` | required | Sampling temperature used during generation. |
| `model_adaptation.generation_parameters.do_sample` | `bool` | required | Whether sampling was used; `false` indicates greedy decoding. |
| `model_adaptation.generation_parameters.top_k` | `int` | required | Top-*k* value used for generation. |
| `model_adaptation.generation_parameters.top_p` | `float` | required | Top-*p* (nucleus sampling) value used for generation. |
| `model_adaptation.generation_parameters.max_tokens` | `int` | required | Maximum number of tokens the model was allowed to generate. |
| `model_adaptation.tools` | `list[object]` | — | Tools made available to the model. Each entry has `type` (str, required) and `content` (any, required). |

#### `responses[].item_adaptation`

The item as concretely presented to the model, which may differ from `item_content` due to prompt formatting, few-shot examples, or external resources.

| Field | Type | Requirement | Description |
|---|---|---|---|
| `item_adaptation.request_input` | `list[str\|object]` | non-empty | Actual input provided to the model — e.g., the formatted prompt with instructions. |
| `item_adaptation.demonstrations` | `list[str]` | required | Few-shot demonstrations or in-context examples provided along with the item; use an empty list when there are none. |
| `item_adaptation.external_resources` | `list[object]` | — | External resources from the test environment (e.g., retrieved documents). Each entry has `type` (str, required) and `content` (any, required). |

#### `responses[].response_content`

| Field | Type | Requirement | Description |
|---|---|---|---|
| `response_content.type` | `str` | non-empty | Response representation, such as `"text"`, `"object"`, or `"ATIF_v2.0_records"`. |
| `response_content.content` | `any` | required | The model's response. Empty values are allowed when the model returned no content. |

#### `responses[].scores[]`

Each score object pairs an evaluation metric with its computed value.

| Field | Type | Requirement | Description |
|---|---|---|---|
| `scores[].metric.name` | `str` | non-empty | Name of the evaluation metric (e.g., `"ROUGE-L"`, `"GPT-4 Judge"`). |
| `scores[].metric.models` | `list[str]` | required | Model(s) or algorithm(s) used to compute the metric, if applicable. |
| `scores[].metric.extra_artifacts` | `list[object]` | — | Additional artifacts used for scoring (e.g., rubrics). Each entry has `type` (str, required) and `content` (any, required). |
| `scores[].value` | `int\|float\|bool` | non-empty | Numeric or boolean value of the metric score for this response. |

---

### Notes on HF Storage Adaptation

When data is pushed to the Hugging Face dataset, the schema undergoes three adaptations:

**1. Table split.** The data are split into three tables for storage efficiency:

| Table | Indexed by | Description |
|---|---|---|
| `bench` | `benchmark_name` | One entry per source benchmark. |
| `item` | `item_id` | One entry per evaluation item; includes `source.benchmark_name` for joining with `bench`. |
| `response` | `response_id` | One entry per model response; `response_id` is prefixed with the corresponding `item_id` for joining with `item`. |

**2. JSON stringification.** Fields that are polymorphic (`str | object`) or structurally complex are serialized to JSON strings to satisfy the Parquet column schema. When reading from the dataset, these fields must be parsed back with `json.loads()`. Affected fields:

| Field | Stored as |
|---|---|
| `item_content.input` | Dictionary serialized with `json.dumps()` |
| `item_content.references` | Dictionary serialized with `json.dumps()` |
| `model.model_adaptation.generation_parameters` | Single JSON string (entire object) |
| `model.model_adaptation.tools[].content` | Non-string values → `json.dumps()` |
| `item_adaptation.request_input[]` | `str` elements kept as-is; object elements → `json.dumps()` |
| `item_adaptation.external_resources[].content` | Non-string values → `json.dumps()` |
| `response_content.content` | Non-string values → `json.dumps()`; strings kept as-is |
| `scores[].metric.extra_artifacts[].content` | Non-string values → `json.dumps()` |

**3. Float conversion.** `scores[].value` is cast to `float64` regardless of its original type (`int`, `float`, or `bool`) to satisfy the Parquet column schema.

