from research.pipeline.cli import PipelineCommand


class Command(PipelineCommand):
    help = "Report private aggregate diagnostics for an authorized research export."
    operation = "diagnostics"
