import json

from django.core.management.base import BaseCommand, CommandError

from research.exports import export_destination

from .artifacts import evaluate, prepare, verify_prepared
from .contracts import PipelineError
from .ingestion import load_dataset
from .splitting import PROTOCOLS, SplitPolicy


class PipelineCommand(BaseCommand):
    operation = ""

    def add_arguments(self, parser):
        parser.add_argument(
            "--source", required=True, help="Source directory under .research-exports."
        )
        if self.operation == "validate":
            parser.add_argument(
                "--source-export", help="Original export to verify a prepared --source against."
            )
            return
        parser.add_argument("--protocol", choices=PROTOCOLS, default="chronological")
        parser.add_argument("--validation-fraction", type=float, default=0.2)
        parser.add_argument("--test-fraction", type=float, default=0.2)
        parser.add_argument("--seed", type=int, default=2026)
        parser.add_argument("--purge-days", type=int, default=0)
        parser.add_argument("--minimum-rows", type=int, default=30)
        parser.add_argument("--minimum-participants", type=int, default=9)
        parser.add_argument("--minimum-partition-rows", type=int, default=3)
        if self.operation in ("prepare", "readiness"):
            parser.add_argument(
                "--require-ready",
                action="store_true",
                help="Use a nonzero exit status for blocked readiness.",
            )
        if self.operation == "prepare":
            parser.add_argument("--output", help="New prepared directory under .research-exports.")
            parser.add_argument(
                "--dry-run", action="store_true", help="Evaluate without writing files."
            )
            parser.add_argument(
                "--dataset-version", default="1", help="Version label for the prepared package."
            )

    def report(self, value):
        self.stdout.write(json.dumps(value, indent=2, sort_keys=True, allow_nan=False))

    def handle(self, *args, **options):
        try:
            if self.operation == "validate" and options.get("source_export"):
                self.report(verify_prepared(options["source"], options["source_export"]))
                return
            dataset = load_dataset(options["source"])
            if self.operation == "validate":
                self.report(dataset.quality)
                if dataset.quality["status"] != "passed":
                    raise CommandError("Source validation failed.")
                return
            policy = SplitPolicy(
                **{
                    key: options[key]
                    for key in (
                        "protocol",
                        "validation_fraction",
                        "test_fraction",
                        "seed",
                        "purge_days",
                        "minimum_rows",
                        "minimum_participants",
                        "minimum_partition_rows",
                    )
                }
            )
            report, assignments = evaluate(dataset, policy)
            if self.operation == "prepare":
                if not options["dry_run"] and not options["output"]:
                    raise PipelineError("Specify --output or use --dry-run.")
                if not options["dry_run"] and dataset.quality["status"] != "passed":
                    self.report(report)
                    raise CommandError("Source validation failed. No package was written.")
                if not options["dry_run"] and not (
                    options.get("require_ready") and report["readiness"]["training_blocked"]
                ):
                    manifest = prepare(
                        export_destination(options["output"]),
                        dataset,
                        policy,
                        options["dataset_version"],
                        report,
                        assignments,
                    )
                    report["prepared_package"] = {
                        "dataset_id": manifest["dataset_id"],
                        "row_counts": manifest["row_counts"],
                    }
            self.report(
                report
                if self.operation != "diagnostics"
                else {
                    "validation": report["validation"],
                    "diagnostics": report["diagnostics"],
                }
            )
            if options.get("require_ready") and report["readiness"]["training_blocked"]:
                raise CommandError("Training is blocked by the readiness gate.")
        except ValueError as error:
            self.report({"status": "data_quality_failure", "detail": str(error)})
            raise CommandError("Dataset operation was rejected.") from error
        except (OSError, TypeError, KeyError) as error:
            self.report(
                {
                    "status": "data_quality_failure",
                    "detail": "Dataset files or metadata could not be processed.",
                }
            )
            raise CommandError("Dataset operation was rejected.") from error
