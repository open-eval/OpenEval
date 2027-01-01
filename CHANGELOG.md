# OpenEval Schema Changelog


## [v1.0.0] 12/29/2026

### Changed

- `item_metadata.contributor.name`, `email`, and `affiliation` are now required non-empty strings.
- `item_metadata.source.paper_url` and `dataset_url` are now required strings. Use an empty string when a URL is unavailable.
- `item_metadata.source.benchmark_tags` is now a non-empty list of strings.
- `item_content.input` and `item_content.references` are now objects rather than lists. Use an empty object for `references` when no reference is available.
- `responses[].model.size` is now required; use an empty string when the size is unknown.
- `responses[].item_adaptation.demonstrations` is now required as a list of strings; use an empty list when no demonstrations were provided.
- `responses[].response_content` is now an object with `type` and `content` fields. Use `type: "string"` for text output, `type: "object"` for dictionaries, `type: "array"` for lists, or `type: "ATIF_v2.0_records"` for agent trajectories represented as ATIF v2 records.

### Notes

- `benchmark_tags` describe the benchmark's intended capabilities and constructs and are therefore required to be non-empty. We encourage contributors to provide these tags and may refine them to ensure consistency with OpenEval's tagging guidelines.
- Some fields are required even when their values are unavailable. In such cases, use an empty string, list, or object as specified by the schema.
- As of Dec 28, 2026, each benchmark's `input` list had only one element, and 44/45 archived benchmarks had only one `references` element and one `response_content` element. These observations motivated converting the fields from lists to objects.
- The new `response_content` object makes the output format explicit while allowing `content` to hold text, structured output, or agent trajectories.
- **Contributors of agent evaluation data** are encouraged to convert their agent trajectories to [ATIF v2 trajectories](https://atif.harborframework.com/spec/v2.0#document-types) (`.atif.jsonl`) and include the resulting json records in `response_content.content`. An ATIF-v2-to-OpenEval adapter is under active development to facilitate agent evaluation data contributions and interoperability with Harbor. 
- All existing OpenEval data will soon be reformatted to conform to schema v1.0.0.
