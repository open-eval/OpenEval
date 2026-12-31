"""Unit tests for the OpenEval v1.0.0 schema validator and CLI."""

import contextlib
import copy
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

import validator  # noqa: E402


def _load_valid_example() -> dict:
    with open(
        os.path.join(REPO_ROOT, "item_examples.json"), encoding="utf-8"
    ) as example_file:
        return json.load(example_file)


class TestHelpers(unittest.TestCase):
    def test_parse_constraints_standard_and_nested(self) -> None:
        self.assertEqual(
            validator._parse_constraints("[str | non-empty] NAME"),
            ["str", "non-empty"],
        )
        self.assertEqual(
            validator._parse_constraints("[list[str,dict] | non-empty] INPUT"),
            ["list[str,dict]", "non-empty"],
        )
        self.assertEqual(
            validator._parse_constraints("[int,float,bool | non-empty] SCORE"),
            ["int,float,bool", "non-empty"],
        )
        self.assertEqual(
            validator._parse_constraints("[str] DESCRIPTION WITHOUT PRESENCE"),
            ["str", "required"],
        )
        self.assertEqual(
            validator._parse_constraints("NO BRACKETS"),
            ["str", "required"],
        )

    def test_parse_constraints_ignores_later_brackets_in_description(self) -> None:
        self.assertEqual(
            validator._parse_constraints("[list[str] | required] SEE [1]"),
            ["list[str]", "required"],
        )
        self.assertEqual(
            validator._parse_constraints("[str | non-empty] TAG [OPTIONAL NOTE]"),
            ["str", "non-empty"],
        )

    def test_type_ok_rejects_bool_for_int_and_float(self) -> None:
        self.assertFalse(validator._type_ok(True, "int"))
        self.assertFalse(validator._type_ok(False, "int"))
        self.assertFalse(validator._type_ok(True, "float"))
        self.assertFalse(validator._type_ok(False, "float"))
        self.assertTrue(validator._type_ok(True, "bool"))
        self.assertTrue(validator._type_ok(False, "bool"))
        self.assertTrue(validator._type_ok(True, "int,float,bool"))
        self.assertTrue(validator._type_ok(False, "int,float,bool"))

    def test_type_ok_numeric_and_container_types(self) -> None:
        self.assertTrue(validator._type_ok(0, "int"))
        self.assertTrue(validator._type_ok(42, "int"))
        self.assertFalse(validator._type_ok(1.0, "int"))
        self.assertTrue(validator._type_ok(0, "float"))
        self.assertTrue(validator._type_ok(0.5, "float"))
        self.assertFalse(validator._type_ok(1, "bool"))
        self.assertFalse(validator._type_ok(0, "bool"))
        self.assertTrue(validator._type_ok("abc", "str"))
        self.assertTrue(validator._type_ok({"k": "v"}, "dict"))
        self.assertTrue(validator._type_ok([], "list[str]"))
        self.assertFalse(validator._type_ok("abc", "list[str]"))
        self.assertTrue(validator._type_ok(None, "any"))
        self.assertTrue(validator._type_ok([{"step_id": 1}], "any"))


