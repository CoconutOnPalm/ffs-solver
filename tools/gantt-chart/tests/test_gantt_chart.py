from __future__ import annotations

import json
import tempfile
import unittest
import xml.etree.ElementTree as ET
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path

from gantt_chart.cli import main
from gantt_chart.parse import ScheduleFormatError, load_schedule, schedule_from_mapping
from gantt_chart.render import write_svg


def sample_data() -> dict[str, object]:
    return {
        "environment": {
            "job-count": 1,
            "stages": [
                {"name": "Stage 1", "machines": [{"name": "M1", "index": 0}]}
            ],
        },
        "schedule": [
            {
                "stage": "Stage 1",
                "tasks": [
                    {
                        "index": 0,
                        "name": 'Job "A"',
                        "machine": "M1",
                        "setup-start": 1.0,
                        "start": 3.0,
                        "finish": 8.0,
                        "s": 2.0,
                        "p": 5.0,
                        "critical": True,
                    }
                ],
            }
        ],
    }


class ScheduleParserTests(unittest.TestCase):
    def test_processing_boundary_comes_from_finish_and_processing_time(self) -> None:
        schedule = schedule_from_mapping(sample_data())
        task = schedule.tasks[0]
        self.assertEqual(task.job_index, 0)
        self.assertEqual(task.processing_start, 3.0)
        self.assertEqual(task.visible_setup_start, 1.0)
        self.assertEqual(task.source_start, 2.0)
        self.assertTrue(task.critical)

    def test_reads_family_ids_from_environment_job_tasks(self) -> None:
        data = sample_data()
        data["environment"]["jobs"] = [  # type: ignore[index]
            {
                "tasks": [
                    {"stage-index": 0, "family-id": 42},
                ]
            }
        ]

        schedule = schedule_from_mapping(data)

        self.assertEqual(schedule.tasks[0].family_id, 42)

    def test_family_sentinels_do_not_assign_a_family(self) -> None:
        for family_id in (-1, (1 << 64) - 1):
            with self.subTest(family_id=family_id):
                data = sample_data()
                data["environment"]["jobs"] = [  # type: ignore[index]
                    {"tasks": [{"stage-index": 0, "family-id": family_id}]}
                ]

                schedule = schedule_from_mapping(data)

                self.assertIsNone(schedule.tasks[0].family_id)

    def test_reads_negative_signed_representations_as_unsigned_family_ids(self) -> None:
        for encoded, expected in ((-2, (1 << 64) - 2), (-(1 << 63), 1 << 63)):
            with self.subTest(encoded=encoded):
                data = sample_data()
                data["environment"]["jobs"] = [  # type: ignore[index]
                    {"tasks": [{"stage-index": 0, "family-id": encoded}]}
                ]

                schedule = schedule_from_mapping(data)

                self.assertEqual(schedule.tasks[0].family_id, expected)

    def test_rejects_family_ids_outside_uint64_or_int64_ranges(self) -> None:
        for family_id in (-(1 << 63) - 1, 1 << 64):
            with self.subTest(family_id=family_id):
                data = sample_data()
                data["environment"]["jobs"] = [  # type: ignore[index]
                    {"tasks": [{"stage-index": 0, "family-id": family_id}]}
                ]

                with self.assertRaises(ScheduleFormatError):
                    schedule_from_mapping(data)

    def test_rejects_setup_start_after_processing_begins(self) -> None:
        data = sample_data()
        data["schedule"][0]["tasks"][0]["setup-start"] = 5.0  # type: ignore[index]
        with self.assertRaises(ScheduleFormatError) as error:
            schedule_from_mapping(data)
        message = str(error.exception)
        self.assertIn("2 time units after", message)
        self.assertIn("setup-start 5", message)
        self.assertIn("processing start 3", message)
        self.assertIn("stage 'Stage 1'", message)
        self.assertIn("job 'Job \"A\"' [index 0]", message)
        self.assertIn("machine 'M1'", message)

    def test_accepts_rounded_dump_times_when_explicit_start_matches(self) -> None:
        data = sample_data()
        task = data["schedule"][0]["tasks"][0]  # type: ignore[index]
        task["setup-start"] = 55580.356172108637
        task["start"] = 55580.356172108637
        task["finish"] = 59934.824542206014
        task["s"] = 0.0
        task["p"] = 4354.4683700973801

        schedule = schedule_from_mapping(data)

        self.assertAlmostEqual(
            schedule.tasks[0].processing_start, 55580.356172108637, places=10
        )

    def test_reports_start_after_processing_interval_with_actual_values(self) -> None:
        data = sample_data()
        data["schedule"][0]["tasks"][0]["start"] = 4.0  # type: ignore[index]

        with self.assertRaises(ScheduleFormatError) as error:
            schedule_from_mapping(data)

        message = str(error.exception)
        self.assertIn("start 4 is 1 time unit after", message)
        self.assertIn("processing interval begins at finish - p = 3", message)
        self.assertIn("stage 'Stage 1'", message)
        self.assertIn("job 'Job \"A\"' [index 0]", message)

    def test_reports_setup_duration_mismatch_with_actual_values(self) -> None:
        data = sample_data()
        data["schedule"][0]["tasks"][0]["s"] = 1.0  # type: ignore[index]

        with self.assertRaises(ScheduleFormatError) as error:
            schedule_from_mapping(data)

        message = str(error.exception)
        self.assertIn("declared setup duration s=1", message)
        self.assertIn("interval [1, 3]", message)
        self.assertIn("duration is 2", message)
        self.assertIn("1 time unit longer", message)

    def test_reports_wrong_field_type_and_received_value(self) -> None:
        data = sample_data()
        data["schedule"][0]["tasks"][0]["finish"] = "eight"  # type: ignore[index]

        with self.assertRaises(ScheduleFormatError) as error:
            schedule_from_mapping(data)

        self.assertIn("schedule[0].tasks[0].finish", str(error.exception))
        self.assertIn("str 'eight'", str(error.exception))

    def test_reports_job_index_outside_declared_range(self) -> None:
        data = sample_data()
        data["schedule"][0]["tasks"][0]["index"] = 1  # type: ignore[index]

        with self.assertRaises(ScheduleFormatError) as error:
            schedule_from_mapping(data)

        message = str(error.exception)
        self.assertIn("job index 1 is outside the declared range [0, 1)", message)
        self.assertIn("stage 'Stage 1'", message)
        self.assertIn("machine 'M1'", message)

    def test_reports_undeclared_machine(self) -> None:
        data = sample_data()
        data["schedule"][0]["tasks"][0]["machine"] = "M2"  # type: ignore[index]

        with self.assertRaises(ScheduleFormatError) as error:
            schedule_from_mapping(data)

        self.assertIn("machine 'M2'", str(error.exception))
        self.assertIn("declared machines: M1", str(error.exception))

    def test_reports_duplicate_job_in_stage(self) -> None:
        data = sample_data()
        duplicate = data["schedule"][0]["tasks"][0].copy()  # type: ignore[index]
        data["schedule"][0]["tasks"].append(duplicate)  # type: ignore[index]

        with self.assertRaises(ScheduleFormatError) as error:
            schedule_from_mapping(data)

        self.assertIn("job appears more than once in stage 'Stage 1'", str(error.exception))
        self.assertIn("earlier task is at schedule[0].tasks[0]", str(error.exception))

    def test_loads_yaml_json_and_toml(self) -> None:
        data = sample_data()
        yaml_text = """
environment:
  job-count: 1
  stages:
    - name: Stage 1
      machines:
        - name: M1
schedule:
  - stage: Stage 1
    tasks:
      - index: 0
        machine: M1
        setup-start: 1
        start: 2
        finish: 8
        s: 2
        p: 5
        critical: true
"""
        json_text = json.dumps(data)
        toml_text = """
[environment]
job-count = 1

[[environment.stages]]
name = "Stage 1"
machines = [{ name = "M1", index = 0 }]

[[schedule]]
stage = "Stage 1"
tasks = [{ index = 0, name = "Job A", machine = "M1", setup-start = 1.0, start = 2.0, finish = 8.0, s = 2.0, p = 5.0, critical = true }]
"""
        with tempfile.TemporaryDirectory() as directory:
            for suffix, contents in (
                (".yaml", yaml_text),
                (".json", json_text),
                (".toml", toml_text),
            ):
                path = Path(directory) / f"schedule{suffix}"
                path.write_text(contents, encoding="utf-8")
                self.assertEqual(len(load_schedule(path).tasks), 1)


