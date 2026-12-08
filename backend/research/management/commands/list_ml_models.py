from research.experiments.cli import OperatorCommand


class Command(OperatorCommand):
    help = "List registered experiments and lifecycle states."
    operation = "list"