class TestValidateEntry(unittest.TestCase):
    def setUp(self) -> None:
        self.item = _load_valid_example()

    def _assert_single_violation(
        self, entry: object, expected_field: str, expected_type: type
    ) -> None:
        is_valid, violations = validator.validate_entry(entry)  # type: ignore[arg-type]
        self.assertFalse(is_valid)
        self.assertEqual(len(violations), 1, f"Unexpected violations: {violations}")
        self.assertEqual(violations[0]["field"], expected_field)
        self.assertIs(violations[0]["violation_type"], expected_type)

    def test_bundled_example_is_valid(self) -> None:
        is_valid, violations = validator.validate_entry(self.item)
        self.assertTrue(is_valid)
        self.assertEqual(violations, [])

    def test_auto_fields_may_be_omitted(self) -> None:
        del self.item["item_id"]
        del self.item["schema_version"]
        del self.item["item_metadata"]["ingestion_time"]
        del self.item["responses"][0]["response_id"]
        is_valid, violations = validator.validate_entry(self.item)
        self.assertTrue(is_valid, violations)

    def test_non_dict_root_fails_with_type_error(self) -> None:
        for bad_root in (None, [], "string", 123):
            with self.subTest(bad_root=bad_root):
                self._assert_single_violation(bad_root, "/", TypeError)

    def test_contributor_fields_non_empty(self) -> None:
        for key in ("name", "email", "affiliation"):
            with self.subTest(key=key, case="empty"):
                item = copy.deepcopy(self.item)
                item["item_metadata"]["contributor"][key] = ""
                self._assert_single_violation(
                    item, f"item_metadata.contributor.{key}", ValueError
                )
            with self.subTest(key=key, case="none"):
                item = copy.deepcopy(self.item)
                item["item_metadata"]["contributor"][key] = None
                self._assert_single_violation(
                    item, f"item_metadata.contributor.{key}", ValueError
                )
            with self.subTest(key=key, case="missing"):
                item = copy.deepcopy(self.item)
                del item["item_metadata"]["contributor"][key]
                self._assert_single_violation(
                    item, f"item_metadata.contributor.{key}", KeyError
                )
            with self.subTest(key=key, case="wrong_empty_type"):
                item = copy.deepcopy(self.item)
                item["item_metadata"]["contributor"][key] = []
                self._assert_single_violation(
                    item, f"item_metadata.contributor.{key}", TypeError
                )

    def test_source_required_and_non_empty_fields(self) -> None:
        # Empty strings are valid for required URL/version fields.
        for key in ("benchmark_version", "paper_url", "dataset_url"):
            item = copy.deepcopy(self.item)
            item["item_metadata"]["source"][key] = ""
            is_valid, violations = validator.validate_entry(item)
            self.assertTrue(is_valid, f"{key}='' failed: {violations}")

        # Missing required field fails with KeyError.
        item = copy.deepcopy(self.item)
        del item["item_metadata"]["source"]["paper_url"]
        self._assert_single_violation(
            item, "item_metadata.source.paper_url", KeyError
        )

        # benchmark_tags must be a non-empty list[str].
        item = copy.deepcopy(self.item)
        item["item_metadata"]["source"]["benchmark_tags"] = []
        self._assert_single_violation(
            item, "item_metadata.source.benchmark_tags", ValueError
        )

        item = copy.deepcopy(self.item)
        item["item_metadata"]["source"]["benchmark_tags"] = ""
        self._assert_single_violation(
            item, "item_metadata.source.benchmark_tags", TypeError
        )

        item = copy.deepcopy(self.item)
        item["item_metadata"]["source"]["benchmark_tags"] = ["valid", 123]
        self._assert_single_violation(
            item, "item_metadata.source.benchmark_tags[1]", TypeError
        )

    def test_item_content_input_and_references(self) -> None:
        # input is [dict | non-empty]
        item = copy.deepcopy(self.item)
        item["item_content"]["input"] = {}
        self._assert_single_violation(item, "item_content.input", ValueError)

        # v0 list format (even empty list) should report TypeError, not ValueError.
        item = copy.deepcopy(self.item)
        item["item_content"]["input"] = []
        self._assert_single_violation(item, "item_content.input", TypeError)

        # references is [dict | required]: empty dict is valid, list is TypeError.
        item = copy.deepcopy(self.item)
        item["item_content"]["references"] = {}
        is_valid, violations = validator.validate_entry(item)
        self.assertTrue(is_valid, violations)

        item = copy.deepcopy(self.item)
        item["item_content"]["references"] = []
        self._assert_single_violation(item, "item_content.references", TypeError)

    def test_responses_non_empty_and_element_shape(self) -> None:
        item = copy.deepcopy(self.item)
        item["responses"] = []
        self._assert_single_violation(item, "responses", ValueError)

        item = copy.deepcopy(self.item)
        item["responses"] = ["not-a-dict"]
        self._assert_single_violation(item, "responses[0]", TypeError)

    def test_response_contributor_optional_dict(self) -> None:
        # Omitted by default in item_examples.json.
        self.assertNotIn("response_contributor", self.item["responses"][0])

        # Empty or partially populated dict is valid.
        for contributor in (
            {},
            {"name": "Alice"},
            {"name": "Alice", "email": None, "affiliation": "JHU"},
        ):
            with self.subTest(contributor=contributor):
                item = copy.deepcopy(self.item)
                item["responses"][0]["response_contributor"] = contributor
                is_valid, violations = validator.validate_entry(item)
                self.assertTrue(is_valid, violations)

        # Wrong subfield type fails with TypeError.
        item = copy.deepcopy(self.item)
        item["responses"][0]["response_contributor"] = {"name": 123}
        self._assert_single_violation(
            item, "responses[0].response_contributor.name", TypeError
        )

        # Non-dict value (including null) fails with TypeError.
        item = copy.deepcopy(self.item)
        item["responses"][0]["response_contributor"] = None
        self._assert_single_violation(
            item, "responses[0].response_contributor", TypeError
        )

    def test_generation_parameters_type_strictness(self) -> None:
        gen = self.item["responses"][0]["model"]["model_adaptation"][
            "generation_parameters"
        ]
        gen.update(
            {
                "temperature": 0,
                "do_sample": False,
                "top_k": 50,
                "top_p": 0.95,
                "max_tokens": 1024,
            }
        )
        is_valid, violations = validator.validate_entry(self.item)
        self.assertTrue(is_valid, violations)

        # Booleans must be rejected for int and float fields.
        for param, bad_val in (
            ("top_k", True),
            ("top_k", False),
            ("max_tokens", True),
            ("max_tokens", False),
            ("temperature", True),
            ("top_p", False),
            ("do_sample", 1),
            ("top_k", 1.5),
        ):
            with self.subTest(param=param, bad_val=bad_val):
                item = copy.deepcopy(self.item)
                item["responses"][0]["model"]["model_adaptation"][
                    "generation_parameters"
                ][param] = bad_val
                self._assert_single_violation(
                    item,
                    f"responses[0].model.model_adaptation.generation_parameters.{param}",
                    TypeError,
                )

    def test_item_adaptation_request_input_and_demonstrations(self) -> None:
        # Both str and dict elements are allowed in request_input.
        item = copy.deepcopy(self.item)
        item["responses"][0]["item_adaptation"]["request_input"] = [
            "plain prompt",
            {"type": "image", "content": "n/a"},
        ]
        is_valid, violations = validator.validate_entry(item)
        self.assertTrue(is_valid, violations)

        # Empty list -> ValueError; wrong empty type -> TypeError; bad element -> TypeError.
        item = copy.deepcopy(self.item)
        item["responses"][0]["item_adaptation"]["request_input"] = []
        self._assert_single_violation(
            item, "responses[0].item_adaptation.request_input", ValueError
        )

        item = copy.deepcopy(self.item)
        item["responses"][0]["item_adaptation"]["request_input"] = {}
        self._assert_single_violation(
            item, "responses[0].item_adaptation.request_input", TypeError
        )

        item = copy.deepcopy(self.item)
        item["responses"][0]["item_adaptation"]["request_input"] = ["ok", 42]
        self._assert_single_violation(
            item, "responses[0].item_adaptation.request_input[1]", TypeError
        )

        # demonstrations: required list[str]
        item = copy.deepcopy(self.item)
        item["responses"][0]["item_adaptation"]["demonstrations"] = ["shot 1", "shot 2"]
        is_valid, violations = validator.validate_entry(item)
        self.assertTrue(is_valid, violations)

        item = copy.deepcopy(self.item)
        item["responses"][0]["item_adaptation"]["demonstrations"] = [123]
        self._assert_single_violation(
            item, "responses[0].item_adaptation.demonstrations[0]", TypeError
        )

    def test_response_content_variants(self) -> None:
        valid_variants = [
            {"type": "text", "content": ""},
            {"type": "text", "content": None},
            {"type": "object", "content": {"answer": "B", "confidence": 0.9}},
            {
                "type": "ATIF_v2.0_records",
                "content": [{"step_id": 1, "source": "agent", "message": "done"}],
            },
        ]
        for variant in valid_variants:
            with self.subTest(variant=variant):
                item = copy.deepcopy(self.item)
                item["responses"][0]["response_content"] = variant
                is_valid, violations = validator.validate_entry(item)
                self.assertTrue(is_valid, violations)

        # Empty type fails with ValueError; missing content fails with KeyError.
        item = copy.deepcopy(self.item)
        item["responses"][0]["response_content"] = {"type": "", "content": "B"}
        self._assert_single_violation(
            item, "responses[0].response_content.type", ValueError
        )

        item = copy.deepcopy(self.item)
        item["responses"][0]["response_content"] = {"type": "text"}
        self._assert_single_violation(
            item, "responses[0].response_content.content", KeyError
        )

    def test_scores_and_value_types(self) -> None:
        # Empty scores list fails with ValueError.
        item = copy.deepcopy(self.item)
        item["responses"][0]["scores"] = []
        self._assert_single_violation(item, "responses[0].scores", ValueError)

        # int, float, and bool score values (including 0, 0.0, False) are valid.
        for score_value in (0, 1, -1, 0.0, 0.875, True, False):
            with self.subTest(score_value=score_value):
                item = copy.deepcopy(self.item)
                item["responses"][0]["scores"][0]["value"] = score_value
                is_valid, violations = validator.validate_entry(item)
                self.assertTrue(is_valid, violations)

        # None -> ValueError; wrong types (including empty str/list/dict) -> TypeError.
        item = copy.deepcopy(self.item)
        item["responses"][0]["scores"][0]["value"] = None
        self._assert_single_violation(
            item, "responses[0].scores[0].value", ValueError
        )

        for bad_value in ("", "1", [], {}):
            with self.subTest(bad_value=bad_value):
                item = copy.deepcopy(self.item)
                item["responses"][0]["scores"][0]["value"] = bad_value
                self._assert_single_violation(
                    item, "responses[0].scores[0].value", TypeError
                )

    def test_model_size_tools_external_resources_and_extra_artifacts(self) -> None:
        # model.size is [str | required]: empty string and None are valid; missing is KeyError.
        for valid_size in ("", "70B", None):
            item = copy.deepcopy(self.item)
            item["responses"][0]["model"]["size"] = valid_size
            is_valid, violations = validator.validate_entry(item)
            self.assertTrue(is_valid, violations)

        item = copy.deepcopy(self.item)
        del item["responses"][0]["model"]["size"]
        self._assert_single_violation(item, "responses[0].model.size", KeyError)

        # tools, external_resources, and metric.extra_artifacts allow empty or structured lists.
        item = copy.deepcopy(self.item)
        item["responses"][0]["model"]["model_adaptation"]["tools"] = [
            {"type": "python", "content": {"timeout_s": 30}}
        ]
        item["responses"][0]["item_adaptation"]["external_resources"] = [
            {"type": "document", "content": "context text"}
        ]
        item["responses"][0]["scores"][0]["metric"]["models"] = ["gpt-4o"]
        item["responses"][0]["scores"][0]["metric"]["extra_artifacts"] = [
            {"type": "rubric", "content": {"max_score": 5}}
        ]
        is_valid, violations = validator.validate_entry(item)
        self.assertTrue(is_valid, violations)

        # Missing required key inside tools entry fails with KeyError.
        item = copy.deepcopy(self.item)
        item["responses"][0]["model"]["model_adaptation"]["tools"] = [
            {"type": "search"}
        ]
        self._assert_single_violation(
            item, "responses[0].model.model_adaptation.tools[0].content", KeyError
        )

        # Invalid element in metric.models fails with TypeError.
        item = copy.deepcopy(self.item)
        item["responses"][0]["scores"][0]["metric"]["models"] = [123]
        self._assert_single_violation(
            item, "responses[0].scores[0].metric.models[0]", TypeError
        )

    def test_optional_list_inner_element_validation(self) -> None:
        schema = {"tags": "[list[str] | optional] OPTIONAL TAGS"}
        violations: list[dict] = []
        validator._validate({"tags": ["ok", 42]}, schema, violations)
        self.assertEqual(len(violations), 1)
        self.assertEqual(violations[0]["field"], "tags[1]")
        self.assertIs(violations[0]["violation_type"], TypeError)

    def test_string_template_list_in_non_empty_keys_reports_single_violation(self) -> None:
        schema = {"scores": ["[str | non-empty] SCORE LABEL"]}
        violations: list[dict] = []
        validator._validate({"scores": []}, schema, violations)
        self.assertEqual(len(violations), 1)
        self.assertEqual(violations[0]["field"], "scores")
        self.assertIs(violations[0]["violation_type"], ValueError)