class SvgRendererTests(unittest.TestCase):
    def test_outputs_svg_with_setup_processing_critical_and_metadata(self) -> None:
        schedule = schedule_from_mapping(sample_data())
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "nested" / "schedule.svg"
            write_svg(schedule, output, interactive=True)
            root = ET.parse(output).getroot()
            ns = {"svg": "http://www.w3.org/2000/svg"}
            self.assertEqual(root.tag, "{http://www.w3.org/2000/svg}svg")
            self.assertEqual(
                len(root.findall(".//svg:rect[@class='task-setup']", ns)), 1
            )
            self.assertEqual(
                len(root.findall(".//svg:rect[@class='task-processing']", ns)), 1
            )
            backgrounds = root.findall(
                ".//svg:rect[@class='critical-background']", ns
            )
            self.assertEqual(len(backgrounds), 1)
            self.assertEqual(float(backgrounds[0].attrib["x"]), 164.0)
            self.assertEqual(float(backgrounds[0].attrib["width"]), 1244.0)
            self.assertEqual(float(backgrounds[0].attrib["height"]), 24.0)
            self.assertIn(
                ".critical-background{fill:#ff3158;fill-opacity:.22",
                output.read_text(encoding="utf-8"),
            )
            self.assertIn(
                ".critical-link{fill:none;stroke:#ff3158;stroke-width:2.400;",
                output.read_text(encoding="utf-8"),
            )
            setup_rect = root.find(".//svg:rect[@class='task-setup']", ns)
            self.assertIsNotNone(setup_rect)
            self.assertNotIn("stroke", setup_rect.attrib)
            task_rects = root.findall(".//svg:g[@class='task critical-task']/svg:rect", ns)
            self.assertTrue(task_rects)
            self.assertTrue(all("rx" not in rect.attrib for rect in task_rects))
            self.assertIsNotNone(root.find("svg:metadata[@id='schedule-data']", ns))
            self.assertIn("pointerover", output.read_text(encoding="utf-8"))

    def test_draws_one_inset_family_border_around_setup_and_processing(self) -> None:
        data = sample_data()
        data["environment"]["jobs"] = [  # type: ignore[index]
            {"tasks": [{"stage-index": 0, "family-id": 42}]}
        ]
        schedule = schedule_from_mapping(data)
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "family.svg"
            write_svg(schedule, output)
            root = ET.parse(output).getroot()
            ns = {"svg": "http://www.w3.org/2000/svg"}
            border = root.find(".//svg:rect[@class='task-family-border']", ns)
            setup = root.find(".//svg:rect[@class='task-setup']", ns)
            processing = root.find(".//svg:rect[@class='task-processing']", ns)

        self.assertIsNotNone(border)
        self.assertIsNotNone(setup)
        self.assertIsNotNone(processing)
        assert border is not None and setup is not None and processing is not None
        self.assertEqual(border.attrib["data-family"], "42")
        self.assertAlmostEqual(float(border.attrib["x"]), float(setup.attrib["x"]) + 1)
        self.assertAlmostEqual(
            float(border.attrib["x"]) + float(border.attrib["width"]) + 1,
            float(processing.attrib["x"]) + float(processing.attrib["width"]),
        )
        self.assertEqual(float(border.attrib["y"]), float(setup.attrib["y"]) + 1)
        self.assertEqual(float(border.attrib["stroke-width"]), 2.0)
        self.assertEqual(float(border.attrib["height"]), 14.0)
        self.assertNotEqual(border.attrib["stroke"], processing.attrib["fill"])
        self.assertNotEqual(border.attrib["stroke"], setup.attrib["fill"])
        processing_stroke = float(processing.attrib["stroke-width"])
        self.assertAlmostEqual(
            float(processing.attrib["x"]) - processing_stroke / 2,
            164 + (3 - 1) * 1244 / 7,
            places=2,
        )
        self.assertAlmostEqual(
            float(processing.attrib["width"]) + processing_stroke,
            5 * 1244 / 7,
            places=2,
        )
        self.assertAlmostEqual(
            float(processing.attrib["height"]) + processing_stroke,
            float(border.attrib["height"]) + 2,
        )
        self.assertIn("pointer-events:none", output.read_text(encoding="utf-8"))

    def test_does_not_draw_family_border_for_family_sentinels(self) -> None:
        for family_id in (-1, (1 << 64) - 1):
            with self.subTest(family_id=family_id):
                data = sample_data()
                data["environment"]["jobs"] = [  # type: ignore[index]
                    {"tasks": [{"stage-index": 0, "family-id": family_id}]}
                ]
                schedule = schedule_from_mapping(data)

                with tempfile.TemporaryDirectory() as directory:
                    output = Path(directory) / "no-family.svg"
                    write_svg(schedule, output)
                    root = ET.parse(output).getroot()

                self.assertIsNone(
                    root.find(
                        ".//{http://www.w3.org/2000/svg}rect"
                        "[@class='task-family-border']"
                    )
                )

    def test_warns_without_failing_when_successor_node_starts_early(self) -> None:
        data = sample_data()
        data["environment"]["stages"].append(  # type: ignore[index]
            {"name": "Stage 2", "machines": [{"name": "M2"}]}
        )
        data["environment"]["stage-count"] = 2  # type: ignore[index]
        data["schedule"].append(  # type: ignore[union-attr]
            {
                "stage": "Stage 2",
                "tasks": [
                    {
                        "index": 0,
                        "name": 'Job "A"',
                        "machine": "M2",
                        "setup-start": 0.5,
                        "start": 7.5,
                        "finish": 11.0,
                        "s": 7.5,
                        "p": 3.0,
                        "critical": False,
                    }
                ],
            }
        )

        with tempfile.TemporaryDirectory() as directory:
            input_path = Path(directory) / "schedule.json"
            output_path = Path(directory) / "schedule.svg"
            input_path.write_text(json.dumps(data), encoding="utf-8")
            stderr = StringIO()
            with redirect_stderr(stderr):
                result = main(["-i", str(input_path), "-o", str(output_path)])

        self.assertEqual(result, 0)
        self.assertTrue(output_path.exists())
        self.assertIn("gantt-chart: warning:", stderr.getvalue())
        self.assertIn("Stage 2", stderr.getvalue())
        self.assertIn("0.5 time units before", stderr.getvalue())
        self.assertIn("preceding stage 'Stage 1' finish 8", stderr.getvalue())

    def test_early_setup_before_valid_start_does_not_warn(self) -> None:
        data = sample_data()
        data["environment"]["stages"].append(  # type: ignore[index]
            {"name": "Stage 2", "machines": [{"name": "M2"}]}
        )
        data["environment"]["stage-count"] = 2  # type: ignore[index]
        data["schedule"].append(  # type: ignore[union-attr]
            {
                "stage": "Stage 2",
                "tasks": [
                    {
                        "index": 0,
                        "name": 'Job "A"',
                        "machine": "M2",
                        "setup-start": 0.5,
                        "start": 8.0,
                        "finish": 11.0,
                        "s": 7.5,
                        "p": 3.0,
                        "critical": False,
                    }
                ],
            }
        )

        with tempfile.TemporaryDirectory() as directory:
            input_path = Path(directory) / "schedule.json"
            output_path = Path(directory) / "schedule.svg"
            input_path.write_text(json.dumps(data), encoding="utf-8")
            stderr = StringIO()
            with redirect_stderr(stderr):
                result = main(["-i", str(input_path), "-o", str(output_path)])

        self.assertEqual(result, 0)
        self.assertNotIn("gantt-chart: warning:", stderr.getvalue())

    def test_does_not_render_zero_processing_time(self) -> None:
        data = sample_data()
        task = data["schedule"][0]["tasks"][0]  # type: ignore[index]
        task["finish"] = 3.0
        task["p"] = 0.0
        task["start"] = 2.0

        schedule = schedule_from_mapping(data)

        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "zero-processing.svg"
            write_svg(schedule, output)
            root = ET.parse(output).getroot()
            ns = {"svg": "http://www.w3.org/2000/svg"}

        self.assertIsNone(root.find(".//svg:rect[@class='task-processing']", ns))

    def test_draws_dotted_link_when_critical_path_descends_to_next_stage(self) -> None:
        data = sample_data()
        data["environment"]["stages"].append(  # type: ignore[index]
            {"name": "Stage 2", "machines": [{"name": "M2", "index": 0}]}
        )
        data["environment"]["stage-count"] = 2  # type: ignore[index]
        data["schedule"].append(  # type: ignore[union-attr]
            {
                "stage": "Stage 2",
                "tasks": [
                    {
                        "index": 0,
                        "name": 'Job "A"',
                        "machine": "M2",
                        "setup-start": 8.0,
                        "start": 8.0,
                        "finish": 14.0,
                        "s": 1.0,
                        "p": 5.0,
                        "critical": True,
                    }
                ],
            }
        )
        schedule = schedule_from_mapping(data)

        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "linked.svg"
            write_svg(schedule, output)
            root = ET.parse(output).getroot()
            ns = {"svg": "http://www.w3.org/2000/svg"}
            links = root.findall(".//svg:path[@class='critical-link']", ns)
            self.assertEqual(len(links), 1)
            self.assertEqual(links[0].attrib["data-job"], "0")
            self.assertEqual(links[0].attrib["data-from-stage"], "0")
            self.assertEqual(links[0].attrib["data-to-stage"], "1")
            path = links[0].attrib["d"]
            self.assertTrue(path.startswith("M 833.85 84.00"))
            self.assertTrue(path.endswith("L 929.54 132.00"))

    def test_critical_link_thickness_decreases_with_job_count(self) -> None:
        thin_data = sample_data()
        thin_data["environment"]["job-count"] = 100  # type: ignore[index]
        schedule = schedule_from_mapping(thin_data)

        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "many-jobs.svg"
            write_svg(schedule, output)
            content = output.read_text(encoding="utf-8")

        self.assertIn(
            ".critical-link{fill:none;stroke:#ff3158;stroke-width:0.350;",
            content,
        )

    def test_renders_more_than_two_thousand_jobs(self) -> None:
        job_count, stage_count = 2_001, 32
        stages = [
            {"name": f"Stage {stage}", "machines": [{"name": f"M{stage}"}]}
            for stage in range(stage_count)
        ]
        schedule_data = [
            {
                "stage": f"Stage {stage}",
                "tasks": [
                    {
                        "index": job,
                        "name": f"Job {job}",
                        "machine": f"M{stage}",
                        "setup-start": float(job * 2),
                        "start": float(job * 2),
                        "finish": float(job * 2 + 2),
                        "s": 0.0,
                        "p": 2.0,
                        "critical": job == 0,
                    }
                    for job in range(job_count)
                ],
            }
            for stage in range(stage_count)
        ]
        schedule = schedule_from_mapping(
            {
                "environment": {"job-count": job_count, "stages": stages},
                "schedule": schedule_data,
            }
        )
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "large.svg"
            write_svg(schedule, output)
            with output.open(encoding="utf-8") as svg:
                critical_task_count = sum(
                    'class="task critical-task"' in line for line in svg
                )
            self.assertEqual(critical_task_count, stage_count)
            self.assertEqual(len(schedule.tasks), job_count * stage_count)
            self.assertGreater(output.stat().st_size, 1_000_000)


if __name__ == "__main__":
    unittest.main()
