from research.experiments.cli import OperatorCommand


class Command(OperatorCommand):
    help = "Explicitly approve a verified model for experimental use."
    operation = "approve"
