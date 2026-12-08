from research.experiments.cli import OperatorCommand


class Command(OperatorCommand):
    help = "Invalidate or retire a registered model."
    operation = "invalidate"