class TestCLI(unittest.TestCase):
    def setUp(self) -> None:
        self.valid_item = _load_valid_example()

    def _run_main(self, argv: list[str]) -> tuple[int, str, str]:
        stdout_buf = io.StringIO()
        stderr_buf = io.StringIO()
        with (
            contextlib.redirect_stdout(stdout_buf),
            contextlib.redirect_stderr(stderr_buf),
        ):
            code = validator.main(argv)
        return code, stdout_buf.getvalue(), stderr_buf.getvalue()

    def test_default_cli_validates_bundled_examples(self) -> None:
        code, stdout, stderr = self._run_main([])
        self.assertEqual(code, 0)
        self.assertIn("0/1 items invalid", stdout)
        self.assertEqual(stderr, "")

    def test_valid_json_list_and_jsonl_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            json_path = os.path.join(tmpdir, "items.json")
            jsonl_path = os.path.join(tmpdir, "ITEMS.JSONL")
            with open(json_path, "w", encoding="utf-8") as f:
                json.dump([self.valid_item, self.valid_item], f)
            with open(jsonl_path, "w", encoding="utf-8") as f:
                f.write(json.dumps(self.valid_item) + "\n\n")
                f.write(json.dumps(self.valid_item) + "\n")

            code, stdout, stderr = self._run_main([json_path, jsonl_path])
            self.assertEqual(code, 0)
            self.assertIn("0/4 items invalid", stdout)
            self.assertEqual(stderr, "")

    def test_invalid_jsonl_and_malformed_json_line_continue_validating(self) -> None:
        bad_item = copy.deepcopy(self.valid_item)
        bad_item["responses"][0]["scores"] = []

        with tempfile.TemporaryDirectory() as tmpdir:
            jsonl_path = os.path.join(tmpdir, "mixed.jsonl")
            with open(jsonl_path, "w", encoding="utf-8") as f:
                f.write(json.dumps(self.valid_item) + "\n")  # line 1: valid
                f.write("{not valid json\n")  # line 2: malformed JSON
                f.write("\n")  # line 3: blank
                f.write(json.dumps(bad_item) + "\n")  # line 4: schema invalid

            code, stdout, stderr = self._run_main([jsonl_path])
            self.assertEqual(code, 1)
            self.assertIn("line 2", stderr)
            self.assertIn("invalid JSON", stderr)
            self.assertIn("line 4", stdout)
            self.assertIn("responses[0].scores", stdout)
            self.assertIn("2/3 items invalid", stdout)

    def test_quiet_flag_suppresses_violation_details(self) -> None:
        bad_item = copy.deepcopy(self.valid_item)
        del bad_item["item_content"]["input"]

        with tempfile.TemporaryDirectory() as tmpdir:
            json_path = os.path.join(tmpdir, "bad.json")
            with open(json_path, "w", encoding="utf-8") as f:
                json.dump(bad_item, f)

            code, stdout, stderr = self._run_main(["--quiet", json_path])
            self.assertEqual(code, 1)
            self.assertNotIn("item_content.input", stdout)
            self.assertIn("1/1 items invalid", stdout)
            self.assertEqual(stderr, "")

    def test_missing_and_malformed_json_files_return_nonzero(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            missing_path = os.path.join(tmpdir, "does_not_exist.json")
            broken_path = os.path.join(tmpdir, "broken.json")
            good_path = os.path.join(tmpdir, "good.json")
            with open(broken_path, "w", encoding="utf-8") as f:
                f.write("{broken")
            with open(good_path, "w", encoding="utf-8") as f:
                json.dump(self.valid_item, f)

            code, stdout, stderr = self._run_main([missing_path, broken_path, good_path])
            self.assertEqual(code, 1)
            self.assertIn(missing_path, stderr)
            self.assertIn(broken_path, stderr)
            self.assertIn("0/1 items invalid, 2 file error(s)", stdout)

    def test_empty_and_non_dict_json_inputs(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            empty_json = os.path.join(tmpdir, "empty.json")
            empty_jsonl = os.path.join(tmpdir, "empty.jsonl")
            scalar_json = os.path.join(tmpdir, "scalar.json")
            with open(empty_json, "w", encoding="utf-8") as f:
                f.write("[]")
            with open(empty_jsonl, "w", encoding="utf-8") as f:
                f.write("\n  \n")
            with open(scalar_json, "w", encoding="utf-8") as f:
                f.write('"not an object"')

            code, stdout, stderr = self._run_main([empty_json, empty_jsonl])
            self.assertEqual(code, 0)
            self.assertIn("0/0 items invalid", stdout)
            self.assertEqual(stderr, "")

            code, stdout, stderr = self._run_main([scalar_json])
            self.assertEqual(code, 1)
            self.assertIn("1/1 items invalid", stdout)
            self.assertEqual(stderr, "")

    def test_subprocess_exit_codes(self) -> None:
        validator_script = os.path.join(REPO_ROOT, "validator.py")
        valid_run = subprocess.run(
            [sys.executable, validator_script],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(valid_run.returncode, 0, valid_run.stderr)

        bad_item = copy.deepcopy(self.valid_item)
        bad_item["item_content"]["input"] = {}
        with tempfile.TemporaryDirectory() as tmpdir:
            bad_path = os.path.join(tmpdir, "invalid.json")
            with open(bad_path, "w", encoding="utf-8") as f:
                json.dump(bad_item, f)
            invalid_run = subprocess.run(
                [sys.executable, validator_script, bad_path],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(invalid_run.returncode, 1)
            self.assertIn("item_content.input", invalid_run.stdout)


if __name__ == "__main__":
    unittest.main()
