import json
import sys
from getpass import getpass

from django.contrib.auth import authenticate
from django.core.management.base import BaseCommand, CommandError
from django.db import IntegrityError

from research.pipeline.contracts import PipelineError
from research.pipeline.splitting import PROTOCOLS

from .estimators import ExperimentConfig
from .inputs import TrainingBlocked, verify_training_inputs
from .registry import (
    approve,
    authorized_operator,
    change_status,
    find_experiment,
    invalidate_stale,
    public_record,
    status_report,
    verified_lineage,
    verify_record,
)
from .training import ensure_unused, holdout_keys, run_training


def authenticate_operator(email):
    if not email:
        raise PipelineError("Specify an authorized platform administrator with --operator.")
    if not sys.stdin.isatty():
        raise PipelineError("Use an interactive terminal for the administrator password prompt.")
    actor = authenticate(email=email, password=getpass("Platform administrator password: "))
    authorized_operator(actor)
    return actor


def comparison(manifest):
    return {
        "validation": manifest["validation"],
        "test_confirmation": manifest["test_confirmation"],
        "limitations": manifest["limitations"],
    }


class OperatorCommand(BaseCommand):
    operation = ""

    def add_arguments(self, parser):
        if self.operation == "train":
            parser.add_argument("--prepared", required=True)
            parser.add_argument("--source-export", required=True)
            parser.add_argument("--protocol", choices=PROTOCOLS)
            parser.add_argument("--dry-run", action="store_true")
            parser.add_argument("--output")
            parser.add_argument("--operator")
            parser.add_argument("--seed", type=int, default=2026)
            parser.add_argument("--search-size", type=int, default=2)
            parser.add_argument("--minimum-improvement", type=float, default=1.0)
            parser.add_argument("--maximum-bias", type=float, default=10.0)
        if self.operation in ("evaluate", "approve", "invalidate"):
            parser.add_argument("identifier")
            parser.add_argument("--operator", required=True)
        if self.operation == "approve":
            parser.add_argument("--review-note", required=True)
        if self.operation == "invalidate":
            parser.add_argument("--retire", action="store_true")

    def report(self, value):
        self.stdout.write(json.dumps(value, indent=2, sort_keys=True, allow_nan=False))

    def handle(self, *args, **options):
        try:
            if self.operation == "status":
                self.report(status_report())
                return
            if self.operation == "list":
                from research.models import ModelExperiment

                invalidate_stale()
                self.report(
                    {"models": [public_record(row) for row in ModelExperiment.objects.all()]}
                )
                return
            if self.operation == "train":
                data = verify_training_inputs(
                    options["prepared"], options["source_export"], options["protocol"]
                )
                config = ExperimentConfig(
                    **{
                        key: options[key]
                        for key in ("seed", "search_size", "minimum_improvement", "maximum_bias")
                    }
                )
                if options["dry_run"]:
                    ensure_unused(
                        data.policy.protocol, holdout_keys(data.assignments.partitions["test"])
                    )
                    self.report(
                        {
                            "state": "ready",
                            "protocol": data.policy.protocol,
                            "splits": data.report["splits"],
                            "trained": False,
                        }
                    )
                    return
                if not options.get("output"):
                    raise PipelineError("Specify a new --output directory or use --dry-run.")
                actor = authenticate_operator(options.get("operator"))
                row, manifest = run_training(
                    options["prepared"],
                    options["source_export"],
                    options["output"],
                    config,
                    actor,
                    protocol=options["protocol"],
                )
                self.report({**public_record(row), **comparison(manifest)})
                return

            actor = authenticate_operator(options.get("operator"))
            if self.operation == "approve":
                self.report(
                    public_record(approve(options["identifier"], actor, options["review_note"]))
                )
            elif self.operation == "invalidate":
                self.report(
                    public_record(
                        change_status(options["identifier"], actor, retire=options["retire"])
                    )
                )
            else:
                invalidate_stale()
                row = find_experiment(options["identifier"])
                if row.status == row.Status.INVALIDATED:
                    raise PipelineError("The experiment is invalidated.")
                manifest, _ = verify_record(row)
                verified_lineage(manifest)
                self.report({**public_record(row), **comparison(manifest)})
        except TrainingBlocked as error:
            self.report({"state": error.state, "reasons": error.reasons, "trained": False})
            if not options.get("dry_run"):
                raise CommandError("Training is blocked by the readiness gate.") from error
        except ModuleNotFoundError as error:
            self.report({"state": "unavailable", "reason": "optional_ml_dependencies_missing"})
            raise CommandError(
                "Install backend/requirements-ml.txt to fit experimental estimators."
            ) from error
        except ValueError as error:
            self.report({"state": "blocked", "detail": str(error)})
            raise CommandError("The experiment operation was rejected.") from error
        except (OSError, TypeError, KeyError, IntegrityError, EOFError) as error:
            self.report({"state": "blocked", "reason": "files_metadata_or_registry_unavailable"})
            raise CommandError("The experiment operation was rejected.") from error
