from research.experiments.cli import OperatorCommand


class Command(OperatorCommand):
    help = "Read the sealed comparison and confirmation results for an experiment."
    operation = "evaluate"
