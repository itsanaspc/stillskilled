from research.pipeline.cli import PipelineCommand


class Command(PipelineCommand):
    help = "Check whether a research export supports independent exploratory evaluation."
    operation = "readiness"
